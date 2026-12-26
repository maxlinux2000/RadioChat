"""Formato de los mensajes sobre tramas de 75 bits. Todo viaja en claro.

Trama de datos   : 0 | índice 4 | etiqueta 5 | carga 65
  carga índice 0 : quien transmite 47 | nº tramas-1 4 | clase 2 | resumen de a quién va este salto 12
  resto (seguido): id 10 | CRC-16 16 | contenido | relleno con ceros
  contenido según la clase:
    0 directo    : destino 47 (estación, grupo o todos) | texto (Huffman)
    1 ruta       : destino final 47 | autor 47 | saltos 2 | texto
    2 recibo     : destino final 47 | quien lo recibió 47 | saltos 2   (id = el del mensaje recibido)
    3 estaciones : nº 3 | por cada una: nombre 47, saltos 2 | 1 | lista completa 1 | por cada una: 0, o 1 y su zona 25
                   (lo que va detrás de los nombres lo ignoran las versiones anteriores a la 0.8)
Trama de control : 1 | origen 47 | subtipo 2 | 25 bits
  0 = confirmación de un salto: etiqueta 5 | resumen del destinatario 4 | tramas que faltan 16
  1 = anuncio     : localizador de 6 caracteres
"""
import heapq
import re
from nucleo.idioma import _
from nucleo.modem import BITS, a_bits, a_entero, crc
from nucleo.comun import MAX_TEXTO, RE_LOCALIZADOR, TODOS, indicativo_valido

CARGA = 65
_A37 = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_A38 = _A37 + "/"
_GRUPOS = 37 ** 9 + 38 ** 8


def codifica_indicativo(c):
    if c == TODOS:
        return 0
    if c.startswith("@"):                         # grupo: hasta 8 letras o cifras
        if not re.match(r"^@[A-Z0-9]{2,8}$", c):
            raise ValueError(_("Los grupos llevan @ y de 2 a 8 letras o cifras, por ejemplo @MADRID"))
        v = 0
        for ch in c[1:].ljust(8):
            v = v * 37 + _A37.index(ch)
        return _GRUPOS + v
    if not indicativo_valido(c):
        raise ValueError(_("Nombre de estación no válido (3 a 9 letras y cifras, por ejemplo 30XYZ123): {c}", c=c))
    abc, largo, v = (_A38, 8, 0) if "/" in c else (_A37, 9, 0)
    for ch in c.ljust(largo):
        v = v * len(abc) + abc.index(ch)
    return v + (37 ** 9 if "/" in c else 0)


def descifra_indicativo(v):
    if v == 0:
        return TODOS
    abc, largo = (_A37, 9)
    if v >= 37 ** 9:
        abc, largo, v = _A38, 8, v - 37 ** 9
        if v >= 38 ** 8:
            v -= 38 ** 8
            if v >= 37 ** 8:
                return None
            abc, largo = _A37, 8
            s = ""
            for _ in range(8):
                v, r = divmod(v, 37)
                s = _A37[r] + s
            s = s.rstrip()
            return "@" + s if len(s) > 1 and " " not in s else None
    s = ""
    for _ in range(largo):
        v, r = divmod(v, len(abc))
        s = abc[r] + s
    s = s.rstrip()
    return s if indicativo_valido(s) else None


def resumen(c, bits):
    return crc(a_bits(codifica_indicativo(c), 47), 16, 0x1021, 0xFFFF) & ((1 << bits) - 1)


# ------------------------------------------------ localizador y distancia
def codifica_localizador(g):
    g = g.upper()
    if not RE_LOCALIZADOR.match(g):
        raise ValueError(_("Localizador no válido; ejemplo: IN80DK"))
    d = [ord(g[0]) - 65, ord(g[1]) - 65, int(g[2]), int(g[3]), ord(g[4]) - 65, ord(g[5]) - 65]
    v = 0
    for x, b in zip(d, (18, 18, 10, 10, 24, 24)):
        v = v * b + x
    return v


def descifra_localizador(v):
    if v >= 18 * 18 * 100 * 576:
        return None
    d = []
    for b in (24, 24, 10, 10, 18, 18):
        v, r = divmod(v, b)
        d.insert(0, r)
    return chr(65 + d[0]) + chr(65 + d[1]) + str(d[2]) + str(d[3]) + chr(65 + d[4]) + chr(65 + d[5])


# ------------------------------------------------ texto: Huffman fijo pensado para español
# Los pesos forman parte del protocolo: cambiarlos rompe la compatibilidad.
_PESOS = {" ": 1700, "\0": 8, "\1": 90}           # \0 = escape Unicode, \1 = fin de texto
_PESOS.update(zip("eaosrnidlctumpbgvyqhfzjxkw",
                  (1150, 1050, 760, 640, 600, 590, 550, 470, 460, 370, 390, 350, 270, 230, 110,
                   105, 95, 85, 85, 80, 60, 40, 45, 18, 12, 8)))
