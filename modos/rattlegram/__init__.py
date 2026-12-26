"""Modo Rattlegram: ráfagas de un segundo, pensadas para un walkie con VOX. Se entiende con la app Rattlegram de Android.

Todo va en texto que se puede leer en la app:

    hola a todos                    para quien esté a la escucha
    30ABC1: hola #K7                para una estación; #K7 pide confirmación (solo entre RadioChat)
    30XYZ9: ✓ #K7                   recibido. Si lo dice otra estación, es que se encarga de hacerlo llegar
    30XYZ9: ✓✓ #K7 30ABC1           esa otra estación avisa de que ya ha llegado
    @MADRID: hola                   para un grupo
    QTH IN80DK HEARING 30ABC1 ...   anuncio: dónde está y a quién oye
"""
import asyncio
import random
import re
import time
from types import SimpleNamespace
from nucleo.comun import MAX_TEXTO, RE_LOCALIZADOR, TODOS, VIGENCIA, grupo_valido, indicativo_valido
from nucleo.idioma import _
from nucleo.puente import autor_real
from ..base import Ajuste, Modo
from .modem import BYTES, SEGUNDOS, Receptor, modula

INTENTOS = 3
CIFRAS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RE_NOMBRE = re.compile(r"^[A-Z0-9/]{3,9}$")       # en la app la gente pone también nombres sin cifras
RE_PARA = re.compile(r"^(@?[A-Za-z0-9/]{2,10}): ?(.+)$", re.S)
RE_REF = re.compile(r"\s#([0-9A-Z]{2})$")
RE_VALE = re.compile(r"^(✓✓?) #([0-9A-Z]{2})(?: ([A-Z0-9/]{3,9}))?$")
RE_ANUNCIO = re.compile(r"^QTH (-|[A-R]{2}\d\d[A-X]{2})(?: HEARING ([A-Z0-9/ ]+))?$")


