"""Cadena de 48 kHz y PTT por rigctld, con una tarjeta y un rigctld de mentira."""
import sys, pathlib, asyncio, tempfile, types, threading, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import numpy as np
sonado = []
class Entrada:
    def __init__(s, **k): s.k, s.v = k, True
    def start(s): threading.Thread(target=s.corre, daemon=True).start()
    def corre(s):
        r = np.random.default_rng(1)
        while s.v:
            try: s.k["callback"](r.normal(0, .01, (1920, 1)).astype("float32"), 1920, None, None)
            except RuntimeError: return
            time.sleep(.04)
    def close(s): s.v = False
class Salida:
    def __init__(s, **k): s.k = k
    def start(s): threading.Thread(target=s.corre, daemon=True).start()
    def corre(s):
        try:
            while True:
                b = np.zeros((1024, 1), "float32"); s.k["callback"](b, 1024, None, None); sonado.append(b[:, 0].copy())
        except sd.CallbackStop: sonado.append(b[:, 0].copy()); s.k["finished_callback"]()
    def close(s): pass
sd = types.ModuleType("sounddevice"); sd.InputStream, sd.OutputStream, sd.CallbackStop = Entrada, Salida, type("P", (Exception,), {}); sd.PortAudioError = OSError
sys.modules["sounddevice"] = sd
from nucleo.audio import Diezmador
from nucleo.estacion import Estacion, valida_config
from nucleo.modem import Receptor
from modos.chat.senal import VELOCIDADES
from modos.chat.protocolo import lee_trama
async def main():
    ordenes = []
    async def rig(r, w):
        ordenes.append((await r.readline()).decode().strip()); w.write(b"RPRT 0\n"); await w.drain(); w.close()
    srv = await asyncio.start_server(rig, "127.0.0.1", 0); pto = srv.sockets[0].getsockname()[1]
    e = Estacion(tempfile.mkdtemp(), lambda d: None)
    e.cfg = valida_config(dict(indicativo="30XYZ101", anuncio_min=0, localizador="IN80DK", modo="rapido", ptt="rigctld", rigctld=f"127.0.0.1:{pto}"))
    from nucleo.ptt import PTT; e.radios[0].ptt = PTT(e.cfg)
    await e.arranca(); await asyncio.sleep(.5); e.anunciate(); await asyncio.sleep(5)
    x = np.concatenate([np.zeros(4800, "f4"), *sonado, np.zeros(9600, "f4")]); d, r, t = Diezmador(), Receptor(VELOCIDADES), []
    for i in range(0, len(x), 1920): t += r.alimenta(d(x[i:i + 1920]))
    assert [lee_trama(k.bits)["origen"] for k in t] == ["30XYZ101"], t
    assert ordenes == ["T 1", "T 0"], ordenes; print("48 kHz y PTT correctos:", ordenes)
    async def roto(x): raise OSError("tarjeta desconectada")
    ordenes.clear(); e.audio.emite = roto; e.anunciate(); await asyncio.sleep(4)
    assert ordenes == ["T 1", "T 0"] and "tarjeta" in e.error; print("si falla el audio, suelta el PTT:", ordenes); await e.para()
asyncio.run(main())
