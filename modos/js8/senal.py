"""Señal de JS8Call: cuatro velocidades, turnos fijos y varias estaciones a la vez en la banda de audio."""
from dataclasses import dataclass
import numpy as np
from nucleo.modem import CENTRO, FS, POS_SYNC, Capa, Receptor, Velocidad, crc


def _crc12(bits):
    return crc(list(bits) + [0], 12, 0xC06, 0) ^ 42


NORMAL = Capa(np.array([4, 2, 5, 6, 1, 3, 0] * 3), _crc12)
OTRAS = Capa(np.array([0, 6, 2, 3, 5, 4, 1, 1, 5, 0, 2, 3, 6, 4, 2, 5, 0, 6, 4, 1, 3]), _crc12)


@dataclass(frozen=True)
class VelocidadJS8(Velocidad):
    periodo: int = 15                             # s de cada turno
    retardo: float = 0.5                          # s desde el inicio del turno


# De más rápida a más lenta; todos los programas JS8Call usan estas cuatro
VELOCIDADES = [VelocidadJS8("js8turbo", "Turbo", 600, OTRAS, 6, 0.1), VelocidadJS8("js8rapido", "Fast", 1200, OTRAS, 10, 0.2),
               VelocidadJS8("js8normal", "Normal", 1920, NORMAL, 15, 0.5), VelocidadJS8("js8lento", "Slow", 3840, OTRAS, 30, 0.5)]
VELOCIDAD = {m.clave: m for m in VELOCIDADES}


class ReceptorJS8(Receptor):
    """Recibe JS8Call en toda la banda de audio: varias estaciones y velocidades a la vez."""
    BANDA = (200, 2900)                           # Hz del tono más bajo y del más alto
    COLUMNAS = 24                                 # inicios que se analizan de cada vez

    def __init__(self):
        super().__init__(VELOCIDADES)

    def reinicia(self, pos=0):
        self.buf, self.base = np.zeros(0, np.float32), pos
        self.vistas = []
        self.esp = {}
        for m in VELOCIDADES:
            paso = m.baudios / 2
            k0, k1 = int(np.ceil(self.BANDA[0] / paso)), int(self.BANDA[1] / paso)
            self.esp[m.clave] = dict(k0=k0, n=k1 - k0 + 1, t0=pos, hecho=0, filas=np.zeros((0, k1 - k0 + 1), np.float32))

    def alimenta(self, x):
        self.buf = np.concatenate([self.buf, np.asarray(x, np.float32)])
        salida = []
        for m in VELOCIDADES:
            e, q = self.esp[m.clave], m.nsps // 4
            t = e["t0"] + len(e["filas"]) * q     # primera ventana aún sin calcular
            n = (self.total - t - m.nsps) // q + 1
            if n < 8:
                continue
            v = np.lib.stride_tricks.sliding_window_view(self.buf[t - self.base:], m.nsps)[::q][:n]
            f = np.fft.rfft(v, 2 * m.nsps, axis=1)[:, e["k0"]:e["k0"] + e["n"]]
            e["filas"] = np.concatenate([e["filas"], (f.real ** 2 + f.imag ** 2).astype(np.float32)])
            # deja 4 columnas de margen a cada lado para quedarse con el mejor instante
            while len(e["filas"]) - 78 * 4 - 8 - e["hecho"] >= self.COLUMNAS:
                salida += self._rastrea(m, e, e["hecho"], self.COLUMNAS + 8)
                e["hecho"] += self.COLUMNAS
            if e["hecho"] > 80:
                e["filas"], e["t0"], e["hecho"] = e["filas"][e["hecho"]:], e["t0"] + e["hecho"] * q, 0
        guarda = min(self.esp[m.clave]["t0"] + (self.esp[m.clave]["hecho"] - 4) * m.nsps // 4 for m in VELOCIDADES)
        if guarda > self.base + FS:
            self.buf, self.base = self.buf[guarda - self.base:], guarda
        self.vistas = [v for v in self.vistas if v[1] > self.total - 60 * FS]
        return sorted(salida, key=lambda t: t.inicio)

    def _rastrea(self, m, e, a, n):
        p = e["filas"][a:a + n + 78 * 4]
        nf = e["n"] - 14
        s = sum(p[:, 2 * i:2 * i + nf] for i in range(8)) + 1e-12
        pun = np.zeros((n, nf), np.float32)
        for k, t in zip(POS_SYNC, m.capa.sincro):
            pun += p[4 * k:4 * k + n, 2 * t:2 * t + nf] / s[4 * k:4 * k + n]
        pun /= len(POS_SYNC)
        salida, q = [], m.nsps // 4
        for _ in range(40):
            j, i = np.unravel_index(int(np.argmax(pun)), pun.shape)
            if pun[j, i] < self.UMBRAL:
                break
            pun[max(0, j - 4):j + 5, max(0, i - 2):i + 3] = 0
            hz = (e["k0"] + i + 7) * m.baudios / 2
            t = self._demodula(m, e["t0"] + (a + j) * q, hz - CENTRO)
            if t and not self._repetida(t):
                self.vistas.append((m.clave, t.inicio, tuple(t.bits)))
                salida.append(t)
        return salida

    def hueco(self, ancho, actual, desde=700, hasta=2300):
        """Frecuencia central libre para transmitir; conserva la actual si nadie la ocupa."""
        actual = min(max(actual, desde), hasta)
        e, paso = self.esp["js8normal"], 12000 / 3840
        filas = e["filas"][-150:]                 # unos 6 s
        if len(filas) < 20:
            return actual
        p = np.convolve(filas.mean(0), np.ones(8) / 8, "same")
        a = int(ancho / paso) + 8
        centros = np.arange(desde, hasta + 1, 10)
        k = ((centros / paso) - e["k0"]).astype(int)
        peor = np.array([p[x - a // 2:x + a // 2].max() for x in k])
        libre = peor.min()
        if peor[np.argmin(np.abs(centros - actual))] < 2.5 * np.median(peor) + 1e-9:
            return actual
        buenas = centros[peor < 1.5 * libre + 1e-12]
        return int(buenas[np.argmin(np.abs(buenas - actual))])
