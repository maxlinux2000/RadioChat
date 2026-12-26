"""Mide el módem con ruido, desajuste de frecuencia y eco. Uso: python pruebas/prueba_modem.py [tramas]"""
import sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import numpy as np
from nucleo.modem import *
from modos.chat.senal import *
rng = np.random.default_rng(5)
T = int(sys.argv[1]) if len(sys.argv) > 1 else 60

def costas_ok(c): return all(len({c[i+d]-c[i] for i in range(7-d)}) == 7-d for d in range(1, 7))
assert all(costas_ok(list(map(int, c))) and sorted(c) == list(range(7)) for c in COSTAS), "Costas"

def prueba(m, snr, desv=None, eco=None):
    ok = falsas = 0
    for _ in range(T):
        b = [int(v) for v in rng.integers(0, 2, 75)]
        d = rng.uniform(-280, 280) if desv is None else desv
        x = modula([b], m, fs=FS, amplitud=1.0, centro=CENTRO + d).astype(float)
        if eco:
            n = int(eco * FS); y = np.zeros(len(x) + n)
            # dos caminos de igual potencia, con fase relativa al azar
            esp = np.fft.fft(x, 2 * len(x)); esp[len(x):] = 0
            q = (np.fft.ifft(esp * 2)[:len(x)] * np.exp(2j * np.pi * rng.random())).real
            y[:len(x)] += x; y[n:] += q; x = y / 2 ** .5
        s = np.sqrt(0.5 / 10 ** (snr / 10) * (FS / 2) / 2500)
        pre = int(rng.integers(500, 4000)); y = rng.normal(0, s, len(x) + pre + 5000); y[pre:pre + len(x)] += x
        r = Receptor(VELOCIDADES); res = []
        for i in range(0, len(y), 480): res += r.alimenta(y[i:i + 480])
        h = [t for t in res if t.bits == b]; ok += bool(h); falsas += len(res) - len(h)
    return 100 * ok / T, falsas

for m in VELOCIDADES:
    base = {"rapido": -1, "normal": -4, "robusto": -7, "lejano": -10}[m.clave]
    print(f"{m.nombre:8s} {m.segundos:.2f} s/trama", " ".join(f"{s:+d}dB:{prueba(m, s)[0]:.0f}%" for s in range(base - 2, base + 3)), flush=True)
print("eco (2 caminos iguales) a +10 dB:")
for m in VELOCIDADES[:3]:
    print(f"  {m.nombre:8s}", " ".join(f"{e} ms:{prueba(m, 10, None, e/1000)[0]:.0f}%" for e in (1, 2, 4)), flush=True)
r = Receptor(VELOCIDADES); n = 0; t = time.time(); S = 600
for _ in range(S * 25): n += len(r.alimenta(rng.normal(0, .1, 480)))
t = time.time() - t
print(f"solo ruido, {S} s: {n} tramas falsas; CPU {100*t/S:.0f} % de un núcleo")
