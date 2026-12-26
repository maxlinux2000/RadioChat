"""Módem común: 8-FSK de 79 símbolos (21 de sincronismo y 58 de datos), LDPC(174,87) y CRC de 12 bits.

Es la capa física de JS8Call (GPLv3). Cada modo pone sus velocidades, su
sincronismo y su CRC; si un modo futuro usa otra modulación, trae su propio módem.
"""
from dataclasses import dataclass
import numpy as np
from .ldpc_tabla import FILAS

FS = 12000            # frecuencia de muestreo de recepción
SIMBOLOS = 79
CENTRO = 1500.0       # Hz de audio, centro de la señal
DESAJUSTE = 300       # Hz que puede haber entre las dos emisoras
BITS = 75             # bits útiles por trama


@dataclass(frozen=True, eq=False)
class Capa:
    """Lo que distingue la señal de un modo de la de otro."""
    sincro: np.ndarray                            # 21 tonos de sincronismo
    crc12: object                                 # función(75 bits) -> 12 bits
    blanco: np.ndarray = None                     # máscara de 87 bits, o None

    def __post_init__(self):
        if self.blanco is None:
            object.__setattr__(self, "blanco", np.zeros(87, np.uint8))


@dataclass(frozen=True)
class Velocidad:
    clave: str
    nombre: str
    nsps: int                                     # muestras por símbolo a 12 kHz
    capa: Capa

    @property
    def baudios(self): return FS / self.nsps
    @property
    def ancho(self): return 8 * self.baudios
    @property
    def largo(self): return SIMBOLOS * self.nsps
    @property
    def segundos(self): return self.largo / FS


POS_SYNC = np.r_[0:7, 36:43, 72:79]
POS_DATOS = np.r_[7:36, 43:72]

# ---------------------------------------------------------------- LDPC y CRC
N, K = 174, 87
_H = np.zeros((K, N), np.uint8)
for _i, _f in enumerate(FILAS):
    _H[_i, list(_f)] = 1


def _generador():
    """Paridad = G·mensaje, resolviendo H·[paridad, mensaje] = 0 en GF(2)."""
    m = np.concatenate([_H[:, :K], _H[:, K:]], axis=1).copy()
    for c in range(K):
        p = c + int(np.argmax(m[c:, c]))
        if not m[p, c]:
            raise ValueError("matriz de paridad no invertible")
        m[[c, p]] = m[[p, c]]
        otras = np.nonzero(m[:, c])[0]
        otras = otras[otras != c]
        m[otras] ^= m[c]
    return m[:, K:]


_G = _generador()
_FILA, _COL = np.nonzero(_H)                      # aristas del grafo
_IDX = np.full((K, 7), len(_FILA))                # aristas de cada ecuación
for _i in range(K):
    _e = np.nonzero(_FILA == _i)[0]
    _IDX[_i, :len(_e)] = _e
_ARISTA_BIT = np.stack([np.nonzero(_COL == b)[0] for b in range(N)])


def crc(bits, ancho, poli, inicial):
    r = inicial
    tope = 1 << (ancho - 1)
    mascara = (1 << ancho) - 1
    for b in bits:
        alto = bool(r & tope) ^ bool(b)
        r = (r << 1) & mascara
        if alto:
            r ^= poli
    return r


def a_bits(valor, n):
    return [(valor >> i) & 1 for i in range(n - 1, -1, -1)]


def a_entero(bits):
    v = 0
    for b in bits:
        v = v << 1 | int(b)
    return v


def tonos(bits, capa):
    """75 bits -> 79 tonos (0..7)."""
    assert len(bits) == BITS
    info = np.array(list(bits) + a_bits(capa.crc12(bits), 12), np.uint8) ^ capa.blanco
    pal = np.concatenate([(_G @ info) & 1, info]).reshape(58, 3)
    t = np.zeros(SIMBOLOS, int)
    t[POS_SYNC] = capa.sincro
    t[POS_DATOS] = pal @ [4, 2, 1]
    return t


