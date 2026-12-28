"""Nombres de estación, grupos, zonas y distancias: lo que comparten todos los modos."""
import math
import re

VERSION = "0.19.0"
TODOS = "TODOS"
NOTAS = "#NOTAS"       # la conversación con uno mismo: nunca se transmite
MAX_APUNTE = 10000
MAX_TEXTO = 128
MAX_NOTA = 60
VIGENCIA = 3600       # s que se da por buena una estación oída o una ruta
RE_LOCALIZADOR = re.compile(r"^[A-R]{2}[0-9]{2}[A-X]{2}$")


def indicativo_valido(c):
    """Nombre de estación, CB (30XYZ123) o radioaficionado (EA4ABC/P): letras y cifras, 3 a 9."""
    if "/" in c and not (len(c) <= 8 and re.match(r"^[A-Z0-9]+/[A-Z0-9]+$", c)):
        return False
    return bool(re.match(r"^[A-Z0-9/]{3,9}$", c) and re.search("[A-Z]", c) and re.search("[0-9]", c))


def grupo_valido(c):
    return bool(re.match(r"^@[A-Z0-9][A-Z0-9/]{1,9}$", c)) and c not in ("@ALLCALL", "@HB")


def _latlon(g):
    lon = (ord(g[0]) - 65) * 20 - 180 + int(g[2]) * 2 + (ord(g[4]) - 65 + .5) / 12
    lat = (ord(g[1]) - 65) * 10 - 90 + int(g[3]) + (ord(g[5]) - 65 + .5) / 24
    return math.radians(lat), math.radians(lon)


def distancia_km(a, b):
    (la, oa), (lb, ob) = _latlon(a), _latlon(b)
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((ob - oa) / 2) ** 2
    return 12742 * math.asin(min(1, math.sqrt(h)))
