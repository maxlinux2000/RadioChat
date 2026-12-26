"""Formato de mensajes de JS8Call, para hablar con el programa original.

Reescrito en Python a partir de varicode.cpp y jsc.cpp de JS8Call (GPLv3,
Jordan Sherer KN4CRD). El diccionario palabras.xz es la tabla JSC::map.
Una trama son 12 caracteres de 6 bits (72 bits) y 3 bits de tipo.
"""
import lzma
import re
import unicodedata
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
from nucleo.idioma import _
from nucleo.sistema import RECURSOS
from nucleo.modem import a_bits, a_entero

ALF64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-+"
ALF41 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ+-./?"
ALFNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ /@"
PRIMERA, ULTIMA, DATOS = 1, 2, 4                  # bits de tipo
LATIDO, COMPUESTO, COMPUESTO_DIR, DIRIGIDO = 0, 1, 2, 3
SIN_NOMBRE = "<....>"
TODOS = "@ALLCALL"
_NBASE = 37 * 36 * 10 * 27 ** 3
_NGRID, _USUARIO, _MAXGRID = 180 * 180, 180 * 180 + 10, (1 << 15) - 1

# grupos con código propio, en el orden de JS8Call
BASE = {g: _NBASE + i + 1 for i, g in enumerate((
    "<....> @ALLCALL @JS8NET @DX/NA @DX/SA @DX/EU @DX/AS @DX/AF @DX/OC @DX/AN @REGION/1 @REGION/2 "
    "@REGION/3 @GROUP/0 @GROUP/1 @GROUP/2 @GROUP/3 @GROUP/4 @GROUP/5 @GROUP/6 @GROUP/7 @GROUP/8 @GROUP/9 "
    "@COMMAND @CONTROL @NET @NTS @RESERVE/0 @RESERVE/1 @RESERVE/2 @RESERVE/3 @RESERVE/4 @APRSIS @RAGCHEW "
    "@JS8 @EMCOMM @ARES @MARS @AMRRON @RACES @RAYNET @RADAR @SKYWARN @CQ @HB @QSO @QSOPARTY @CONTEST "
    "@FIELDDAY @SOTA @IOTA @POTA @QRP @QRO "
).split())}
_BASE_INV = {v: k for k, v in BASE.items()}
CQS = ["CQ CQ CQ", "CQ DX", "CQ QRP", "CQ CONTEST", "CQ FIELD", "CQ FD", "CQ CQ", "CQ"]
ORDENES = {" SNR?": 0, "?": 0, " DIT DIT": 1, " NACK": 2, " HEARING?": 3, " GRID?": 4, ">": 5, " STATUS?": 6,
           " STATUS": 7, " HEARING": 8, " MSG": 9, " MSG TO:": 10, " QUERY": 11, " QUERY MSGS": 12, " QUERY MSGS?": 12,
           " QUERY CALL": 13, " ACK": 14, " GRID": 15, " INFO?": 16, " INFO": 17, " FB": 18, " HW CPY?": 19, " SK": 20,
           " RR": 21, " QSL?": 22, " QSL": 23, " CMD": 24, " SNR": 25, " NO": 26, " YES": 27, " 73": 28,
           " HEARTBEAT SNR": 29, " AGN?": 30, " ": 31}
NOMBRE_ORDEN = {}
for _k, _v in ORDENES.items():
    NOMBRE_ORDEN.setdefault(_v, _k)
CON_SUMA = {5, 9, 10, 11, 12, 13, 24}             # llevan CRC-16 al final del texto
PREGUNTAS = ("INFO?", "SNR?", "HEARING?", "GRID?", "STATUS?", "AGN?", "QUERY MSGS", "QUERY MSGS?")
_RE_ORDEN = re.compile(
    r"^(\s?(?:AGN[?]|QSL[?]|HW CPY[?]|MSG TO[:]|SNR[?]|INFO[?]|GRID[?]|STATUS[?]|QUERY MSGS[?]|HEARING[?]|"
    r"(?:(?:STATUS|HEARING|QUERY CALL|QUERY MSGS|QUERY|CMD|MSG|NACK|ACK|73|YES|NO|HEARTBEAT SNR|SNR|QSL|RR|SK|FB|"
    r"INFO|GRID|DIT DIT)(?=[ ]|$))|[?> ]))((?<=SNR)\s?[-+]?(?:3[01]|[0-2]?[0-9]))?")
