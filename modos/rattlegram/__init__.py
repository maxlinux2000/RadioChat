"""Modo Rattlegram: ráfagas de un segundo, pensadas para un walkie con VOX. Se entiende con la app Rattlegram de Android.

Todo va en texto que se puede leer en la app. La red (rutas, confirmaciones, repetidor) está descrita en PROTOCOLO.md y es la
misma que usa RadioChat para Android: un cambio aquí hay que hacerlo también allí.
"""
import asyncio
import random
import re
import time
from types import SimpleNamespace
from nucleo.comun import MAX_TEXTO, RE_LOCALIZADOR, TODOS, VIGENCIA, grupo_valido, indicativo_valido
from nucleo.idioma import _
from ..base import Ajuste, Modo
from .modem import BYTES, SEGUNDOS, Receptor, modula

INTENTOS = 4
CIFRAS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RE_NOMBRE = re.compile(r"^[A-Z0-9/]{3,9}$")       # en la app la gente pone también nombres sin cifras
RE_PARA = re.compile(r"^(?:([A-Z0-9/]{3,9})>)?(@?[A-Za-z0-9/]{2,10}): ?(.+)$", re.S)
RE_AUTOR = re.compile(r"^([A-Z0-9/]{3,9})([>»]) ?(.+)$", re.S)
RE_REF = re.compile(r"\s#([0-9A-Z]{2})$")
RE_VALE = re.compile(r"^(✓✓?) #([0-9A-Z]{2})(?: ([A-Z0-9/]{3,9}))?$")
RE_ANUNCIO = re.compile(r"^QTH (-|[A-R]{2}\d\d[A-X]{2})( RPT)?(?: HEARING ([A-Z0-9/ ]+))?$")
MAX_INTERMEDIARIOS = 3


