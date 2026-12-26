"""Las tarjetas de audio se recuerdan por su nombre y su conector, aunque el sistema les cambie el número."""
import sys, pathlib, tempfile, asyncio, types, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo import audio
from nucleo.estacion import Estacion, valida_config
D, USB = [], {}
class Flujo:
    vivos = []
    def __init__(s, device=None, **k): s.d = device; Flujo.vivos.append(device)
    def start(s): pass
    def close(s): Flujo.vivos.remove(s.d)
sd = types.ModuleType("sounddevice"); sd.PortAudioError = OSError; sd.InputStream = sd.OutputStream = Flujo
sd.query_hostapis = lambda i=None: [dict(name="ALSA")] if i is None else dict(name="ALSA")
sd.query_devices = lambda *a: [dict(name=n, hostapi=0, max_input_channels=2, max_output_channels=2) for n in D]
sd._terminate = sd._initialize = lambda: None
sys.modules["sounddevice"] = sd; audio._usb = lambda n: USB.get(n, "")
def pon(*t):
    D[:] = [f"{n}: USB Audio (hw:{c},0)" if u else f"{n} (hw:{c},0)" for c, n, u in t] + ["default"]; USB.clear(); USB.update({str(c): u for c, n, u in t if u})
A, B = "USB Audio Device: USB Audio [USB 1-2], ALSA", "USB Audio Device: USB Audio [USB 1-3], ALSA"
pon((0, "HDA Intel", ""), (1, "USB Audio Device", "1-2"), (2, "USB Audio Device", "1-3"))
print([t["clave"] for t in audio.tarjetas()]); L = audio.localiza
assert L(A, "entrada") == (1, A) and L(B, "entrada") == (2, B)
pon((0, "USB Audio Device", "1-3"), (1, "HDA Intel", ""), (2, "USB Audio Device", "1-2"))
assert L(A, "entrada") == (2, A) and L(B, "entrada") == (0, B); print("dos iguales con los números cambiados: cada una en su sitio")
def falla(*a):
    try: L(*a)
    except RuntimeError as e: return str(e)
pon((0, "HDA Intel", ""), (1, "USB Audio Device", "1-3"))
assert "no está conectada" in falla(A, "entrada", {B}); print("si falta la suya, no coge la de la otra radio:", falla(A, "entrada", {B}))
C = A.replace("1-2", "1-4"); pon((0, "HDA Intel", ""), (1, "USB Audio Device", "1-3"), (3, "USB Audio Device", "1-4"))
assert L(A, "entrada", {B}) == (2, C); print("cambiada de conector: la encuentra")
assert falla(A, "entrada"), "con dos candidatas no se adivina"
pon((0, "HDA Intel", ""), (3, "USB Audio Device", "1-2"))
assert L("USB Audio Device: USB Audio (hw:1,0), ALSA", "entrada") == (1, A); print("nombre guardado por la versión anterior: se actualiza")
async def main():
    pon((0, "USB Audio Device", "1-3"), (1, "HDA Intel", ""), (2, "USB Audio Device", "1-2")); T = pathlib.Path(tempfile.mkdtemp())
    d = valida_config(dict(indicativo="30A1", audio_e="USB Audio Device: USB Audio (hw:2,0), ALSA", audio_s=A, radio2=dict(activa=1, audio_e=B, audio_s=B))); (T / "config.json").write_text(json.dumps(d))
    e = Estacion(T, lambda d: None); await e.arranca(); assert Flujo.vivos == [2, 0], Flujo.vivos
    g = json.loads((T / "config.json").read_text()); assert g["audio_e"] == A and g["radio2"]["audio_e"] == B; print("dos tarjetas abiertas a la vez y nombre nuevo guardado")
    huella = ["a"]; import nucleo.estacion as m; m.huella_tarjetas = lambda: huella[0]; await asyncio.sleep(3.5)
    pon((0, "HDA Intel", ""), (1, "USB Audio Device", "1-2"), (4, "USB Audio Device", "1-3")); huella[0] = "b"      # se desenchufan y vuelven en otro orden
    await asyncio.sleep(10); assert Flujo.vivos == [1, 2], Flujo.vivos; print("reconectadas en otro orden: se reabren solas")
    try: await e.cambia_config({"radio2.audio_e": A}); assert 0
    except ValueError as x: print(x)
    try: valida_config({**e.cfg, "ptt": "serie", "ptt_puerto": "/dev/x", "radio2": {**e.cfg["radio2"], "ptt": "serie", "ptt_puerto": "/dev/x"}}); assert 0
    except ValueError as x: print(x)
    await e.para(); assert not Flujo.vivos
asyncio.run(main()); print("TODO BIEN")