_RE_BASE = re.compile(r"^([0-9A-Z])?([0-9A-Z])([0-9])([A-Z])?([A-Z])?([A-Z])?(/P)?$")

_HUFF = dict(zip(" ETAOINSHRDLCUMWFGYPB.VK-+?!\"X0J1Q2Z3549867/", (
    "01 100 1101 0011 11111 11100 10111 10100 00011 00000 111011 110011 110001 101101 101011 001011 001001 000101 "
    "000011 1111011 1111001 1110100 1100101 1100100 1100001 1100000 1011001 1011000 1010101 1010100 0010101 0010100 "
    "0010001 0010000 0001001 0001000 0000101 0000100 11110101 11110100 11110001 11110000 11101011 11101010").split()))
_HUFF_INV = {v: k for k, v in _HUFF.items()}


# ------------------------------------------------ diccionario (códigos densos s=7, c=9)
@lru_cache(None)
def _tabla():
    p = lzma.decompress((RECURSOS / "modos" / "js8" / "palabras.xz").read_bytes()).split(b"\0")
    p = [w.decode("latin1") for w in p]
    ind = {}
    for i, w in enumerate(p):
        ind.setdefault(w, i)
    for w in (TODOS, p[-1]):                      # mal medidas en la tabla original
        ind.pop(w, None)
    return p, ind


_BASES = [0]
for _k in range(7):
    _BASES.append(_BASES[-1] + 7 * 9 ** _k)


def _codigo(i, espacio):
    n = bisect_right(_BASES, i) - 1               # nibbles de continuación
    j = i - _BASES[n]
    s = a_bits(j % 7, 4) + [int(espacio)]
    j //= 7
    for _ in range(n):
        s = a_bits(j % 9 + 7, 4) + s
        j //= 9
    return s


@lru_cache(4096)
def _parte(w):
    """Mejor división de una palabra en trozos del diccionario (menos bits)."""
    ind = _tabla()[1]
    mejor = [(0, ())] + [None] * len(w)
    for j in range(1, len(w) + 1):
        for i in range(max(0, j - 26), j):
            k = ind.get(w[i:j])
            if k is not None and mejor[i]:
                c = (mejor[i][0] + 4 * bisect_right(_BASES, k) + 1, mejor[i][1] + ((k, j - i),))
                if mejor[j] is None or c[0] < mejor[j][0]:
                    mejor[j] = c
    if mejor[-1] is None:
        raise ValueError(_("Hay caracteres que JS8Call no admite"))
    return mejor[-1][1]


def _comprime(t):
    """[(bits, caracteres)]"""
    out, pal = [], t.split(" ")
    for n, w in enumerate(pal):
        ult = n == len(pal) - 1
        if not w:
            if not ult:
                out.append((_codigo(_tabla()[1][" "], False), 1))
            continue
        trozos = _parte(w)
        for q, (k, largo) in enumerate(trozos):
            esp = q == len(trozos) - 1 and not ult
            out.append((_codigo(k, esp), largo + esp))
    return out


def _expande(b):
    p, _ = _tabla()
    out, i, j, n = "", 0, 0, 0
    while i + 4 <= len(b):
        v = a_entero(b[i:i + 4])
        i += 4
        if v >= 7:
            j, n = j * 9 + v - 7, n + 1
            if n > 6:
                break
            continue
        k = j * 7 + v + _BASES[n]
        if k >= len(p):
            break
        out += p[k]
        if i < len(b) and b[i]:
            out += " "
        i += 1
        j = n = 0
    return out


def _llena(prefijo, codigos):
    b, n = list(prefijo), 0
    for c, largo in codigos:
        if len(b) + len(c) >= 72:
            break
        b += c
        n += largo
    return b + [0] + [1] * (71 - len(b)), n


