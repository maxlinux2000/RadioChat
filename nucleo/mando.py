"""Mando a distancia: órdenes en claro, firmadas con un código que vale una sola vez. Está descrito en PROTOCOLO.md.

Nada va cifrado: el código solo demuestra que quien manda tiene la clave, que nunca se transmite. RadioChat para Android
hace lo mismo en nucleo/Mando.java y Estacion.java: lo que se cambie aquí hay que cambiarlo allí.
"""
import hashlib
import hmac
import re
import secrets
import time
from .comun import MAX_TEXTO, indicativo_valido
from .idioma import _

VIDA = 600                                        # s: una orden que no ha llegado en este tiempo ya no se manda
LETRAS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"       # sin I, O, 0 ni 1, que se confunden
CIFRAS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RE_FIRMADO = re.compile(r"MANDO ([A-Z0-9][A-Z0-9 +]{1,60}) ([0-9A-Z]{6,8}) ([A-HJ-NP-Z2-9]{8})")
RE_ORDEN = re.compile(r"RPT ON|RPT OFF(?: ([1-9][0-9]?)H)?|BRG ON|BRG OFF|ESTADO")
RE_LLEVADO = re.compile(r"(?:[A-Z0-9/]{3,9}[>»] )?MANDO .+ [0-9A-Z]{6,8} [A-HJ-NP-Z2-9]{8}")


def nueva_clave():
    return "".join(secrets.choice(LETRAS) for __ in range(16))


def limpia_clave(s):
    """La clave tal como se guarda, o None. Admite guiones, espacios y minúsculas."""
    s = re.sub("[^A-Z0-9]", "", str(s).upper())
    return s if re.fullmatch("[A-HJ-NP-Z2-9]{16}", s) else None


def codigo(clave, tipo, de, para, texto, numero):
    """tipo: O una orden, R una respuesta. Van los dos nombres, para que no sirva para otra estación ni de parte de otra."""
    h = hmac.new(clave.encode(), "|".join((tipo, de, para, texto, numero)).encode(), hashlib.sha256).digest()
    v = int.from_bytes(h[:5], "big")
    return "".join(LETRAS[v >> i & 31] for i in range(35, -1, -5))


def en_letras(n):
    s = ""
    while n:
        n, r = divmod(n, 36)
        s = CIFRAS[r] + s
    return s.rjust(6, "0")


def firma(clave, tipo, de, para, texto, numero):
    n = en_letras(numero)
    return f"MANDO {texto} {n} {codigo(clave, tipo, de, para, texto, n)}"


def vale(clave, tipo, de, para, m):
    return hmac.compare_digest(codigo(clave, tipo, de, para, m[1], m[2]), m[3])


def caducada(f):
    """¿Es una orden que llega tarde? Haría algo que ya no se quiere."""
    return time.time() - f["hora"] > VIDA and bool(RE_LLEVADO.fullmatch(f["texto"] or ""))


