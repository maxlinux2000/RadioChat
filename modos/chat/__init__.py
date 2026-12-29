"""Modo RadioChat: ráfagas rápidas, confirmación automática y reenvío entre estaciones."""
import asyncio
import random
import time
from nucleo.comun import MAX_TEXTO, VIGENCIA
from nucleo.idioma import _
from nucleo.modem import Receptor, modula
from nucleo.puente import autor_real
from ..base import Ajuste, Modo
from . import protocolo as pr
from .senal import VELOCIDAD, VELOCIDADES

INTENTOS = 4          # por tanda; después el mensaje queda en espera


class ModoChat(Modo):
    clave, nombre, orden = "chat", "RadioChat JS8", 10
    programa, protocolo = "RadioChat", "JS8"
    descripcion = _("Rápido: repite lo perdido, reenvía y guarda. Solo con otros RadioChat")
    velocidades = VELOCIDADES
    anuncio_al_empezar = True
    ajustes = [Ajuste("velocidad", _("Velocidad al enviar"), "normal", "lista",
                      _("Al recibir se reconocen todas. Si no hay respuesta, baja sola."),
                      [(v.clave, _("{nombre}: {s} s por trama, {hz} Hz", nombre=v.nombre, s=round(v.segundos, 1), hz=round(v.ancho)))
                       for v in VELOCIDADES])]
    preguntas = [("METEO?", _("Pide los avisos de AEMET en tu zona")), ("INFO?", _("Pide su texto de información")), ("SNR?", _("Con qué señal te recibe")),
                 ("HEARING?", _("A quién oye"))]

    def __init__(self, est):
        super().__init__(est)
        self.receptor, self.montador = Receptor(VELOCIDADES), pr.Montador()
        self.espera = None                        # salto propio que aguarda confirmación
        self.hechos = {}                          # etiqueta -> último mensaje completado con ella
        self.dichas = {}                          # estación -> (cuándo se contó su zona, zona)
        self.contadas = {}                        # estación -> cuándo salió en un anuncio
        self.con_zonas = 2                        # anuncios que llevarán todas las zonas
        self.dura_anuncio = 0.0                   # s del último anuncio
        self.fallos = {}                          # estación -> hora del último intento sin respuesta

    # -------------------------------------------------------- recepción
    def escucha(self, x):
        return self.receptor.alimenta(x)

    def atiende(self, cosa, fin):
        self._trama(cosa)

    def reinicia(self):
        self.receptor.reinicia(self.receptor.total)

    def _trama(self, t):
        d = pr.lee_trama(t.bits)
        if d is None:
            return
        ahora, yo = time.monotonic(), self.est.yo
        if d.get("origen") == yo:
            return
        if d["tipo"] == "anuncio":
            self._oido(d["origen"], t, d["localizador"])
        elif d["tipo"] == "ack":
            self._oido(d["origen"], t)
            e = self.espera
            if e and yo and d["origen"] == e["hacia"] and d["etiqueta"] == e["etiqueta"] \
                    and d["resumen"] == pr.resumen(yo, 4):
                e["faltan"] = d["faltan"] & e["todas"]
                e["llega"].set()
        else:
            hecho = self.hechos.get(d["etiqueta"])
            if d["indice"] == 0:
                self.hechos.pop(d["etiqueta"], None)      # empieza otra ráfaga: se monta desde cero
            elif hecho and ahora - hecho["t"] < 1.6 * t.modo.segundos + 0.5 \
                    and hecho["cargas"].get(d["indice"]) == d["carga"]:
                # el resto de la ráfaga de un mensaje que ya está entero: se confirma cuando calle el otro
                hecho["t"] = ahora
                self._programa_ack(hecho, t.modo, 0, self._pausa(hecho, d["indice"], t.modo))
                return
            p = self.montador.mete(d, ahora)
            if d["indice"] == 0:
                self._oido(d["origen"], t)
            if not p["cab"]:
                self.est.reservado = max(self.est.reservado, ahora + 1.6 * t.modo.segundos)
                return
            if d["indice"] < p["cab"]["n"] - 1 and self.montador.faltan(p):
                self.est.reservado = max(self.est.reservado, ahora + 1.6 * t.modo.segundos)
            mia = bool(yo) and p["cab"]["destino12"] == pr.resumen(yo, 12)
            m = self.montador.completa(p)
            if m:
                acepta = self._procesa(m, t, mia)
                if mia and acepta:
                    self.hechos[p["etiqueta"]] = p
                    self._programa_ack(p, t.modo, 0, self._pausa(p, d["indice"], t.modo))
            elif mia:
                # si no está completo, espera a que deje de llegar y pide lo que falte
                espera = 0.15 if not self.montador.faltan(p) else 1.7 * t.modo.segundos + 0.3
                self._programa_ack(p, t.modo, None, espera)

    @staticmethod
    def _pausa(p, indice, velocidad):
        """Las tramas van en orden: si no es la última, puede que el otro siga transmitiendo."""
        return 0.15 if indice == p["cab"]["n"] - 1 else 1.4 * velocidad.segundos + 0.2

    def _programa_ack(self, p, modo, faltan, espera):
        if not self.activo:
            return
        if self.est.oyendo.get(p["etiqueta"]):
            self.est.oyendo[p["etiqueta"]].cancel()

        async def responde():
            await asyncio.sleep(espera)
            f = self.montador.faltan(p) if faltan is None else faltan
            if faltan is None and f == 0:         # completo pero con CRC malo: que lo repita todo
                f = (1 << p["cab"]["n"]) - 1
                p["cargas"].clear()
            b = pr.trama_confirmacion(self.est.yo, p["cab"]["origen"], p["etiqueta"], f)
            try:
                await self._emite([b], modo)
            finally:
                if self.est.oyendo.get(p["etiqueta"]) is asyncio.current_task():
                    del self.est.oyendo[p["etiqueta"]]
        self.est.oyendo[p["etiqueta"]] = self.est.tarea(responde())

    def _procesa(self, m, t, mia):
        """Atiende un mensaje completo. Devuelve si procede confirmar la recepción."""
        yo = self.est.yo
        if m["clase"] == pr.ESTACIONES:
            self._aprende(m)
            return False
        if m["clase"] == pr.DIRECTO:
            if m["destino"] not in (pr.TODOS, yo, *self.est.grupos):
                self.est.puente.cruza(self, m["autor"], m["destino"], m["texto"])
                return False
        elif not mia:
            return False                          # ruta que va por otra estación
        if m["autor"] not in (yo, m["origen"]) and m["saltos"]:
            # quien lo trae sabe volver hasta el autor
            self.est.enlaza(m["origen"], [(m["autor"], m["saltos"], None)], self)
        if m["autor"] == yo:
            return True                           # ha dado la vuelta: se acepta y muere aquí
        if m["destino"] in (pr.TODOS, yo, *self.est.grupos):
            if m["clase"] == pr.RECIBO:
                self.est.bd.execute("update mensajes set estado='entregado' where mio=1 and tipo='msg' and otro=? and ident=?"
                                " and estado<>'entregado' and hora>?", (m["autor"], m["id"], time.time() - 8 * 86400))
                self.est.bd.commit()
                for f in self.est.bd.execute("select n from mensajes where mio=1 and tipo='msg' and otro=? and ident=?",
                                         (m["autor"], m["id"])).fetchall():
                    self.est.avisa_mensaje(f["n"])
                return True
            if self.est.nuevo("msg", m["autor"], m["destino"], m["id"], m["texto"]):
                self._mensaje(m, t)
            return True
        if m["clase"] == pr.RUTA and self.est.puente.cruza(self, m["autor"], m["destino"], m["texto"], m["id"]):
            return True                           # se llega por la otra radio
        if not self.activo or not self.est.reenvia or m["saltos"] >= pr.MAX_SALTOS:
            return False
        if self.est.nuevo("paso", m["clase"], m["autor"], m["destino"], m["id"]):
            self.est.guarda(red=self.clave, tipo="recibo" if m["clase"] == pr.RECIBO else "paso", otro=m["destino"], mio=0,
                         texto=m.get("texto", ""), hora=time.time(), estado="cola", ident=m["id"],
                         autor=m["autor"], previo=m["origen"], saltos=m["saltos"] + 1)
            self.est.mira.set()
        return True

    def _mensaje(self, m, t):
        otro = m["autor"] if m["destino"] == self.est.yo else m["destino"]
        ruta = m["clase"] == pr.RUTA
        real = autor_real(m["texto"])             # ha cruzado el puente de otra estación
        autor, texto = real or (m["autor"], m["texto"])
        if real and otro == m["autor"]:
            otro = autor
        firmada, vuelta = self.est.mando.recibe(autor, texto, self) if m["destino"] == self.est.yo else (False, None)
        self.est.guarda(red=self.clave, otro=otro, mio=0, texto=texto, hora=time.time(), estado="recibido", modo=t.modo.clave,
                     snr=round(t.snr), ident=m["id"], autor=autor, saltos=m["saltos"],
                     via=m["origen"] if real or (ruta and m["origen"] != m["autor"]) else None, auto=int(firmada))
        if vuelta:
            self.est.manda(autor, vuelta, auto=1, red=self.clave)
        if m["destino"] != self.est.yo:
            if real:
                self.est.puente.ya_cruzado(autor, texto)
            else:
                self.est.puente.cruza(self, autor, m["destino"], texto)
        if ruta and self.activo:    # el autor no nos oye directamente: recibo de vuelta
            self.est.guarda(red=self.clave, tipo="recibo", otro=m["autor"], mio=0, texto="", hora=time.time(), estado="cola",
                         ident=m["id"], autor=self.est.yo)
            self.est.mira.set()
        if otro == m["autor"]:
            self._contesta(m, t)
        elif otro == autor and self.activo:       # ha cruzado un puente
            self.est.consulta(autor, texto, self.clave)

    def puente_entregado(self, autor, ref, destino):
        self.est.guarda(red=self.clave, tipo="recibo", otro=autor, mio=0, texto="", hora=time.time(), estado="cola",
                        ident=int(ref), autor=destino)

    def _contesta(self, m, t):
        """Consultas al estilo de JS8Call: responde la estación, sin operador."""
        q = m["texto"].strip().upper()
        if self.activo and self.est.consulta(m["autor"], m["texto"], self.clave):
            return
        if not self.activo or not self.est.cfg["contesta"] or q not in ("INFO?", "SNR?", "HEARING?", "GRID?"):
            return
        if not self.est.puede_contestar(m["autor"]):
            return
        if q == "INFO?":
            r = "INFO: " + (self.est.cfg["info"] or "-")
        elif q == "GRID?":
            r = "GRID: " + (self.est.cfg["localizador"] or "-")
        elif q == "SNR?":
            r = f"SNR: {t.snr:+.0f} dB" + (f" (via {m['origen']})" if m["origen"] != m["autor"] else "")
        else:
            v = [f"{c['indicativo']} {c['snr']:+.0f}" for c in self.est.vecinos(self.clave) if c["indicativo"] != m["autor"]][:6]
            r = "HEARING: " + (", ".join(v) or "-")
        self.est.manda(m["autor"], r[:MAX_TEXTO], auto=1, red=self.clave)

    def _oido(self, ind, t, zona=None):
        nueva = ind not in {c["indicativo"] for c in self.est.vecinos(self.clave)}
        self.est.oido(ind, self, t.snr, t.modo.clave, zona, t.desvio)
        if self.fallos.pop(ind, None):
            self.est.mira.set()
        if nueva and self.activo and self.est.reenvia:
            self._novedad()                       # que los demás sepan que se llega a ella por aquí

    # -------------------------------------------------------- red
    def _novedad(self):
        self.con_zonas = 2                        # el anuncio y su repetición
        self.est.programa_anuncio()

    def _aprende(self, m):
        antes = set(self._alcance())
        self.est.enlaza(m["origen"], m["lista"], self, m["completa"])
        if self.activo and set(self._alcance()) - antes and self.est.reenvia:
            self._novedad()                       # hay destinos nuevos que contar a los demás
        self.est.mira.set()

    def _alcance(self):
        """{estación: (intermediarios, primer salto)} para lo que no se oye directamente."""
        vec = {c["indicativo"]: c["snr"] for c in self.est.vecinos(self.clave)}
        mejor = {}
        for v, lista in self.est.enlaces(self.clave).items():
            if v not in vec:
                continue
            for i, s in lista.items():
                if i != v and s <= pr.MAX_SALTOS:
                    mejor[i] = min(mejor.get(i, (9, 0, "")), (s, -vec[v], v))
        return {i: (s, v) for i, (s, _, v) in mejor.items() if i not in vec}

    def _ruta(self, destino, excluye=()):
        """Siguiente estación hacia el destino; él mismo si se intenta directo; None si no hay por dónde."""
        ahora = time.time()

        def mal(x):
            return x in excluye or ahora - self.fallos.get(x, 0) < 600
        vec = {c["indicativo"]: c["snr"] for c in self.est.vecinos(self.clave)}
        if destino in vec and not mal(destino):
            return destino
        op = [(l[destino], -vec[v], v) for v, l in self.est.enlaces(self.clave).items()
              if v in vec and not mal(v) and destino in l]
        if op:
            return min(op)[2]
        return None if mal(destino) else destino

    async def anuncia(self):
        yo = self.est.yo
        await self.est.canal_libre()
        tramas = [pr.trama_anuncio(yo, self.est.cfg["localizador"])]
        if self.est.reenvia:
            lista, completa = self._para_contar()
            if lista:
                tramas += pr.tramas_estaciones(yo, random.randrange(1024), lista, completa)
        v = VELOCIDAD[self.opcion("velocidad")]
        self.dura_anuncio = len(tramas) * v.segundos + self.est.previo
        await self._emite(tramas, v)

    def _para_contar(self):
        """Estaciones del próximo anuncio, y si son todas. Si no caben, se turnan: antes las nuevas y las
        que llevan más sin salir. La zona gasta 25 bits y casi nunca cambia: va con las novedades y cada 45 min."""
        ahora = time.time()
        lista = [(c["indicativo"], 1) for c in self.est.vecinos(self.clave)]
        lista += [(i, s + 1) for i, s in self.est.puente.al_otro_lado(self).items() if s < pr.MAX_SALTOS and i not in dict(lista)]
        lista += sorted(((i, s + 1) for i, (s, _) in self._alcance().items() if s < pr.MAX_SALTOS and i not in dict(lista)),
                        key=lambda x: x[1])
        completa = len(lista) <= pr.MAX_LISTA
        if not completa:
            lista = sorted(lista, key=lambda x: self.contadas.get(x[0], 0))[:pr.MAX_LISTA]
        zonas, salida = self.est.zonas(), []
        for i, s in lista:
            z, (h, dicha) = zonas.get(i), self.dichas.get(i, (0, None))
            if not z or len(z) < 6 or (not self.con_zonas and z == dicha and ahora - h < 2700):
                z = None
            else:
                self.dichas[i] = (ahora, z)
            self.contadas[i] = ahora
            salida.append((i, s, z))
        self.con_zonas = max(0, self.con_zonas - 1)
        return salida, completa

    def periodo_anuncio(self):
        """Entre todos los que nos oímos, los anuncios no deben pasar del 10 % del tiempo de canal."""
        if not super().periodo_anuncio():
            return 0
        justo = (len(self.est.vecinos(self.clave)) + 1) * self.dura_anuncio / 0.10
        return max(super().periodo_anuncio(), min(justo, VIGENCIA / 2.2))

    # -------------------------------------------------------- transmisión
    async def _emite(self, tramas, velocidad):
        e = self.est
        async with e.antena:
            await e.suena(await asyncio.to_thread(modula, tramas, velocidad, e.audio.fs, e.amplitud, e.previo))

    def prepara(self, otro, texto, via=""):
        ident = random.randrange(1024)
        self._valida(otro, texto)
        return dict(texto=texto, ident=ident, modo=self.opcion("velocidad"))

    def _valida(self, otro, texto):
        """Con sitio de sobra para que otra estación lo reenvíe."""
        yo = self.est.yo or "30AAA000"
        pr.tramas_ruta(yo, otro, otro, yo, 0, 0, texto)

    def duracion(self, otro, texto, via=""):
        self._valida(otro, texto)
        n = len(pr.tramas_directo(self.est.yo or "30AAA000", otro, 0, texto))
        return dict(s=round(n * VELOCIDAD[self.opcion("velocidad")].segundos + self.est.previo, 1))

    def lista(self, f):
        r = self._ruta(f["otro"], (f["autor"], f["previo"]))
        oido = r and self.est.bd.execute("select oido from contactos where indicativo=?", (r,)).fetchone()
        return bool(r and ((oido and oido["oido"] > f["ultimo"]) or time.time() - f["ultimo"] > VIGENCIA))

    def lejanas(self):
        return self._alcance()

    def aviso(self):
        n = self.est.bd.execute("select count(*) c from mensajes where tipo='paso' and red=? and estado in "
                                "('cola','espera','enviando')", (self.clave,)).fetchone()["c"]
        return "" if not n else _("Guardas 1 mensaje de otros por reenviar.") if n == 1 else \
            _("Guardas {n} mensajes de otros por reenviar.", n=n)

    async def despacha(self, f):
        """Un trabajo hasta que avanza un salto, o queda en espera."""
        n, yo = f["n"], self.est.yo
        if not f["ultimo"]:
            self.fallos.pop(f["otro"], None)      # primer intento, o la persona pide probar ya
        difusion = f["otro"] == pr.TODOS or f["otro"].startswith("@")
        hacia = f["otro"] if difusion else self._ruta(f["otro"], (f["autor"], f["previo"]))
        ok = False
        if hacia:
            if f["tipo"] == "recibo":
                tramas = pr.tramas_recibo(yo, hacia, f["otro"], f["autor"], f["ident"], f["saltos"])
            elif f["tipo"] == "msg" and hacia == f["otro"]:
                tramas = pr.tramas_directo(yo, hacia, f["ident"], f["texto"])
            else:
                tramas = pr.tramas_ruta(yo, hacia, f["otro"], f["autor"], f["ident"], f["saltos"], f["texto"])
            try:
                ok = await self._salto(n, tramas, hacia, f["ident"] & 31)
            except Exception as e:
                if not self.est.error:
                    self.est.avisa(dict(t="error", texto=str(e)))
            finally:
                self.espera = None
        self.est.bd.execute("update mensajes set ultimo=?, intentos=intentos+1, via=case when mio=1 then ? else via end where n=?",
                        (time.time(), hacia if hacia != f["otro"] else None, n))
        if ok:
            actual = self.est.bd.execute("select estado from mensajes where n=?", (n,)).fetchone()["estado"]
            if difusion:
                self.est.pon_estado(n, "enviado")
            elif f["tipo"] != "msg":
                self.est.pon_estado(n, "hecho")
            elif actual != "entregado":           # el recibo pudo adelantarse
                self.est.pon_estado(n, "entregado" if hacia == f["otro"] else "camino")
            return
        if hacia:
            self.fallos[hacia] = time.time()
        otra = hacia and self._ruta(f["otro"], (f["autor"], f["previo"]))
        self.est.pon_estado(n, "cola" if otra else "espera")

    async def _salto(self, n, tramas, hacia, etiqueta):
        """Entrega a la estación de al lado, repitiendo lo que pida. True si lo confirma."""
        todas = (1 << len(tramas)) - 1
        i = VELOCIDADES.index(VELOCIDAD[self.opcion("velocidad")])
        e = dict(hacia=hacia, etiqueta=etiqueta, todas=todas, faltan=todas, llega=asyncio.Event())
        sin_respuesta = 0
        for _ in range(INTENTOS + 3):
            modo = VELOCIDADES[i]
            await self.est.canal_libre(sin_respuesta)
            self.est.pon_estado(n, "enviando", modo.clave)
            e["llega"].clear()
            difusion = hacia == pr.TODOS or hacia.startswith("@")
            self.espera = None if difusion else e
            # la trama 0 lleva el nombre de la estación: va siempre, también al repetir
            await self._emite([t for k, t in enumerate(tramas) if k == 0 or e["faltan"] >> k & 1], modo)
            if difusion:
                return True
            # el otro puede esperar 1,7 tramas antes de pedir las que faltan
            limite = 3.2 * modo.segundos + 2.0 + 2 * self.est.previo + 2 * sin_respuesta      # por si el otro va lento
            tope = time.monotonic() + limite + 15
            while True:
                try:
                    await asyncio.wait_for(e["llega"].wait(), limite)
                    break
                except asyncio.TimeoutError:
                    limite = self.est.atraso()    # la respuesta puede estar en el audio que falta por atender
                    if limite < 0.5 or time.monotonic() > tope:
                        break
            if not e["llega"].is_set():
                sin_respuesta += 1
                e["faltan"] = todas
                if sin_respuesta >= INTENTOS:
                    break
                i = min(i + 1, len(VELOCIDADES) - 1) if sin_respuesta >= 2 else i   # baja de velocidad
                continue
            if e["faltan"] == 0:
                return True
        return False


MODO = ModoChat