def _descifra_ldpc(llr, vueltas=40):
    """Propagación de creencias. llr>0 significa bit 1. Devuelve la palabra o None."""
    llr = np.clip(llr, -25, 25)
    v = -llr[_COL]                                # mensaje bit->ecuación (llr>0 = bit 0)
    ext = np.ones(len(_FILA) + 1)
    for _ in range(vueltas):
        ext[:-1] = np.tanh(np.clip(v, -30, 30) / 2)
        t = ext[_IDX]                             # K x 7
        ceros = np.abs(t) < 1e-9
        t = np.where(ceros, 1e-9, t)
        otros = np.clip(t.prod(1, keepdims=True) / t, -0.9999999, 0.9999999)
        c = np.zeros(len(_FILA) + 1)
        c[_IDX] = 2 * np.arctanh(otros)
        c = c[:-1]
        total = -llr + c[_ARISTA_BIT].sum(1)
        pal = (total < 0).astype(np.uint8)
        if not ((_H @ pal) & 1).any():
            return pal
        v = total[_COL] - c
    return None


# ---------------------------------------------------------------- transmisión
def modula(tramas, modo, fs=48000, amplitud=0.5, previo=0.0, centro=CENTRO):
    """Lista de tramas de 75 bits -> audio float32. `previo` = s de tono inicial (VOX)."""
    sps = modo.nsps * fs // FS
    t = np.concatenate([tonos(b, modo.capa) for b in tramas])
    f = np.repeat(t, sps).astype(float)
    n0 = int(previo * fs)
    f = np.concatenate([np.full(n0, f[0]), f])
    lado = max(3, sps // 10)                      # suaviza los saltos: menos salpicado
    nucleo = np.hanning(lado + 2)[1:-1]
    f = np.convolve(np.pad(f, lado, mode="edge"), nucleo / nucleo.sum(), "same")[lado:-lado]
    hz = centro + (f - 3.5) * modo.baudios
    x = np.sin(2 * np.pi * np.cumsum(hz) / fs)
    r = min(int(0.004 * fs), sps // 2)
    rampa = 0.5 - 0.5 * np.cos(np.pi * np.arange(r) / r)
    x[:r] *= rampa
    x[-r:] *= rampa[::-1]
    return (amplitud * x).astype(np.float32)


# ---------------------------------------------------------------- recepción
@dataclass
class Trama:
    modo: Velocidad
    inicio: int       # muestra absoluta (12 kHz)
    snr: float        # dB en 2500 Hz
    desvio: float     # Hz respecto al centro
    bits: list

    @property
    def fin(self): return self.inicio + self.modo.largo


class Receptor:
    """Recibe audio a 12 kHz en trozos de cualquier tamaño y devuelve tramas."""
    UMBRAL = 0.25
    PASO = 1200       # analiza cada 0,1 s


    def __init__(self, velocidades):
        self.velocidades = velocidades
        self.reinicia()

    def reinicia(self, pos=0):
        self.buf = np.zeros(0, np.float32)
        self.base = pos                           # muestra absoluta de buf[0]
        self.hecho = {m.clave: pos for m in self.velocidades}
        self.vistas = []

    @property
    def total(self): return self.base + len(self.buf)

    def alimenta(self, x):
        self.buf = np.concatenate([self.buf, np.asarray(x, np.float32)])
        salida = []
        for m in self.velocidades:
            # último inicio cuya trama (más margen) ya está completa
            tope = self.total - m.largo - m.nsps // 2
            if tope - self.hecho[m.clave] >= self.PASO:
                salida += self._busca(m, self.hecho[m.clave], tope)
                self.hecho[m.clave] = tope
        guarda = min(self.hecho.values()) - 2 * self.velocidades[-1].nsps
        if guarda > self.base:
            self.buf = self.buf[guarda - self.base:]
            self.base = guarda
        self.vistas = [v for v in self.vistas if v[1] > self.total - 20 * FS]
        return sorted(salida, key=lambda t: t.inicio)

    def _busca(self, m, desde, hasta):
        q = m.nsps // 4
        a = max(self.base, desde - m.nsps)
        ventanas = (hasta - a) // q + SIMBOLOS * 4
        x = self.buf[a - self.base:]
        ventanas = min(ventanas, (len(x) - m.nsps) // q + 1)
        inicios = ventanas - 78 * 4
        if inicios < 1:
            return []
        tr = np.lib.stride_tricks.sliding_window_view(x, m.nsps)[::q][:ventanas]
        # medio tono de resolución; admite DESAJUSTE Hz entre emisoras (habitual en CB)
        alcance = max(1, int(DESAJUSTE / (m.baudios / 2)))
        f0 = CENTRO - 3.5 * m.baudios
        nf = 2 * alcance + 1
        base = f0 - alcance * m.baudios / 2
        n = np.arange(m.nsps)
        fr = base + np.arange(nf + 14) * m.baudios / 2
        M = np.exp(-2j * np.pi * np.outer(n, fr) / FS).astype(np.complex64)
        p = np.abs(tr @ M) ** 2                   # ventanas x medias-frecuencias
        p = np.stack([p[:, i:i + 15:2] for i in range(nf)])      # nf x vent x 8
        frac = p / (p.sum(2, keepdims=True) + 1e-12)
        pun = np.zeros((nf, inicios))
        for s, t in zip(POS_SYNC, m.capa.sincro):
            pun += frac[:, 4 * s:4 * s + inicios, t]
        pun /= len(POS_SYNC)
        salida = []
        for _ in range(6):
            i, j = np.unravel_index(int(np.argmax(pun)), pun.shape)
            if pun[i, j] < self.UMBRAL:
                break
            pun[:, max(0, j - 4):j + 5] = 0
            ini = a + j * q
            tr_ = self._demodula(m, ini, (i - alcance) * m.baudios / 2)
            if tr_ and not self._repetida(tr_):
                self.vistas.append((m.clave, tr_.inicio, tuple(tr_.bits)))
                salida.append(tr_)
        return salida

    def _repetida(self, t):
        return any(c == t.modo.clave and abs(i - t.inicio) < t.modo.largo // 2 and b == tuple(t.bits)
                   for c, i, b in self.vistas)

    def _potencias(self, m, ini, desvio, sel):
        k = ini - self.base + sel * m.nsps
        if k[0] < 0 or k[-1] + m.nsps > len(self.buf):
            return None
        x = self.buf[k[:, None] + np.arange(m.nsps)]
        fr = CENTRO + desvio + (np.arange(8) - 3.5) * m.baudios
        return np.abs(x @ np.exp(-2j * np.pi * np.outer(np.arange(m.nsps), fr) / FS)) ** 2

    def _demodula(self, m, ini, desvio):
        capa = m.capa

        def nota(i, d):
            p = self._potencias(m, i, d, POS_SYNC)
            if p is None:
                return -1
            return float((p[np.arange(21), capa.sincro] / (p.sum(1) + 1e-12)).mean())
        for dt, df in ((m.nsps // 8, m.baudios / 4), (m.nsps // 16, m.baudios / 8)):
            _, ini, desvio = max((nota(ini + a * dt, desvio + b * df), ini + a * dt, desvio + b * df)
                                 for a in (-1, 0, 1) for b in (-1, 0, 1))
        todo = self._potencias(m, ini, desvio, np.arange(SIMBOLOS))
        if todo is None:
            return None
        ps = todo[POS_SYNC]
        senal = ps[np.arange(21), capa.sincro]
        ruido = max((ps.sum() - senal.sum()) / 147, 1e-9 * ps.sum(), 1e-20)
        a2 = max(senal.mean() - ruido, 0.3 * ruido)
        # verosimilitud no coherente: ln I0(2·A·|y|/N0)
        z = 2 * np.sqrt(a2 * todo[POS_DATOS]) / ruido
        lg = z + np.log(np.i0(np.minimum(z, 50)) * np.exp(-np.minimum(z, 50))) - 0
        lg -= lg.max(1, keepdims=True)
        e = np.exp(np.maximum(lg, -60))
        t = np.arange(8)
        llr = np.stack([np.log(e[:, (t >> b) & 1 == 1].sum(1) / e[:, (t >> b) & 1 == 0].sum(1))
                        for b in (2, 1, 0)], 1).reshape(-1)
        pal = _descifra_ldpc(llr)
        if pal is None or ((llr > 0) != pal).sum() > 45:
            return None
        info = pal[K:] ^ capa.blanco
        bits = [int(b) for b in info[:BITS]]
        if a_entero(info[BITS:]) != capa.crc12(bits):
            return None
        snr = 10 * np.log10(max(a2 / ruido, 1e-3) * m.baudios / 2500)
        return Trama(m, int(ini), float(snr), float(desvio), bits)

