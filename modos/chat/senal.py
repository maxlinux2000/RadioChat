"""Señal del modo RadioChat: símbolos cortos, en cualquier instante. No es compatible con JS8Call."""
import numpy as np
from nucleo.idioma import _
from nucleo.modem import Capa, Velocidad, crc

COSTAS = np.array([[5, 3, 2, 6, 0, 1, 4], [6, 4, 1, 5, 0, 3, 2], [0, 3, 1, 5, 6, 2, 4]])


def _crc12(bits):
    return crc(bits, 12, 0xC06, 0xA5A)


CAPA = Capa(COSTAS.reshape(-1), _crc12, np.random.RandomState(1973).randint(0, 2, 87).astype(np.uint8))
# De más rápido a más resistente
VELOCIDADES = [Velocidad("rapido", _("Rápido"), 48, CAPA), Velocidad("normal", _("Normal"), 96, CAPA),
         Velocidad("robusto", _("Robusto"), 192, CAPA), Velocidad("lejano", _("Lejano"), 384, CAPA)]
VELOCIDAD = {m.clave: m for m in VELOCIDADES}