def _ref(n):
    return CIFRAS[n // 36 % 36] + CIFRAS[n % 36]


class ModoRattlegram(Modo):
    clave, nombre, orden = "rattlegram", "Rattlegram", 30
    descripcion = _("Ráfagas de un segundo para walkies con VOX. Compatible con la app Rattlegram de Android")
    velocidades = [SimpleNamespace(clave="ratt", nombre="Rattlegram"), SimpleNamespace(clave="app", nombre="Rattlegram")]
    anuncio_al_empezar = True
    ajustes = [Ajuste("espera", _("Espera antes de contestar (ms)"), 1500, "numero",
                      _("Con VOX, el otro walkie sigue transmitiendo un momento al acabar y no oye. Si no llegan las confirmaciones, súbelo."),
                      minimo=0, maximo=5000)]
    preguntas = [("INFO?", _("Pide su texto de información")), ("SNR?", _("Con qué señal te recibe")),
                 ("HEARING?", _("A quién oye"))]

    def __init__(self, est):
        super().__init__(est)
        self.receptor = Receptor()
        self.oido_en = 0.0                        # cuándo acabó la última ráfaga recibida (monotonic)
        self.espera = None                        # mensaje propio que aguarda confirmación
        self.ultimas = {}                         # (estación, texto) -> cuándo: la app puede repetir

    # -------------------------------------------------------- recepción
    def escucha(self, x):
        return self.receptor.alimenta(x)

    def reinicia(self):
        self.receptor.reinicia()

    def atiende(self, r, fin):
        ahora = time.monotonic()
        if r.texto is None:                       # empieza una ráfaga: el canal está ocupado hasta que acabe
            self.est.reservado = max(self.est.reservado, ahora + SEGUNDOS)
            return
        self.oido_en = ahora
        self.est.reservado = 0.0
        if RE_NOMBRE.match(r.nombre) and r.nombre != self.est.yo:
            if r.texto.strip():
                self._mensaje(r.nombre, r.texto.strip(), r)
            else:
                self._oido(r.nombre, r, False)

    def _mensaje(self, de, texto, r):
        est, yo = self.est, self.est.yo
        a = RE_ANUNCIO.match(texto)
        if a:
            self._oido(de, r, True, a[1] if a[1] != "-" else None)
            est.enlaza(de, [(i, 1, None) for i in (a[2] or "").split() if indicativo_valido(i)], self, True)
            return
        para, texto = self._destino(texto)
        vale = RE_VALE.match(texto) if para else None
        ref = RE_REF.search(texto) if para else None
        self._oido(de, r, bool(vale or ref))
        if vale:
            if para == yo:
                self._confirmado(de, *vale.groups())
            return
        if ref:
            texto, ref = texto[:ref.start()], ref[1]
        if para and para != yo and para not in est.grupos:
            # es de otros. Si se llega al destinatario por la otra radio, se le hace llegar
            if est.puente.cruza(self, de, para, texto, ref or "") and ref:
                self._vale(f"{de}: ✓ #{ref}")
            return
        real = autor_real(texto)
        autor, limpio = real or (de, texto)
        if ref and para == yo and self.activo:
            self._vale(f"{de}: ✓ #{ref}")
        if self._repetido(de, para, texto, ref):
            return
        est.guarda(otro=autor if para == yo else para or TODOS, mio=0, texto=limpio, hora=time.time(), estado="recibido",
                   modo="ratt", snr=round(r.snr), autor=autor, via=de if real else None, red=self.clave)
        if para == yo:
            if not real:
                self._contesta(de, texto, r)
        elif real:
            est.puente.ya_cruzado(autor, limpio)
        elif texto.split()[0].strip(",.:;").upper() not in {c["indicativo"] for c in est.vecinos(self.clave)}:
            est.puente.cruza(self, de, para or TODOS, texto)       # salvo si va a mano para alguien que está aquí mismo

    def _destino(self, texto):
        """(para quién o None si es para todos, resto). «Nota: lo que sea» no es para una estación llamada NOTA."""
        yo = self.est.yo
        m = RE_PARA.match(texto)
        if m:
            q = m[1].upper()
            if q == yo or grupo_valido(q) or indicativo_valido(q) or \
                    self.est.bd.execute("select 1 from contactos where indicativo=?", (q,)).fetchone():
                return q, m[2]
        q, __, resto = texto.partition(" ")       # quien escribe a mano: «30XYZ9 me copias»
        if yo and resto.strip() and q.strip(",.:;").upper() == yo:
            return yo, resto.strip()
        return None, texto

    def _repetido(self, de, para, texto, ref):
        if ref:
            return not self.est.nuevo("rattlegram", de, para, ref, texto)
        ahora = time.monotonic()
        self.ultimas = {k: h for k, h in self.ultimas.items() if ahora - h < 30}
        ya = (de, texto) in self.ultimas
        self.ultimas[(de, texto)] = ahora
        return ya

    def _oido(self, ind, r, radiochat, zona=None):
        self.est.oido(ind, self, r.snr, "ratt" if radiochat or self._confirma(ind) else "app", zona, r.desvio)
        self.est.mira.set()

    def _confirma(self, ind):
        """¿Usa RadioChat, y por tanto confirma lo que recibe? La app de Android no lo hace."""
        f = self.est.bd.execute("select modo from contactos where indicativo=? and red=?", (ind, self.clave)).fetchone()
        return bool(f and f["modo"] == "ratt")

    def _vale(self, texto):
        """Confirmación, cuando el VOX del otro haya soltado."""
        async def responde():
            try:
                await self._calla_el_otro()
                await self._emite(texto)
            finally:
                self.est.oyendo.pop(texto, None)
        if texto not in self.est.oyendo:
            self.est.oyendo[texto] = self.est.tarea(responde())

    async def _calla_el_otro(self):
        await asyncio.sleep(max(0, self.oido_en + self.opcion("espera") / 1000 - time.monotonic()))

    def _confirmado(self, de, marca, ref, destino):
        e = self.espera
        if e and e["ref"] == ref:
            e["por"] = None if de == e["otro"] else de
            e["llega"].set()
        elif marca == "✓✓" and destino:           # lo que otra estación se encargó de llevar ha llegado
            f = self.est.bd.execute("select n from mensajes where red=? and mio=1 and otro=? and ident=? and estado='camino' "
                                    "order by n desc", (self.clave, destino, int(ref, 36))).fetchone()
            if f:
                self.est.pon_estado(f["n"], "entregado")

    def _contesta(self, de, texto, r):
        q = texto.upper()
        if not self.activo or not self.est.cfg["contesta"] or q not in ("INFO?", "SNR?", "HEARING?", "GRID?") \
                or not self.est.puede_contestar(de):
            return
        if q == "INFO?":
            t = "INFO: " + (self.est.cfg["info"] or "-")
        elif q == "GRID?":
            t = "GRID: " + (self.est.cfg["localizador"] or "-")
        elif q == "SNR?":
            t = f"SNR: {r.snr:+.0f} dB"
        else:
            t = "HEARING: " + (", ".join(i for i in self._oye() if i != de) or "-")
        self.est.manda(de, t[:MAX_TEXTO], auto=1, red=self.clave)

    # -------------------------------------------------------- envío
    def admite(self, otro):
        return bool(RE_NOMBRE.match(otro))

    @staticmethod
    def _linea(otro, texto, ref=""):
        t = texto if otro == TODOS else f"{otro}: {texto}" + (f" #{ref}" if ref else "")
        if len(t.encode()) > BYTES:
            raise ValueError(_("El mensaje ocupa demasiado; quita emojis o símbolos poco comunes"))
        return t

    def prepara(self, otro, texto, via=""):
        self._linea(otro, texto, "00")
        return dict(texto=texto, ident=random.randrange(1296), modo="ratt")

    def duracion(self, otro, texto, via=""):
        self._linea(otro, texto, "00")
        return dict(s=round(SEGUNDOS + self.est.previo, 1))

    def repetible(self, m):
        return True

    def lista(self, f):
        o = self.est.bd.execute("select oido from contactos where indicativo=?", (f["otro"],)).fetchone()
        return bool(o and o["oido"] and o["oido"] > f["ultimo"]) or time.time() - f["ultimo"] > VIGENCIA

    async def despacha(self, f):
        est, n, otro = self.est, f["n"], f["otro"]
        difusion = otro == TODOS or otro.startswith("@")
        conocida = any(c["indicativo"] == otro for c in est.vecinos(self.clave))
        # a quien usa la app no se le pide confirmación: no la daría, y se le repetiría el mensaje sin motivo
        confirma = not difusion and (self._confirma(otro) or not conocida)
        ref = _ref(f["ident"] or 0) if confirma else ""
        linea = self._linea(otro, f["texto"], ref)
        e = dict(ref=ref, otro=otro, por=None, llega=asyncio.Event())
        try:
            for i in range(INTENTOS if confirma else 1):
                await self._calla_el_otro()
                await est.canal_libre(i)
                est.pon_estado(n, "enviando", "ratt")
                self.espera = e if confirma else None
                await self._emite(linea)
                est.bd.execute("update mensajes set ultimo=?, intentos=intentos+1 where n=?", (time.time(), n))
                if not confirma:
                    est.pon_estado(n, "enviado")
                    return
                try:                              # su espera, su tono y su ráfaga, con margen
                    await asyncio.wait_for(e["llega"].wait(), self.opcion("espera") / 1000 + est.previo + SEGUNDOS + 3)
                except asyncio.TimeoutError:
                    continue
                est.bd.execute("update mensajes set via=? where n=?", (e["por"], n))
                est.pon_estado(n, "camino" if e["por"] else "entregado")
                return
        finally:
            self.espera = None
        est.pon_estado(n, "espera")

    def _oye(self):
        """A quién se oye aquí y, con el puente abierto, en la otra radio."""
        v = [c["indicativo"] for c in self.est.vecinos(self.clave) if indicativo_valido(c["indicativo"])]
        return list(dict.fromkeys(v + self.est.puente.vecinas(self)))[:12]

    async def anuncia(self):
        z = self.est.cfg["localizador"]
        t = "QTH " + (z if RE_LOCALIZADOR.match(z) else "-")
        oye = self._oye() if self.est.cfg["reenvio"] else []
        await self._calla_el_otro()
        await self.est.canal_libre()
        await self._emite(t + (" HEARING " + " ".join(oye) if oye else ""))

    async def _emite(self, texto):
        e = self.est
        async with e.antena:
            await e.suena(await asyncio.to_thread(modula, texto.encode(), e.yo, e.audio.fs, e.amplitud, e.previo))

    # -------------------------------------------------------- puente
    def puentea(self, autor, destino, texto):
        fijo = len(self._linea(destino, f"{autor}> ", "00").encode())
        t = texto.encode()
        if len(t) > BYTES - fijo:
            t = t[:BYTES - fijo - 3].decode("utf8", "ignore").encode() + "…".encode()
        return dict(texto=f"{autor}> {t.decode()}", ident=random.randrange(1296), modo="ratt")

    def puente_entregado(self, autor, ref, destino):
        self._vale(f"{autor}: ✓✓ #{ref} {destino}")


MODO = ModoRattlegram