def _trama_texto(t, rapido):
    if rapido:
        return _llena([], _comprime(t))
    a, n = _llena([1, 1], _comprime(t))
    if all(c in _HUFF for c in t):
        h, m = _llena([1, 0], [([int(x) for x in _HUFF[c]], 1) for c in t])
        if m > n:
            return h, m
    return a, n


def _lee_texto(b, rapido):
    if 0 not in b:
        return ""
    fin = 71 - b[::-1].index(0)
    if rapido:
        return _expande(b[:fin])
    if b[1]:
        return _expande(b[2:fin])
    out, s = "", ""
    for x in b[2:fin]:
        s += str(x)
        if s in _HUFF_INV:
            out, s = out + _HUFF_INV[s], ""
    return out


# ------------------------------------------------ nombres, zona y suma de control
def compuesto(c):
    """Los nombres que no caben en 28 bits (todos los de CB) viajan en una trama propia."""
    return c not in BASE and not _RE_BASE.match(c)


def _nombre28(c):
    if c in BASE:
        return BASE[c]
    if c.endswith("/P"):
        c = c[:-2]
    if c.startswith("3DA0"):
        c = "3D0" + c[4:]
    if re.match("^3X[A-Z]", c):
        c = "Q" + c[2:]
    w = None
    for p in (c, " " + c):
        p = p.ljust(6)
        if len(p) == 6 and re.match(r"^[0-9A-Z ][0-9A-Z][0-9][A-Z ]{3}$", p):
            w = p
    if w is None:
        raise ValueError(_("JS8Call no admite el nombre {c}", c=c))
    v = ALFNUM.index(w[0]) * 36 + ALFNUM.index(w[1])
    v = v * 10 + int(w[2])
    for ch in w[3:]:
        v = v * 27 + ALFNUM.index(ch) - 10
    return v


def _lee28(v, portable):
    if v in _BASE_INV:
        return _BASE_INV[v]
    if v >= _NBASE:
        return None
    s = ""
    for _ in range(3):
        v, r = divmod(v, 27)
        s = ALFNUM[r + 10] + s
    v, r = divmod(v, 10)
    v, q = divmod(v, 36)
    s = (ALFNUM[v] + ALFNUM[q] + str(r) + s).strip()
    if s.startswith("3D0"):
        s = "3DA0" + s[3:]
    if re.match("^Q[A-Z]", s):
        s = "3X" + s[1:]
    return s + ("/P" if portable else "")


def _nombre50(c):
    w = re.sub("[^A-Z0-9 /@]", "", c)
    for k in (3, 7):
        if len(w) > k and w[k] != "/":
            w = w[:k] + " " + w[k:]
    w = w.ljust(11)[:11]
    v = 0
    for i, ch in enumerate(w):
        v = v * 2 + (ch == "/") if i in (3, 7) else v * 38 + ALFNUM.index(ch)
    return v


def _lee50(v):
    s = ""
    for i in range(10, -1, -1):
        if i in (3, 7):
            v, r = divmod(v, 2)
            s = "/ "[1 - r] + s
        else:
            v, r = divmod(v, 38 if i else 39)
            s = ALFNUM[r] + s
    return None if v else s.replace(" ", "")


def _zona15(g):
    if not re.match("^[A-R]{2}[0-9]{2}", g or ""):
        return _MAXGRID
    lon = 180 - 20 * (ord(g[0]) - 65) - 2 * int(g[2]) - 5 * 12.5 / 60
    lat = -90 + 10 * (ord(g[1]) - 65) + int(g[3]) + 2.5 * 12.5 / 60
    return (int(lon) + 180) // 2 * 180 + int(lat + 90)