_PESOS.update(zip("áéíóúñü", (42, 40, 50, 60, 16, 25, 3)))
_PESOS.update(zip("EAOSRNIDLCTUMPBGVYQHFZJXKW",
                  (36, 32, 14, 24, 16, 16, 14, 16, 16, 24, 18, 10, 24, 22, 20, 12, 12, 12, 14, 18, 10, 5, 8, 4, 4, 4)))
_PESOS.update(zip("0123456789", (50, 46, 42, 34, 30, 32, 24, 28, 24, 24)))
_PESOS.update(zip(".,?¿!¡:;-/()'\"+@%€=&#*\n", (110, 90, 40, 26, 34, 14, 26, 4, 14, 10, 8, 8, 4, 4, 5, 3, 3, 3, 3, 2, 2, 2, 5)))


def _arbol():
    m = [(p, i, c) for i, (c, p) in enumerate(sorted(_PESOS.items()))]
    heapq.heapify(m)
    n = len(m)
    while len(m) > 1:
        a, b = heapq.heappop(m), heapq.heappop(m)
        heapq.heappush(m, (a[0] + b[0], n, (a[2], b[2])))
        n += 1
    cod = {}

    def baja(x, pre):
        if isinstance(x, tuple):
            baja(x[0], pre + "0")
            baja(x[1], pre + "1")
        else:
            cod[x] = pre
    baja(m[0][2], "")
    return cod


_COD = _arbol()
_DEC = {v: k for k, v in _COD.items()}


def codifica_texto(t):
    """Primer bit: 1 = mayúsculas y minúsculas intercambiadas (sale mejor si TODO VA ASÍ)."""
    normal, cambiado = [0] + _codifica(t), t.swapcase()
    if cambiado.swapcase() == t:
        otro = [1] + _codifica(cambiado)
        if len(otro) < len(normal):
            return otro
    return normal


def _codifica(t):
    s = "".join(_COD[c] if c in _COD and c > "\1" else _COD["\0"] + format(ord(c), "021b") for c in t)
    return [int(b) for b in s + _COD["\1"]]


def descifra_texto(bits):
    s, k, t = "", 1, ""
    while k < len(bits):
        s += str(bits[k])
        k += 1
        c = _DEC.get(s)
        if c is None:
            continue
        s = ""
        if c == "\1":
            return t.swapcase() if bits[0] else t
        if c == "\0":
            if k + 21 > len(bits):
                return None
            v = a_entero(bits[k:k + 21])
            k += 21
            if v > 0x10FFFF or 0xD800 <= v < 0xE000:
                return None
            c = chr(v)
        t += c
    return None


# ------------------------------------------------ montaje y desmontaje
DIRECTO, RUTA, RECIBO, ESTACIONES = range(4)
MAX_SALTOS = 3        # intermediarios como máximo
MAX_LISTA = 7         # estaciones por anuncio


