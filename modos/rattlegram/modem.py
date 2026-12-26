"""El módem de Rattlegram (C++) visto desde Python. Ráfagas OFDM de 1,1 s con hasta 170 bytes y el nombre de quien emite."""
import ctypes
import math
import platform
import sys
from dataclasses import dataclass
from statistics import NormalDist
import numpy as np
from nucleo.modem import CENTRO
from nucleo.sistema import RECURSOS

BYTES = 170
SEGUNDOS = 1.26                                   # con el silencio que lleva al final
_lib = None


class _Oido(ctypes.Structure):
    _fields_ = [("estado", ctypes.c_int32), ("modo", ctypes.c_int32), ("errores", ctypes.c_int32), ("hz", ctypes.c_float),
                ("nombre", ctypes.c_char * 12), ("mensaje", ctypes.c_uint8 * 172)]


def biblioteca():
    """Carga la que corresponde a este equipo. Están ya compiladas en bin/ (ver compila.sh)."""
    global _lib
    if _lib is None:
        maquina = platform.machine().lower()
        archivo = f"windows-{maquina}.dll" if sys.platform == "win32" else f"macos-{maquina}.dylib" if sys.platform == "darwin" \
            else f"linux-{maquina}.so"
        b = ctypes.CDLL(str(RECURSOS / "modos" / "rattlegram" / "bin" / f"rattlegram-{archivo}"))
        b.rat_nuevo.restype = ctypes.c_void_p
        b.rat_borra.argtypes = [ctypes.c_void_p]
        b.rat_oye.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(_Oido)]
        b.rat_emite.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p,
                                ctypes.c_int]
        _lib = b
    return _lib


def modula(mensaje, nombre, fs=48000, amplitud=0.5, previo=0.0):
    """Bytes y nombre -> audio float32. `previo` = s de tono antes de la ráfaga, para que abra el VOX."""
    assert 0 < len(mensaje) <= BYTES and 0 not in mensaje
    x = np.zeros(fs * 3, np.int16)
    # el módem solo tiene letras, cifras y espacio: EA4ABC/P viaja como «EA4ABC P»
    n = biblioteca().rat_emite(fs, mensaje, len(mensaje), nombre.replace("/", " ").encode(), int(CENTRO), x.ctypes.data, len(x))
    y = x[:n].astype(np.float32)
    y *= amplitud / max(1.0, float(np.abs(y).max()))
    if previo:
        t = np.arange(int(previo * fs))
        tono = np.sin(2 * np.pi * CENTRO * t / fs) * np.minimum(1, np.minimum(t, t[::-1]) / (0.01 * fs)) * amplitud
        y = np.concatenate([tono.astype(np.float32), y])
    return y


@dataclass
class Rafaga:
    """Lo oído. Con texto=None solo se sabe que ha empezado una ráfaga; con "" es un saludo sin mensaje."""
    nombre: str
    texto: str = None
    snr: float = 0.0
    desvio: float = 0.0


def _snr(errores):
    """Señal en 2500 Hz deducida de los bits corregidos (de 2048). Sin ninguno, la señal es esa o mejor."""
    q = min(0.45, max(errores, 0.3) / 2048)
    return 20 * math.log10(-NormalDist().inv_cdf(q)) + 10 * math.log10(1600 / 2500)


class Receptor:
    """Audio a 12 kHz en trozos de cualquier tamaño -> ráfagas."""
    def __init__(self):
        self.b, self.o, self.resto = biblioteca(), _Oido(), np.zeros(0, np.int16)
        self.trozo, self.d = self.b.rat_trozo(), self.b.rat_nuevo()

    def __del__(self):
        if getattr(self, "d", None):
            self.b.rat_borra(self.d)

    def reinicia(self):
        self.b.rat_borra(self.d)
        self.d, self.resto = self.b.rat_nuevo(), np.zeros(0, np.int16)

    def alimenta(self, x):
        x = np.concatenate([self.resto, (np.clip(x, -1, 1) * 32767).astype(np.int16)])
        salida, n, o = [], len(x) // self.trozo * self.trozo, self.o
        for i in range(0, n, self.trozo):
            r = self.b.rat_oye(self.d, x[i:].ctypes.data, self.trozo, ctypes.byref(o))
            if r in (1, 2):
                nombre = o.nombre.decode("ascii", "replace").strip().replace(" ", "/")
                # el «ping» de la app es una ráfaga sin mensaje (modo 0)
                texto = bytes(o.mensaje).split(b"\0")[0].decode("utf8", "replace") if r == 2 else "" if o.modo == 0 else None
                salida.append(Rafaga(nombre, texto, _snr(o.errores if r == 2 else 0), o.hz - CENTRO))
        self.resto = x[n:].copy()
        return salida