def _ref(n):
    return CIFRAS[n // 36 % 36] + CIFRAS[n % 36]


class ModoRattlegram(Modo):
    clave, nombre, orden = "rattlegram", "Rattlegram", 30
    programa, protocolo = "RadioChat", "Rattlegram"
    descripcion = _("Ráfagas de un segundo para walkies con VOX. Compatible con la app Rattlegram de Android")
    velocidades = [SimpleNamespace(clave="ratt", nombre="Rattlegram"), SimpleNamespace(clave="app", nombre="Rattlegram")]
    anuncio_al_empezar = True
    ajustes = [Ajuste("espera", _("Espera antes de contestar (ms)"), 1500, "numero",
                      _("Con VOX, el otro walkie sigue transmitiendo un momento al acabar y no oye. Si no llegan las confirmaciones, súbelo."),
                      minimo=0, maximo=5000),
               Ajuste("repetidor", _("Repetidor"), 0, "si",
                      _("Repite para todos lo que oye. Es para una estación en un sitio alto: con una por zona basta."))]
    preguntas = [("METEO?", _("Pide los avisos de AEMET en tu zona")), ("INFO?", _("Pide su texto de información")), ("SNR?", _("Con qué señal te recibe")),
                 ("HEARING?", _("A quién oye"))]

    def __init__(self, est):
        super().__init__(est)
        self.receptor = Receptor()
        self.oido_en = 0.0                        # cuándo acabó la última ráfaga recibida (monotonic)
        self.espera = None                        # mensaje propio que aguarda confirmación
        self.ultimas = {}                         # (autor, para, texto) -> (cuándo, si era una copia)
        self.repetidos = {}                       # lo que ya se ha repetido -> cuándo
        self.repasos = {}                         # mensaje -> veces que se ha preguntado si llegó
        self.repetidores = {}                     # estación que se anuncia como repetidor -> cuándo
        self.fallos = {}                          # estación -> cuándo dejó de confirmar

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
            self._anuncio(de, a, r)
            return
        via, para, texto = self._destino(texto)
        vale = RE_VALE.match(texto) if para else None
        ref = RE_REF.search(texto) if para else None
        self._oido(de, r, bool(vale or ref))
        if vale:
            if para == yo:
                self._confirmado(de, *vale.groups())
            return
        if ref:
            texto, ref = texto[:ref.start()], ref[1]
        m = RE_AUTOR.match(texto)
        autor, marca, limpio = m.groups() if m else (de, "", texto)
        if autor == yo:                           # nuestro, repetido por otro
            return
        if marca == "»" and indicativo_valido(autor) and autor not in est.enlaces(self.clave).get(de, {}):
            est.enlaza(de, [(autor, 1, None)], self)      # quien trae un mensaje de otra sabe volver hasta ella
        if via == yo and para != yo:
            self._encargo(de, para, autor, marca, limpio, ref)
            return
        if not para or para.startswith("@"):
            self._repite(autor, marca, para, limpio)
        if para and para != yo and para not in est.grupos:
            # es de otros. Si se llega al destinatario por la otra radio, se le hace llegar
            if not via and marca != ">" and est.puente.cruza(self, autor, para, limpio, f"{de} {ref}" if ref else "") and ref:
                self._vale(f"{de}: ✓ #{ref}")
            return
        if ref and para == yo and self.activo and via in (None, yo):
            self._vale(f"{de}: ✓ #{ref}")
        if self._repetido(autor, marca, para, limpio, ref):
            return
        firmada, vuelta = est.mando.recibe(autor, limpio, self) if para == yo else (False, None)
        est.guarda(otro=autor if para == yo else para or TODOS, mio=0, texto=limpio, hora=time.time(), estado="recibido",
                   modo="ratt", snr=round(r.snr), autor=autor, via=de if m else None, red=self.clave, auto=int(firmada))
        if vuelta:
            est.manda(autor, vuelta, auto=1, red=self.clave)
        if para == yo:
            if marca != ">":
                self._contesta(autor, limpio, r)
            elif self.activo:                     # ha cruzado un puente: solo lo que pide de verdad algo
                est.consulta(autor, limpio, self.clave)
        elif marca == ">":
            est.puente.ya_cruzado(autor, limpio)
        elif limpio.split()[0].strip(",.:;").upper() not in {c["indicativo"] for c in est.vecinos(self.clave)}:
            est.puente.cruza(self, autor, para or TODOS, limpio)       # salvo si va a mano para alguien que está aquí mismo

    def _destino(self, texto):
        """(a quién le toca llevarlo, para quién o None si es para todos, resto). «Nota: x» no es para una estación NOTA."""
        yo = self.est.yo
        m = RE_PARA.match(texto)
        if m:
            q = m[2].upper()
            if m[1] or q == yo or grupo_valido(q) or indicativo_valido(q) or \
                    self.est.bd.execute("select 1 from contactos where indicativo=?", (q,)).fetchone():
                return m[1], q, m[3]
        q, __, resto = texto.partition(" ")       # quien escribe a mano: «30XYZ9 me copias»
        if yo and resto.strip() and q.strip(",.:;").upper() == yo:
            return None, yo, resto.strip()
        return None, None, texto

    @property
    def repetidor(self):
        return self.opcion("repetidor") and not self.est.mando.parado

    def _repetido(self, autor, marca, para, texto, ref):
        if ref:
            return not self.est.nuevo("rattlegram", autor, para, ref, texto)
        ahora, k = time.monotonic(), (autor, para, texto[:60])
        self.ultimas = {c: v for c, v in self.ultimas.items() if ahora - v[0] < 600}
        antes = self.ultimas.get(k)
        self.ultimas[k] = (ahora, bool(marca))
        # una copia de un repetidor vale lo mismo que el original; dos originales separados son dos mensajes
        return bool(antes) and (bool(marca) or ahora - antes[0] < (60 if antes[1] else 30))

    # -------------------------------------------------------- red
    def _anuncio(self, de, a, r):
        self._oido(de, r, True, a[1] if a[1] != "-" else None)
        if a[2]:
            self.repetidores[de] = time.time()
        else:
            self.repetidores.pop(de, None)
        lista, dicho = [], set()
        for saltos, trozo in enumerate(re.split(r"\bVIA\b", a[3] or "")[:MAX_INTERMEDIARIOS], 1):
            for i in trozo.split():
                if indicativo_valido(i) and i not in dicho:
                    dicho.add(i)
                    lista.append((i, saltos, None))
        antes = set(self._alcance())
        self.est.enlaza(de, lista, self, True)
        if set(self._alcance()) - antes:
            self._novedad()

    def _novedad(self):
        if self.activo and self.est.reenvia:
            self.est.programa_anuncio()           # que los demás sepan que se llega a ella por aquí

    def _alcance(self):
        """{estación: (intermediarios, por quién)} de las que no se oyen directamente."""
        vec = {c["indicativo"]: c["snr"] for c in self.est.vecinos(self.clave)}
        mejor = {}
        for v, l in self.est.enlaces(self.clave).items():
            for i, s in l.items() if v in vec else ():
                if i not in vec and s <= MAX_INTERMEDIARIOS:
                    mejor[i] = min(mejor.get(i, (9, 0, "")), (s, -vec[v], v))
        return {i: (s, v) for i, (s, __, v) in mejor.items()}

    def lejanas(self):
        return self._alcance()

    def contacto(self, c):
        if time.time() - self.repetidores.get(c["indicativo"], 0) < VIGENCIA:
            c["repetidor"] = True

    def _ruta(self, destino, vetadas=(), propio=True):
        """A quién transmitirlo para que llegue. None si no se sabe (solo pasa con los encargos, propio=False)."""
        ahora = time.time()
        vec = {c["indicativo"]: c for c in self.est.vecinos(self.clave)}
        sirve = {i for i in vec if i not in vetadas and ahora - self.fallos.get(i, 0) > 600}
        if destino in sirve:
            return destino
        v = [(l[destino], -vec[x]["snr"], x) for x, l in self.est.enlaces(self.clave).items()
             if x in sirve and l.get(destino, 9) <= MAX_INTERMEDIARIOS]
        if v:
            return min(v)[2]
        if propio:
            v = [(-vec[x]["snr"], x) for x in sirve if ahora - self.repetidores.get(x, 0) < VIGENCIA]
            return min(v)[1] if v else destino
        return destino if self.repetidor and destino not in vetadas else None

    def _encargo(self, de, para, autor, marca, texto, ref):
        """Nos piden que llevemos un mensaje a otra estación."""
        est = self.est
        if not ref or not self.activo or not est.reenvia:
            return
        lleva = self._recorta(f"{autor}{marca or '»'} ", texto, para)
        f = est.bd.execute("select n, estado, previo from mensajes where tipo='paso' and red=? and otro=? and autor=? and ident=? "
                           "and texto=? and hora>? order by n desc", (self.clave, para, autor, int(ref, 36), lleva,
                                                         time.time() - est.cfg["caduca_h"] * 3600)).fetchone()
        if f and f["estado"] != "fallo":
            if f["previo"] == de:                 # no oyó la confirmación
                self._vale(f"{de}: ✓✓ #{ref} {para}" if f["estado"] == "hecho" else f"{de}: ✓ #{ref}")
            return
        if marca != ">" and est.puente.cruza(self, autor, para, texto, f"{de} {ref}"):
            self._vale(f"{de}: ✓ #{ref}")
            return
        n = est.bd.execute("select count(*) c from mensajes where tipo='paso' and red=? and estado in ('cola','espera')",
                           (self.clave,)).fetchone()["c"]
        if n >= 50 or not self._ruta(para, (autor, de), False):
            return
        est.guarda(tipo="paso", otro=para, mio=0, texto=lleva, hora=time.time(), estado="cola",
                   ident=int(ref, 36), autor=autor, previo=de, red=self.clave)
        self._vale(f"{de}: ✓ #{ref}")

    def _llevado(self, f):
        """Un mensaje con esa fila ha llegado a su destinatario."""
        if f["tipo"] == "paso":
            self.est.pon_estado(f["n"], "hecho")
            self._vale(f"{f['previo']}: ✓✓ #{_ref(f['ident'])} {f['otro']}")
        else:
            self.est.pon_estado(f["n"], "entregado")

    def _repite(self, autor, marca, para, texto):
        """Repetidor: lo que se oye para todos sale otra vez, una sola."""
        est, ahora, k = self.est, time.monotonic(), (autor, para, texto[:60])
        if not self.repetidor or not self.activo:
            return
        self.repetidos = {c: h for c, h in self.repetidos.items() if ahora - h < 600}
        if ahora - self.repetidos.get(k, -9e9) < (600 if marca else 60):
            return
        n = est.bd.execute("select count(*) c from mensajes where tipo='repite' and red=? and estado='cola'", (self.clave,)).fetchone()["c"]
        if n >= 12:
            return
        self.repetidos[k] = ahora
        est.guarda(tipo="repite", otro=para or TODOS, mio=0, texto=self._recorta(f"{autor}{marca or '»'} ", texto, para or TODOS),
                   hora=time.time(), estado="cola", autor=autor, red=self.clave)

    def _oido(self, ind, r, radiochat, zona=None):
        nueva = ind not in {c["indicativo"] for c in self.est.vecinos(self.clave)}
        self.fallos.pop(ind, None)
        self.est.oido(ind, self, r.snr, "ratt" if radiochat or self._confirma(ind) else "app", zona, r.desvio)
        self.est.mira.set()
        if nueva and indicativo_valido(ind):
            self._novedad()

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
        # vale el ✓ de cualquiera: un puente o un repetidor puede ofrecerse a llevar lo que no iba por él
        if e and e["ref"] == ref and destino in (None, e["otro"]):
            e["hacia"] = de
            e["final"] = marca == "✓✓" or de == e["otro"]
            e["llega"].set()
        elif marca == "✓✓" and destino:           # lo que otra estación se encargó de llevar ha llegado
            f = self.est.bd.execute("select * from mensajes where red=? and tipo in ('msg','paso') and otro=? and ident=? "
                                    "and estado in ('camino','espera','cola') order by n desc", (self.clave, destino, int(ref, 36))).fetchone()
            if f:
                self._llevado(f)

    def _contesta(self, de, texto, r):
        q = texto.upper()
        if self.activo and self.est.consulta(de, texto, self.clave):
            return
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
    def _linea(otro, texto, ref="", hacia=""):
        t = texto if otro == TODOS else (f"{hacia}>" if hacia and hacia != otro else "") + f"{otro}: {texto}" + (f" #{ref}" if ref else "")
        if len(t.encode()) > BYTES:
            raise ValueError(_("El mensaje ocupa demasiado; quita emojis o símbolos poco comunes"))
        return t

    def _cabe(self, otro, texto):
        """Tiene que caber también cuando lo lleve otra estación."""
        self._linea(otro, f"{self.est.yo}» {texto}", "00", "" if otro.startswith("@") else "123456789")

    @staticmethod
    def _recorta(delante, texto, otro):
        """Mensaje de otros, acortado si con el autor delante no cabe."""
        fijo = len(ModoRattlegram._linea(otro, delante, "00", "" if otro == TODOS or otro.startswith("@") else "123456789").encode())
        t = texto.encode()
        if len(t) > BYTES - fijo:
            t = t[:BYTES - fijo - 3].decode("utf8", "ignore").encode() + "…".encode()
        return delante + t.decode()

    def prepara(self, otro, texto, via=""):
        self._cabe(otro, texto)
        return dict(texto=texto, ident=random.randrange(1296), modo="ratt")

    def duracion(self, otro, texto, via=""):
        self._cabe(otro, texto)
        return dict(s=round(SEGUNDOS + self.est.previo, 1))

    def repetible(self, m):
        return True

    def lista(self, f):
        hacia = self._ruta(f["otro"], (f["autor"], f["previo"]), False) if f["tipo"] == "paso" else self._ruta(f["otro"])
        if hacia != f["otro"]:                    # None: no se sabe llegar. Otra: hay por quién, y ha vuelto a oírse desde que falló
            return bool(hacia)
        o = self.est.bd.execute("select max(oido) h from contactos where indicativo=?", (f["otro"],)).fetchone()["h"]
        v = self.est.bd.execute("select max(hora) h from enlaces where estacion=? and red=?", (f["otro"], self.clave)).fetchone()["h"]
        return max(o or 0, v or 0) > f["ultimo"] or time.time() - f["ultimo"] > VIGENCIA

    def repasa(self, f):
        """En camino y sin noticias: el ✓✓ pudo perderse. Se le repite a quien lo lleva, que contesta si ya llegó."""
        k = self.repasos.get(f["n"], 0)
        return bool(f["mio"] and f["via"] and k < 2 and time.time() - f["ultimo"] > 90 * (k + 1)
                    and any(c["indicativo"] == f["via"] for c in self.est.vecinos(self.clave)))

    async def despacha(self, f):
        est, n, otro, propio = self.est, f["n"], f["otro"], f["tipo"] == "msg"
        difusion = otro == TODOS or otro.startswith("@")
        if f["tipo"] == "repite" and time.time() - f["hora"] > 180:
            est.pon_estado(n, "fallo")            # repetirlo tan tarde confundiría
            return
        if not f["ultimo"]:
            self.fallos.pop(otro, None)           # primer intento, o la persona pide probar ya
        hacia = otro if difusion else self._ruta(otro, () if propio else (f["autor"], f["previo"]), propio)
        repaso = f["estado"] == "camino"
        if repaso:
            hacia = f["via"]
            self.repasos[n] = self.repasos.get(n, 0) + 1
        if not hacia:
            est.bd.execute("update mensajes set ultimo=? where n=?", (time.time(), n))
            est.pon_estado(n, "espera")
            return
        conocida = any(c["indicativo"] == hacia for c in est.vecinos(self.clave))
        # a quien usa la app no se le pide confirmación: no la daría, y se le repetiría el mensaje sin motivo
        confirma = not difusion and (self._confirma(hacia) or not conocida)
        linea = self._linea(otro, f["texto"], _ref(f["ident"] or 0) if confirma else "", "" if difusion else hacia)
        e = dict(ref=_ref(f["ident"] or 0), otro=otro, hacia=hacia, final=False, llega=asyncio.Event())
        try:
            for i in range(INTENTOS if confirma else 1):
                await self._calla_el_otro()
                try:
                    await est.canal_libre(2.4 * i)       # una ráfaga con VOX dura 3 s: hay que separarlas bastante
                except TimeoutError:              # canal ocupado mucho rato: se deja para luego
                    est.bd.execute("update mensajes set ultimo=? where n=?", (time.time(), n))
                    est.pon_estado(n, "camino" if repaso else "espera")
                    return
                est.pon_estado(n, "enviando", "ratt")
                self.espera = e if confirma else None
                await self._emite(linea)
                est.bd.execute("update mensajes set ultimo=?, intentos=intentos+1 where n=?", (time.time(), n))
                if not confirma:
                    est.pon_estado(n, "enviado" if propio else "hecho")
                    return
                try:                              # su espera, su tono y su ráfaga, con margen
                    await asyncio.wait_for(e["llega"].wait(), self.opcion("espera") / 1000 + est.previo + SEGUNDOS + 3)
                except asyncio.TimeoutError:
                    continue
                if propio:
                    est.bd.execute("update mensajes set via=? where n=?", (e["hacia"] if e["hacia"] != otro else None, n))
                if e["final"]:
                    self._llevado(f)
                else:
                    est.pon_estado(n, "camino")
                return
        finally:
            self.espera = None
        self.fallos[hacia] = time.time()
        if repaso:
            est.pon_estado(n, "camino")
            return
        otra = self._ruta(otro, () if propio else (f["autor"], f["previo"]), propio)
        est.pon_estado(n, "cola" if otra and otra != otro and otra != hacia else "espera")

    def _oye(self):
        """A quién se oye aquí y, con el puente abierto, en la otra radio."""
        v = [c["indicativo"] for c in self.est.vecinos(self.clave) if indicativo_valido(c["indicativo"])]
        return list(dict.fromkeys(v + [i for i in self.est.puente.vecinas(self) if indicativo_valido(i)]))[:14]

    async def anuncia(self):
        z = self.est.cfg["localizador"]
        t = "QTH " + (z if RE_LOCALIZADOR.match(z) else "-") + (" RPT" if self.repetidor else "")
        if self.est.reenvia:
            niveles = [self._oye()] + [[] for __ in range(MAX_INTERMEDIARIOS - 1)]
            lejos = {i: s for i, (s, __) in self._alcance().items()}
            for i, s in self.est.puente.al_otro_lado(self).items():
                lejos[i] = min(s, lejos.get(i, 9))
            for i, s in lejos.items():
                if 0 < s < MAX_INTERMEDIARIOS and i not in niveles[0]:
                    niveles[s].append(i)
            while niveles and not niveles[-1]:
                niveles.pop()
            for k, nivel in enumerate(niveles):
                t += " VIA" if k else " HEARING"
                for i in nivel:
                    if len(t) + len(i) < BYTES - 10:
                        t += " " + i
        await self._calla_el_otro()
        await self.est.canal_libre()
        await self._emite(t)

    async def _emite(self, texto):
        e = self.est
        async with e.antena:
            await e.suena(await asyncio.to_thread(modula, texto.encode(), e.yo, e.audio.fs, e.amplitud, e.previo))

    # -------------------------------------------------------- puente
    def puentea(self, autor, destino, texto):
        return dict(texto=self._recorta(f"{autor}> ", texto, destino), ident=random.randrange(1296), modo="ratt")

    def puente_entregado(self, autor, ref, destino):
        de, __, ref = ref.partition(" ")
        self._vale(f"{de}: ✓✓ #{ref} {destino}")


MODO = ModoRattlegram
