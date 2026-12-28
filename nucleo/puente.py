"""Puente entre las dos radios: lo que llega por una sale por la otra.

Qué pasa: los mensajes para todos y para los grupos de la estación, y los dirigidos a alguien a quien se llega por la
otra radio. Qué no: lo que es para nosotros, las respuestas automáticas, las consultas y lo que ya ha cruzado un puente.
Con esto último no puede haber bucles, por muchos puentes que se oigan entre sí.

En el texto va quién lo escribió: «30ABC1> hola», o «HOLA *DE* 30ABC1» en JS8Call, que es su forma de decirlo.
"""
import re
import time
import unicodedata
from .comun import TODOS, indicativo_valido
from .idioma import _

RE_ANTES = re.compile(r"^([A-Z0-9/]{3,9})> ?(.+)$", re.S)
RE_DETRAS = re.compile(r"^(.+?)\s*\*DE\* ([A-Z0-9/]{3,9})$", re.S)
CONSULTAS = re.compile(r"^(INFO|SNR|HEARING|GRID|STATUS|AGN|QUERY MSGS|QUERY MSG)\b.{0,12}\?$|^QUERY |^(ACK|YES|NO)$|"
                       r"^(INFO|SNR|HEARING|GRID|STATUS|HEARTBEAT|CQ)\b[: ]", re.I)
COLA = 12                                         # como mucho, mensajes de puente esperando turno en cada radio


def autor_real(texto):
    """(autor, texto) si el mensaje ha cruzado un puente; si no, None."""
    m = RE_ANTES.match(texto)
    if m:
        return m[1], m[2]
    m = RE_DETRAS.match(texto)
    return (m[2], m[1]) if m else None


def _huella(texto):
    """El mismo mensaje pierde acentos y minúsculas al pasar por JS8Call."""
    t = unicodedata.normalize("NFKD", texto).upper()
    return re.sub(r"[^A-Z0-9]", "", t)[:40] or texto[:40]


class Puente:
    def __init__(self, est):
        self.est = est
        self.vistos = {}                          # (autor, huella) -> hora

    @property
    def abierto(self):
        return bool(self.est.cfg["puente"]) and len(self.est.radios) > 1

    def _otro(self, modo):
        """El modo con el que transmite la otra radio."""
        r = self.est.radios
        return r[1 - r.index(modo.est)].elegido if len(r) > 1 and modo.est in r else None

    def alcanza(self, modo, ind):
        """¿Se llega antes a esa estación por la otra radio que por esta? Lo que otros dicen aquí de ella puede
        ser un camino que pasa por nosotros, así que no basta con que se la conozca."""
        otro = self._otro(modo) if self.abierto else None
        return bool(otro and otro.distancia(ind) < modo.distancia(ind))

    def vecinas(self, modo):
        """Estaciones de la otra radio, para que las de esta sepan que se llega a ellas por aquí."""
        otro = self._otro(modo) if self.abierto else None
        return [c["indicativo"] for c in self.est.vecinos(otro.clave)] if otro else []

    def al_otro_lado(self, modo):
        """{estación: intermediarios} de todo lo que se alcanza por la otra radio, aunque sea a través de otras."""
        otro = self._otro(modo) if self.abierto else None
        if not otro:
            return {}
        v = {i: s for i, (s, __) in otro.lejanas().items()}
        v.update((c["indicativo"], 0) for c in self.est.vecinos(otro.clave))
        return {i: s for i, s in v.items() if indicativo_valido(i) and i != self.est.yo}

    def _repetido(self, autor, texto):
        ahora, k = time.time(), (autor, _huella(texto))
        self.vistos = {c: h for c, h in self.vistos.items() if ahora - h < 900}
        ya = k in self.vistos
        self.vistos[k] = ahora
        return ya

    def ya_cruzado(self, autor, texto):
        """Se ha oído un mensaje que ha pasado otro puente: que el nuestro no lo repita."""
        self._repetido(autor, texto)
        for f in self.est.bd.execute("select m.n from mensajes m join puente p on p.n=m.n where m.estado='cola' and p.autor=?",
                                     (autor,)).fetchall():
            t = self.est.bd.execute("select texto from mensajes where n=?", (f["n"],)).fetchone()["texto"]
            r = autor_real(t.removeprefix("MSG "))
            if r and _huella(r[1]) == _huella(texto):
                self.est.pon_estado(f["n"], "cancelado")

    def cruza(self, modo, autor, destino, texto, ref=""):
        """Mensaje oído en `modo`. True si va a salir por la otra radio.
        ref: con qué lo reconoce ese modo, para avisar al autor cuando llegue."""
        est, otro = self.est, self._otro(modo)
        if not self.abierto or not modo.activo or otro is None or autor == est.yo or destino == est.yo:
            return False
        if autor_real(texto) or CONSULTAS.search(texto.strip()):
            return False
        if destino != TODOS and not destino.startswith("@") and not self.alcanza(modo, destino):
            return False
        if self._repetido(autor, f"{destino} {texto}" if destino != TODOS else texto):
            return True                           # la repetición de uno que ya pasó: se da por aceptado
        n = est.bd.execute("select count(*) c from mensajes m join puente p on p.n=m.n where m.red=? and m.estado in "
                           "('cola','enviando')", (otro.clave,)).fetchone()["c"]
        if n >= COLA:
            est.avisa(dict(t="error", texto=_("Puente: hay demasiados mensajes esperando en {modo} y no se pasa el de {e}",
                                              modo=otro.nombre, e=autor)))
            return False
        try:
            sale = otro.puentea(autor, destino, texto)
        except ValueError:                        # no hay forma de escribirlo en el otro modo
            sale = None
        if not sale:
            return False
        est.guarda(**{**dict(otro=destino, mio=1, hora=time.time(), estado="cola", autor=est.yo, auto=1, red=otro.clave), **sale},
                   puente=(modo.clave, autor, str(ref)))
        return True

    def entregado(self, n):
        """Un mensaje ha llegado: si había cruzado, se le dice al modo por el que entró."""
        f = self.est.bd.execute("select p.*, m.otro from puente p join mensajes m on m.n=p.n where p.n=?", (n,)).fetchone()
        if f and f["ref"] and self.abierto and f["red"] in self.est.modos:
            self.est.modos[f["red"]].puente_entregado(f["autor"], f["ref"], f["otro"])