def _tramas(origen, hacia, clase, ident, contenido):
    n = 1 + -(-(26 + len(contenido)) // CARGA)
    if n > 16:
        raise ValueError(_("El mensaje ocupa demasiado; quita emojis o símbolos poco comunes"))
    contenido = contenido + [0] * ((n - 1) * CARGA - 26 - len(contenido))
    src, idb, cl = a_bits(codifica_indicativo(origen), 47), a_bits(ident, 10), a_bits(clase, 2)
    c = a_bits(crc(src + cl + idb + contenido, 16, 0x1021, 0xFFFF), 16)
    cuerpo = idb + c + contenido
    cargas = [src + a_bits(n - 1, 4) + cl + a_bits(resumen(hacia, 12), 12)]
    cargas += [cuerpo[i:i + CARGA] for i in range(0, len(cuerpo), CARGA)]
    return [[0] + a_bits(i, 4) + a_bits(ident & 31, 5) + p for i, p in enumerate(cargas)]


def _ind(c):
    return a_bits(codifica_indicativo(c), 47)


def tramas_directo(origen, destino, ident, texto):
    return _tramas(origen, destino, DIRECTO, ident, _ind(destino) + codifica_texto(_revisa(texto)))


def tramas_ruta(origen, hacia, destino, autor, ident, saltos, texto):
    return _tramas(origen, hacia, RUTA, ident,
                   _ind(destino) + _ind(autor) + a_bits(saltos, 2) + codifica_texto(_revisa(texto)))


def tramas_recibo(origen, hacia, destino, receptor, ident, saltos):
    return _tramas(origen, hacia, RECIBO, ident, _ind(destino) + _ind(receptor) + a_bits(saltos, 2))


def tramas_estaciones(origen, ident, lista, completa=True):
    """lista: hasta MAX_LISTA de (nombre, saltos, zona o None). completa: no hay más estaciones que estas."""
    c = a_bits(len(lista), 3)
    for nombre, saltos, _ in lista:
        c += _ind(nombre) + a_bits(saltos, 2)
    c += [1, int(completa)]
    for _, _, zona in lista:
        c += [1] + a_bits(codifica_localizador(zona), 25) if zona else [0]
    return _tramas(origen, TODOS, ESTACIONES, ident, c)


def _revisa(texto):
    if not texto or len(texto) > MAX_TEXTO:
        raise ValueError(_("El texto debe tener entre 1 y {n} caracteres", n=MAX_TEXTO))
    return texto


def trama_confirmacion(origen, destinatario, etiqueta, faltan):
    """faltan: máscara de tramas pendientes (0 = recibido entero)."""
    return [1] + a_bits(codifica_indicativo(origen), 47) + [0, 0] + a_bits(etiqueta, 5) \
        + a_bits(resumen(destinatario, 4), 4) + a_bits(faltan, 16)


def trama_anuncio(origen, localizador):
    v = codifica_localizador(localizador) if localizador else (1 << 25) - 1
    return [1] + a_bits(codifica_indicativo(origen), 47) + [0, 1] + a_bits(v, 25)


def lee_trama(b):
    """Devuelve un dict o None si el contenido no tiene sentido."""
    assert len(b) == BITS
    if b[0]:
        origen = descifra_indicativo(a_entero(b[1:48]))
        if origen in (None, TODOS):
            return None
        sub = a_entero(b[48:50])
        if sub == 0:
            return dict(tipo="ack", origen=origen, etiqueta=a_entero(b[50:55]),
                        resumen=a_entero(b[55:59]), faltan=a_entero(b[59:75]))
        if sub == 1:
            return dict(tipo="anuncio", origen=origen, localizador=descifra_localizador(a_entero(b[50:75])))
        return None
    d = dict(tipo="datos", indice=a_entero(b[1:5]), etiqueta=a_entero(b[5:10]), carga=b[10:])
    if d["indice"] == 0:
        d["origen"] = descifra_indicativo(a_entero(b[10:57]))
        d["n"] = a_entero(b[57:61]) + 1
        d["destino12"] = a_entero(b[63:75])
        d["clase"] = a_entero(b[61:63])
        if d["origen"] in (None, TODOS) or d["n"] < 2:
            return None
    return d


class Montador:
    """Junta las tramas de un mensaje, aunque lleguen en varias tandas o velocidades."""
    CADUCA = 240      # s

    def __init__(self):
        self.parciales = {}

    def mete(self, d, ahora):
        self.parciales = {k: v for k, v in self.parciales.items() if ahora - v["t"] < self.CADUCA}
        e = d["etiqueta"]
        p = self.parciales.get(e)
        if p and d["indice"] in p["cargas"] and p["cargas"][d["indice"]] != d["carga"]:
            p = None                              # otra estación con la misma etiqueta
        if p is None:
            p = self.parciales[e] = dict(cargas={}, t=ahora, cab=None, etiqueta=e)
        p["cargas"][d["indice"]] = d["carga"]
        p["t"] = ahora
        if d["indice"] == 0:
            p["cab"] = d
        return p

    @staticmethod
    def faltan(p):
        return sum(1 << i for i in range(p["cab"]["n"]) if i not in p["cargas"]) if p["cab"] else None

    def completa(self, p):
        """Mensaje entero con el CRC correcto, como dict, o None."""
        if not p["cab"] or self.faltan(p):
            return None
        self.parciales.pop(p["etiqueta"], None)
        cab = p["cab"]
        cuerpo = [b for i in range(1, cab["n"]) for b in p["cargas"][i]]
        cont = cuerpo[26:]
        if crc(cab["carga"][:47] + a_bits(cab["clase"], 2) + cuerpo[:10] + cont, 16, 0x1021, 0xFFFF) \
                != a_entero(cuerpo[10:26]):
            return None
        m = dict(origen=cab["origen"], clase=cab["clase"], id=a_entero(cuerpo[:10]))
        if m["clase"] == ESTACIONES:
            m["lista"], n = [], a_entero(cont[:3])
            k = 3 + 49 * n
            nueva, m["completa"], zonas = cont[k:k + 1] == [1], cont[k:k + 2] != [1, 0], [None] * n
            k += 2
            for i in range(n if nueva else 0):
                if cont[k:k + 1] == [1] and len(cont) >= k + 26:
                    zonas[i] = descifra_localizador(a_entero(cont[k + 1:k + 26]))
                    k += 25
                k += 1
            for i in range(n):
                k = cont[3 + 49 * i:52 + 49 * i]
                ind = descifra_indicativo(a_entero(k[:47])) if len(k) == 49 else None
                if ind and ind != TODOS:
                    m["lista"].append((ind, a_entero(k[47:]), zonas[i]))
            return m
        m["destino"], m["autor"], m["saltos"], k = descifra_indicativo(a_entero(cont[:47])), cab["origen"], 0, 47
        if m["clase"] != DIRECTO:
            if len(cont) < 96:
                return None
            m["autor"], m["saltos"], k = descifra_indicativo(a_entero(cont[47:94])), a_entero(cont[94:96]), 96
        if m["clase"] != RECIBO:
            m["texto"] = descifra_texto(cont[k:])
            if not m["texto"] or len(m["texto"]) > MAX_TEXTO:
                return None
        return m if m["destino"] and m["autor"] not in (None, TODOS) else None