class Mando:
    def __init__(self, est):
        self.est = est

    def _pon(self, avisa=True, **k):
        self.est.cfg = {**self.est.cfg, **k}
        self.est._graba_config()
        if avisa:
            self.est.avisa(self.ficha())

    def ficha(self):
        """Lo que ve la página. De las claves de otras solo se dice cuáles hay."""
        c = self.est.cfg
        return dict(t="mando", mando=c["mando"], parado=c["parado"], llaves=sorted(c["llaves"]))

    # -------------------------------------------------------- quien obedece
    @property
    def parado(self):
        """Parada desde el mando: 0 no, -1 hasta nueva orden, o hasta qué hora."""
        h = self.est.cfg["parado"]
        return h < 0 or h > time.time()

    def repite(self):
        c = self.est.cfg
        if self.parado:
            return False
        r = self.est.modos.get("rattlegram")
        return bool(c["modos"]["rattlegram"]["repetidor"] if r and r.activo else c["reenvio"])

    def activa(self, si, clave=None):
        """Obedecer o no. Al activarlo se estrena clave, o se usa la que ha creado otra estación."""
        c = limpia_clave(clave) if clave else nueva_clave()
        if si and not c:
            raise ValueError(_("La clave son 16 letras y cifras, sin I, O, 0 ni 1"))
        # con la misma clave, las órdenes ya usadas siguen sin valer
        self._pon(mando=c if si else "", mando_n=self.est.cfg["mando_n"] if si and c == self.est.cfg["mando"] else 0)

    def reanuda(self):
        self._pon(parado=0)
        self._anuncia(5)
        self.est._despierta()

    def tic(self):
        if 0 < self.est.cfg["parado"] <= time.time():
            self.reanuda()                        # acabó la parada que se pidió por horas

    def _anuncia(self, s):
        for r in self.est.radios:                 # que los demás sepan si se puede contar con ella
            ya = time.monotonic() + s
            if r.elegido.periodo_anuncio():
                r.anuncio_en = ya if r.anuncio_en is None else min(r.anuncio_en, ya)

    def recibe(self, autor, texto, modo):
        """(si la firma vale, qué contestar). (False, None) si no es del mando."""
        m = RE_FIRMADO.fullmatch(texto)
        if not m:
            return False, None
        if m[1].startswith(("OK ", "NO ")):
            return self._respuesta(autor, m), None
        clave, yo = self.est.cfg["mando"], self.est.yo
        if not clave or not modo.activo or not vale(clave, "O", autor, yo, m):
            return False, None
        r = self._obedece(autor, m)
        return True, r and firma(clave, "R", yo, autor, r, int(m[2], 36))

    def _obedece(self, de, m):
        c, n, q = self.est.cfg, int(m[2], 36), m[1]
        if n == c["mando_n"]:                     # la misma otra vez: ya se contestó
            return None
        if n < c["mando_n"]:
            return "NO VIEJA " + en_letras(c["mando_n"]) if self.est.puede_contestar("mando|" + de) else None
        self._pon(False, mando_n=n)
        o = RE_ORDEN.fullmatch(q)
        if not o or (q.startswith("BRG") and len(self.est.radios) < 2):
            return "NO ORDEN"
        horas = ""
        if q == "RPT ON":
            r = self.est.modos.get("rattlegram")
            if r and r.activo:
                ms = {k: dict(v) for k, v in c["modos"].items()}
                ms["rattlegram"]["repetidor"] = 1
                self._pon(parado=0, modos=ms)
            else:
                self._pon(parado=0, reenvio=1)
            self.est._despierta()
        elif q.startswith("RPT OFF"):
            horas = f" {o[1]}H" if o[1] else ""
            self._pon(parado=time.time() + int(o[1]) * 3600 if o[1] else -1)
        elif q.startswith("BRG"):
            self.est.pon_puente(q == "BRG ON")
        elif self.parado and c["parado"] > 0:
            horas = f" {max(1, min(99, int((c['parado'] - time.time()) / 3600 + .5)))}H"
        if q != "ESTADO":
            self._anuncia(60)
        r = "OK RPT " + ("ON" if self.repite() else "OFF" + horas)
        if len(self.est.radios) > 1:
            r += " BRG " + ("ON" if self.est.cfg["puente"] else "OFF")
        return r

    # -------------------------------------------------------- quien manda
    def _llave(self, otro, **k):
        ll = self.est.cfg["llaves"]
        self._pon(False, llaves={**ll, otro: {**ll[otro], **k}})

    def _respuesta(self, de, m):
        """Contestación a una orden nuestra. Solo vale la de la última que se le mandó."""
        ll = self.est.cfg["llaves"].get(de)
        if not ll or int(m[2], 36) != ll["n"] or not vale(ll["clave"], "R", de, self.est.yo, m):
            return False
        v = re.fullmatch("NO VIEJA ([0-9A-Z]{6,8})", m[1])
        if v:                                     # otro mando con el reloj adelantado: la siguiente pasará por delante
            self._llave(de, n=max(ll["n"], int(v[1], 36)))
        return True

    def ordena(self, otro, orden):
        ll = self.est.cfg["llaves"].get(otro)
        if not ll:
            raise ValueError(_("Falta la clave de esa estación"))
        if not RE_ORDEN.fullmatch(orden):
            raise ValueError(_("Hay una opción no válida"))
        if self.est.elegido.programa != "RadioChat":
            raise ValueError(_("El mando a distancia solo funciona entre estaciones con RadioChat"))
        n = max(ll["n"] + 1, int(time.time()))    # la hora sirve de contador: crece siempre, también desde varios sitios
        t = firma(ll["clave"], "O", self.est.yo, otro, orden, n)
        assert len(t) <= MAX_TEXTO
        self.est.manda(otro, t)
        self._llave(otro, n=n)

    def clave(self, otro):
        return self.est.cfg["llaves"].get(otro, {}).get("clave", "")

    def llave(self, otro, clave, crea=False):
        """La clave de otra estación, para mandarle. Vacía: se olvida, o se crea una si no la hay."""
        otro = str(otro).strip().upper()
        if crea:
            clave = self.clave(otro) or nueva_clave()
        c = limpia_clave(clave)
        if str(clave).strip() and not c:
            raise ValueError(_("La clave son 16 letras y cifras, sin I, O, 0 ni 1"))
        if not indicativo_valido(otro) or otro == self.est.yo:
            raise ValueError(_("Nombre de estación no válido, por ejemplo 30XYZ123"))
        ll = {k: v for k, v in self.est.cfg["llaves"].items() if k != otro}
        if c:
            ll[otro] = dict(clave=c, n=self.est.cfg["llaves"][otro]["n"] if self.clave(otro) == c else 0)
        self._pon(llaves=ll)
