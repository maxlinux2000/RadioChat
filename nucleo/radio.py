"""Una radio: su audio, su PTT, su escucha y sus turnos de emisión.

Una estación tiene una o dos (por ejemplo, la CB y un walkie), y las dos trabajan a la vez. Los modos reciben la suya
como self.est: lo que no es de la radio (nombre, mensajes, agenda, ajustes) lo pide ella a la estación.
"""
import asyncio
import logging
import random
import time
from collections import deque
import numpy as np
from .audio import AudioTarjeta
from .idioma import _
from .mando import caducada
from .modem import CENTRO, FS
from .ptt import PTT

log = logging.getLogger("radiochat")
CASCADA = 3600                                    # muestras por línea de la cascada: unas 3 por segundo


class Parado(Exception):
    """La persona ha pulsado Parar."""


class Radio:
    def __init__(self, est, n):
        self.est, self.n = est, n                 # n: 0 la principal, 1 la segunda
        self.audio, self.ptt = None, PTT(self.c)
        self.hora_audio = 0.0                     # hora de la última muestra recibida
        self.trabajos = set()                     # emisiones que se pueden parar
        self.parados = set()
        self.trozos, self.hay = deque(), asyncio.Event()
        self.mira, self.antena = asyncio.Event(), asyncio.Lock()
        self.oyendo = {}                          # confirmaciones que estamos a punto de dar
        self.anuncio_en = None                    # cuándo toca el próximo anuncio
        self.anuncio_ult = 0.0
        self.llamada = False                      # hay que transmitir un CQ
        self.eco = False                          # queda por repetir un anuncio con novedades
        self.transmite, self.error = False, ""
        self.nivel, self.suelo, self.minimos = 0.0, None, deque(maxlen=30)
        self.reservado = 0.0                      # canal ocupado hasta (monotonic)
        self.libre_desde = time.monotonic()
        self.tareas, self.avisado = [], -60.0

    def __getattr__(self, nombre):
        if nombre.startswith("__") or nombre == "est":
            raise AttributeError(nombre)
        return getattr(self.est, nombre)

    @property
    def c(self):
        """Ajustes de esta radio."""
        return self.est.cfg["radio2"] if self.n else self.est.cfg

    @property
    def red(self):
        """El modo con el que transmite. Los demás de esta radio solo escuchan."""
        return self.est.red_de(self.n)

    @property
    def elegido(self):
        return self.est.modos[self.red]

    @property
    def mios(self):
        return [m for m in self.est.modos.values() if m.est is self]

    # -------------------------------------------------------- arranque
    async def arranca(self):
        self.tareas = [self.est.tarea(self._recibe()), self.est.tarea(self._envia())]
        await self.abre_audio()

    async def para(self):
        self.calla()
        for t in self.tareas:
            t.cancel()
        await asyncio.gather(*self.tareas, return_exceptions=True)
        if self.audio:
            await self.audio.cierra()
        self.ptt.cierra()

    async def cambia(self):
        """Han cambiado sus ajustes. Hay que tener la antena."""
        self.ptt.cierra()
        self.ptt = PTT(self.c)
        await self.abre_audio()

    def sorda(self):
        """Debería estar recibiendo y no le llega audio."""
        return bool(self.error) or time.time() - self.hora_audio > 5

    async def abre_audio(self):
        if self.audio:
            await self.audio.cierra()
        sim, otra = self.est.simulado, self.est.cfg if self.n else self.est.cfg["radio2"]
        otras = {otra["audio_e"], otra["audio_s"]} if self.est.cfg["radio2"]["activa"] else set()
        if isinstance(sim, dict):                 # laboratorio: el walkie está en otro canal que la CB
            self.audio = sim["pmr" if self.red == "rattlegram" else "cb"]
        else:
            self.audio = sim or AudioTarjeta(self.c["audio_e"], self.c["audio_s"], otras)
        try:
            await self.audio.abre(self._entra)
            self.error = ""
            self.est.recuerda_tarjetas(self)
        except Exception as e:
            falta = "PortAudio library" in str(e) or isinstance(e, ImportError)
            self.error = _("Falta el sistema de audio (PortAudio)") if falta else \
                _("No se pudo abrir el audio: {e}. Elige el dispositivo en el panel de control", e=str(e))
        self._manda_estado()

    def calla(self):
        """Corta lo que se esté transmitiendo."""
        self.llamada = False
        for t in list(self.trabajos):
            self.parados.add(t)
            t.cancel()

    async def _parable(self, c):
        """Ejecuta una emisión que la persona puede parar; en ese caso lanza Parado."""
        t = asyncio.create_task(c)
        self.trabajos.add(t)
        try:
            return await t
        except asyncio.CancelledError:
            if t in self.parados and not asyncio.current_task().cancelling():
                raise Parado(_("Transmisión parada")) from None
            t.cancel()
            await asyncio.gather(t, return_exceptions=True)      # que suelte el PTT antes de salir
            raise
        finally:
            self.trabajos.discard(t)
            self.parados.discard(t)

    # -------------------------------------------------------- recepción
    def _entra(self, x):
        self.hora_audio = time.time()
        self.trozos.append(np.zeros_like(x) if self.transmite else x)
        if len(self.trozos) > 750:                # 30 s de retraso: el equipo no da abasto
            self.trozos.clear()
            for m in self.mios:
                m.reinicia()
        self.hay.set()

    async def _recibe(self):
        cascada, ventana = np.zeros(0, np.float32), np.hanning(1024)
        while True:
            await self.hay.wait()
            self.hay.clear()
            if len(self.trozos) < 2:              # de 80 en 80 ms: la mitad de vueltas
                continue
            while self.trozos:
                atraso = self.atraso()
                if atraso > 3 and time.monotonic() - self.avisado > 60:
                    self.avisado = time.monotonic()
                    log.warning("el equipo no da abasto: el audio se atiende con %.0f s de retraso", atraso)
                x = np.concatenate([self.trozos.popleft() for __ in range(min(25 if atraso > 2 else 5, len(self.trozos)))])
                if not self.transmite:
                    self._mide(x)
                cascada = np.concatenate([cascada, x])[-7200:]
                if len(cascada) >= CASCADA:
                    e = np.stack([cascada[-2048:-1024], cascada[-1024:]]) * ventana
                    e = np.sqrt((np.abs(np.fft.rfft(e)) ** 2).mean(0))[17:239]
                    v = np.clip((20 * np.log10(e + 1e-6) + 60) * 2.6, 0, 255).astype(int)
                    pico = float(np.abs(cascada).max())
                    self.avisa(dict(t="cascada", r=self.n, v=v.tolist(), db=round(20 * np.log10(pico + 1e-5))))
                    cascada = np.zeros(0, np.float32)
                fin = self.hora_audio - sum(map(len, self.trozos)) / FS
                for m in self.mios:               # escuchan todos los suyos, esté elegido el que esté
                    if atraso > 3 and not m.activo:      # con retraso, lo primero es el que contesta
                        m.reinicia()
                        continue
                    try:
                        for cosa in await asyncio.to_thread(m.escucha, x):
                            m.atiende(cosa, fin)
                        m.tic()
                    except Exception:
                        log.exception("fallo al recibir en el modo %s", m.clave)

    def atraso(self):
        """Segundos de audio recibido que aún no se han atendido."""
        return sum(map(len, self.trozos)) / FS

    def _mide(self, x):
        if (x == 0).mean() > 0.1:                 # trozo de cuando se transmitía, o silencio digital
            if not x.any():
                self.nivel = 0.0
            return
        e = np.abs(np.fft.rfft(x)) ** 2
        f = np.fft.rfftfreq(len(x), 1 / FS)
        p = float(e[(f > 500) & (f < 2500)].sum() / len(x) ** 2) + 1e-14
        # suelta deprisa: tras una ráfaga, un walkie con silenciador se queda en silencio total
        k = 0.4 if p > self.nivel > 0 else 0.75 if self.nivel else 1
        self.nivel += k * (p - self.nivel)
        ahora = time.monotonic()
        if not self.minimos or ahora - self.minimos[-1][0] > 1:
            self.minimos.append([ahora, self.nivel])
        else:
            self.minimos[-1][1] = min(self.minimos[-1][1], self.nivel)
        self.suelo = min(v for _, v in self.minimos)
        if self.ocupado():
            self.libre_desde = ahora

    def ocupado(self):
        if time.monotonic() < self.reservado:
            return True
        return bool(self.suelo and self.nivel > 2.2 * self.suelo and self.nivel > 1e-9)

    def programa_anuncio(self):
        """Adelanta el próximo anuncio porque hay novedades."""
        ahora = time.monotonic()
        cuando = max(ahora, self.anuncio_ult + self.pausa_anuncio) + random.uniform(*self.retraso_anuncio)
        if self.elegido.periodo_anuncio() and (self.anuncio_en is None or cuando < self.anuncio_en):
            self.anuncio_en = cuando
        self.eco = True

    def anunciate(self):
        if not self.yo:
            raise ValueError(_("Primero ponle nombre a tu estación"))
        self.anuncio_en = 0
        self.mira.set()

    def llama(self):
        """CQ: llamada general, en los modos que la tienen. No cambia cuándo toca el próximo anuncio."""
        if not self.yo:
            raise ValueError(_("Primero ponle nombre a tu estación"))
        self.llamada = self.elegido.llamada
        self.mira.set()

    # -------------------------------------------------------- transmisión
    @property
    def previo(self):
        return self.c["previo_ms"] / 1000

    @property
    def amplitud(self):
        return self.c["nivel"] / 100

    async def prueba(self, tono=True):
        """Tono de 2 s para ajustar el nivel, o solo el PTT durante 1 s."""
        async def corre():
            async with self.antena:
                t = np.arange((2 if tono else 1) * self.audio.fs) / self.audio.fs
                await self.suena((self.amplitud * tono * np.sin(2 * np.pi * CENTRO * t)).astype(np.float32))
        await self._parable(corre())

    async def suena(self, x):
        """Pulsa el PTT, emite el audio y suelta. Hay que tener la antena (async with est.antena)."""
        self.transmite = True
        self._manda_estado()
        try:
            await self.ptt.pon(True)
            await self.audio.emite(x)
            self.error = ""
        except Exception as e:
            self.error = _("No se pudo transmitir: {e}", e=str(e))
            raise RuntimeError(self.error) from e
        finally:
            try:
                await asyncio.shield(self.ptt.pon(False))
            except Exception as e:
                self.error = _("¡Revisa la radio! No se pudo soltar el PTT: {e}", e=str(e))
            self.transmite = False
            self.libre_desde = time.monotonic()
            self.nivel = 0.0                      # el suelo de ruido se conserva
            self._manda_estado()

    async def canal_libre(self, intento=0, tope=60):
        """Escucha antes de transmitir. El azar, mayor en cada reintento, evita que dos
        estaciones que chocaron una vez sigan chocando al mismo compás."""
        await asyncio.sleep(random.uniform(0, 0.6 + 2.5 * intento))
        margen, limite = random.uniform(0.6, 1.8), time.monotonic() + tope
        while time.monotonic() < limite:
            if not self.transmite and not self.ocupado() and not self.oyendo \
                    and time.monotonic() - self.libre_desde > margen:
                return
            await asyncio.sleep(0.1)
        raise TimeoutError(_("El canal lleva un minuto ocupado"))

    def _siguiente(self):
        """Trabajo que toca: lo que está en cola, o lo que esperaba y ya se puede volver a intentar."""
        ahora = time.time()
        for f in self.bd.execute(
                "select * from mensajes where estado in ('cola','espera','camino') and red=? order by n",
                (self.red,)).fetchall():
            if ahora - f["hora"] > self.cfg["caduca_h"] * 3600 or caducada(f):
                self.pon_estado(f["n"], "fallo")
            elif f["tipo"] in ("paso", "repite") and self.mando.parado:
                continue                          # se queda guardado hasta que se reanude
            elif f["estado"] == "cola" or (f["estado"] == "espera" and ahora - f["ultimo"] > 60 and self.elegido.lista(f)) \
                    or (f["estado"] == "camino" and self.elegido.repasa(f)):
                return f
        return None

    async def _envia(self):
        if self.elegido.anuncio_al_empezar:
            self.anuncio_en, self.eco = time.monotonic() + random.uniform(*self.retraso_anuncio), True
        while True:
            try:
                await asyncio.wait_for(self.mira.wait(), 2)
            except asyncio.TimeoutError:
                pass
            self.mira.clear()
            if not self.yo:
                continue
            f = None
            try:
                if self.llamada:
                    self.llamada = False
                    if self.elegido.llamada:
                        await self._parable(self.elegido.llama())
                manual = self.anuncio_en == 0
                if self.anuncio_en is not None and time.monotonic() > self.anuncio_en:
                    self.anuncio_en = None
                    if manual or self.elegido.periodo_anuncio():
                        await self._parable(self.elegido.anuncia())
                    self.anuncio_ult = time.monotonic()
                    if self.eco and self.elegido.periodo_anuncio():
                        # dos estaciones que no se oyen entre sí pueden haber chocado: se repite una vez
                        self.eco = False
                        self.anuncio_en = self.anuncio_ult + self.pausa_anuncio * random.uniform(1, 2.5)
                if self.elegido.periodo_anuncio() and self.anuncio_en is None:
                    self.anuncio_en = time.monotonic() + self.elegido.periodo_anuncio() * random.uniform(0.9, 1.1)
                f = self._siguiente()
                if f:
                    self.mira.set()
                    await self._parable(self.elegido.despacha(f))
            except Parado:
                if f:                             # lo de otros no se pierde: queda para luego
                    self.bd.execute("update mensajes set ultimo=? where n=?", (time.time(), f["n"]))
                    self.pon_estado(f["n"], "camino" if f["estado"] == "camino" else "cancelado" if f["mio"] else "espera")
            except Exception as e:
                if f:
                    self.pon_estado(f["n"], "fallo")
                if not self.error:                # los de la radio ya se muestran
                    self.avisa(dict(t="error", texto=str(e)))
                await asyncio.sleep(2)