def _lee_zona(v):
    if v >= _NGRID:
        return ""
    lat, lon = v % 180, v // 180 * 2 - 178
    n = int(60 * (180 - lon) / 5)
    return chr(65 + n // 240) + chr(65 + lat // 10) + str(n % 240 // 24) + str(lat % 10)


def suma(t, juego="utf8"):
    v = 0                                         # CRC-16/KERMIT, en base 41
    for o in t.encode(juego, "replace"):
        v ^= o
        for _ in range(8):
            v = v >> 1 ^ 0x8408 if v & 1 else v >> 1
    return ALF41[v // 1681] + ALF41[v % 1681 // 41] + ALF41[v % 41]


def _suma_vale(s, t):
    return s in (suma(t), suma(t, "cp1252"))      # Linux y Windows no la calculan igual con acentos


# ------------------------------------------------ tramas
def a_caracteres(b):
    return "".join(ALF64[a_entero(b[i:i + 6])] for i in range(0, 72, 6))


def _t_compuesta(nombre, tipo, extra, bits3=0):
    return a_bits(tipo, 3) + a_bits(_nombre50(nombre), 50) + a_bits(extra, 16) + a_bits(bits3, 3)


def _snr6(num):
    return max(-30, min(31, int(num))) + 31 if num else 0


def limpia(texto, ascii_solo=False):
    """Texto tal como saldrá: mayúsculas y solo caracteres que JS8Call conoce."""
    ind, out = _tabla()[1], ""
    for ch in re.sub(r"\s+", " ", unicodedata.normalize("NFC", texto).upper()).strip():
        if ch not in ind or (ascii_solo and ord(ch) > 126):
            sin = "".join(c for c in unicodedata.normalize("NFKD", ch) if c in ind and ord(c) < 127)
            ch = sin or {"¿": "", "¡": "", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", "€": "EUR"}.get(ch)
            if ch is None:
                raise ValueError(_("JS8Call no admite emojis ni ese tipo de símbolos"))
        out += ch
    return out


def tramas_latido(yo, zona, cq=False):
    v = _zona15(zona)
    return [(_t_compuesta(yo, LATIDO, v | (1 << 15 if cq else 0)), PRIMERA | ULTIMA)]


def parte_orden(texto, crudo=False):
    """'SNR -05 HOLA' -> (' SNR', -5, ' HOLA'). Sin orden, devuelve (' ', ..., texto)."""
    linea = texto if texto[:1] in (">", "?") else " " + texto
    m = _RE_ORDEN.match(linea)
    num = (m[2] or "").strip()
    return m[1], num if crudo else int(num) if num else None, linea[m.end():]


def tramas_mensaje(yo, zona, otro, texto, rapido):
    """Mensaje para `otro`. `texto` puede empezar por una orden: 'MSG ...', 'SNR -05', 'INFO?', '>...'."""
    cmd, num, resto = parte_orden(texto, True)
    cod = ORDENES[cmd]
    if compuesto(yo) or compuesto(otro):
        if cmd in (" SNR", " HEARTBEAT SNR"):
            extra = (2 | (cmd == " HEARTBEAT SNR")) << 6 | _snr6(num)
        else:
            extra = cod
        t = [_t_compuesta(yo, COMPUESTO, _zona15(zona)), _t_compuesta(otro, COMPUESTO_DIR, _USUARIO + extra)]
    else:
        t = [a_bits(DIRIGIDO, 3) + a_bits(_nombre28(yo), 28) + a_bits(_nombre28(otro), 28) + a_bits(cod, 5)
             + [int(yo.endswith("/P")), int(otro.endswith("/P"))] + a_bits(_snr6(num), 6)]
    out = [(b, 0) for b in t]
    if cod in CON_SUMA and resto:
        resto = resto.lstrip()
        resto += " " + suma(resto)
    while resto:
        b, n = _trama_texto(resto, rapido)
        out.append((b, DATOS if rapido else 0))
        resto = resto[n:]
    out[0] = (out[0][0], out[0][1] | PRIMERA)
    out[-1] = (out[-1][0], out[-1][1] | ULTIMA)
    return out


def lee_trama(b, tipo):
    """72 bits y tipo -> dict, o None."""
    if tipo & DATOS or b[0]:
        t = _lee_texto(b, bool(tipo & DATOS))
        return dict(t="texto", texto=t) if t else None
    clase = a_entero(b[:3])
    if clase == DIRIGIDO:
        n = a_entero(b[66:72])
        de, a, cod = _lee28(a_entero(b[3:31]), b[64]), _lee28(a_entero(b[31:59]), b[65]), a_entero(b[59:64])
        if not de or not a or cod not in NOMBRE_ORDEN:
            return None
        return dict(t="dirigido", de=de, a=a, orden=NOMBRE_ORDEN[cod], num=n - 31 if n else None)
    nombre, extra, bits3 = _lee50(a_entero(b[3:53])), a_entero(b[53:69]), a_entero(b[69:72])
    if not nombre or not re.match(r"^@?[A-Z0-9/]{2,}$", nombre):
        return None
    if clase == LATIDO:
        zona = _lee_zona(extra & _MAXGRID)
        if not (re.search("[0-9]", nombre) and re.search("[A-Z]", nombre)):
            return None
        return dict(t="latido", de=nombre, zona=zona, cq=CQS[bits3] if extra >> 15 else None)
    if clase == COMPUESTO:
        return dict(t="de", de=nombre, zona=_lee_zona(extra))
    if _USUARIO <= extra < _MAXGRID:
        v, num = extra - _USUARIO, None
        if v & 128:
            cod, num = (29 if v & 64 else 25), (v & 63) - 31
        else:
            cod = v & 127
        if cod in NOMBRE_ORDEN:
            return dict(t="a", a=nombre, orden=NOMBRE_ORDEN[cod], num=num)
    return None


class Montador:
    """Une las tramas de cada emisión, que se distinguen por su frecuencia."""
    def __init__(self):
        self.abiertos = []

    def mete(self, b, tipo, hz, inicio, periodo, **extra):
        """hz: frecuencia; inicio y periodo en segundos. Devuelve los mensajes terminados."""
        d = lee_trama(b, tipo)
        if d is None:
            return []
        salida, m = [], None
        for x in self.abiertos:
            if abs(x["hz"] - hz) < 12 and x["periodo"] == periodo and 0 < inicio - x["fin"] < 3.5 * periodo:
                m = x
        if m and tipo & PRIMERA:                  # empieza otro sin que terminara el anterior
            self.abiertos.remove(m)
            salida.append(self._cierra(m, False))
            m = None
        if m is None:
            m = dict(de=None, a=None, orden=None, num=None, zona="", texto="", cq=None, hz=hz, periodo=periodo,
                     roto=not tipo & PRIMERA, latido=False)
            self.abiertos.append(m)
        elif inicio - m["fin"] > 1.5 * periodo:
            m["roto"] = True
            m["texto"] += "…"
        m.update(extra, fin=inicio, hz=hz)
        for k in ("de", "a", "orden", "num", "zona", "cq"):
            if d.get(k) not in (None, "", SIN_NOMBRE):
                m[k] = d[k]
        m["latido"] |= d["t"] == "latido"
        m["texto"] += d.get("texto", "")
        if tipo & ULTIMA:
            self.abiertos.remove(m)
            salida.append(self._cierra(m, True))
        return [s for s in salida if s]

    def caduca(self, ahora):
        out = [m for m in self.abiertos if ahora - m["fin"] > 3.5 * m["periodo"]]
        self.abiertos = [m for m in self.abiertos if m not in out]
        return [s for s in (self._cierra(m, False) for m in out) if s]

    def _cierra(self, m, entero):
        m["entero"] = entero and not m["roto"]
        if m["de"] is None:                       # texto sin cabecera: "30ABC456: HOLA"
            q = re.match(r"^([A-Z0-9/]{3,11}): ?(.*)$", m["texto"], re.S)
            if not q or not re.search("[0-9]", q[1]):
                return None
            m["de"], m["texto"] = q[1], q[2]
        if m["orden"] and ORDENES[m["orden"]] in CON_SUMA and m["texto"]:
            t, _, s = m["texto"].rstrip(" ").rpartition(" ")
            if len(s) == 3 and _suma_vale(s, t):
                m["texto"] = t
            else:
                m["entero"] = False
        m["texto"] = m["texto"].strip()
        return m
