"""Lo propio de Windows y macOS, imitado: carpetas de datos, WASAPI y el Dock. Los paquetes de verdad se prueban en GitHub."""
import importlib, os, pathlib, sys, tempfile, threading, types
RAIZ = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(RAIZ))
real = sys.platform; T = pathlib.Path(tempfile.mkdtemp())
def sistema(plataforma, que="datos", **e):
    sys.platform = plataforma; os.environ.update(e)
    try:
        import nucleo.sistema as s, nucleo.carpetas as c; importlib.reload(s); importlib.reload(c); return getattr(c.del_sistema(), que)
    finally: sys.platform = real
f = (RAIZ / "radiochat.py").read_text("utf8"); assert f.index("\nimport nucleo ") < f.index("\nimport numpy"), "numpy antes de limitar sus hilos: un núcleo entero por hilo"
import subprocess
if real.startswith("linux"):
    e = {k: v for k, v in os.environ.items() if not k.endswith("_NUM_THREADS")}
    n = int(subprocess.run([sys.executable, "-c", "import radiochat, os; print(len(os.listdir('/proc/self/task')))"], cwd=RAIZ, env=e, capture_output=True, text=True, check=True).stdout); assert n == 1, f"{n} hilos al empezar"
assert sistema("linux", XDG_DATA_HOME=str(T / "x")) == T / "x/radiochat"
assert sistema("darwin").parts[-3:] == ("Library", "Application Support", "RadioChat")
assert sistema("linux", "ajustes", XDG_CONFIG_HOME=str(T / "y")) == T / "y/radiochat" and sistema("linux", "registro", XDG_STATE_HOME=str(T / "z")) == T / "z/radiochat"
assert sistema("darwin", "registro").parts[-3:] == ("Library", "Logs", "RadioChat")
assert sistema("win32", APPDATA=str(T / "app"), LOCALAPPDATA=str(T / "loc")) == T / "loc/RadioChat" and sistema("win32", "ajustes") == T / "app/RadioChat"
sys.frozen, sys._MEIPASS, exe = True, str(RAIZ), sys.executable; (T / "usb").mkdir(); sys.executable = str(T / "usb/RadioChat.exe")
assert sistema("win32") == T / "loc/RadioChat", "sin portable.txt, en la carpeta del usuario"
(T / "usb/portable.txt").write_text(""); assert sistema("win32") == sistema("win32", "ajustes") == (T / "usb").resolve() / "datos", "con portable.txt, junto al programa"
del sys.frozen, sys._MEIPASS; sys.executable = exe; sistema(real); print("carpetas correctas")
# AppImage: entrada del menú con una ruta complicada, y el navegador
if real.startswith("linux"):
    import nucleo.escritorio as es
    casa = T / "casa"; os.environ["XDG_DATA_HOME"] = str(casa); imagen = T / 'Mis $cosas 100% "x".AppImage'; imagen.write_text(""); os.environ["APPIMAGE"] = str(imagen)
    (T / "app").mkdir(exist_ok=True); (T / "radiochat.png").write_bytes((RAIZ / "empaqueta/icono.png").read_bytes()); es.RECURSOS = T / "app"; es.registra()
    e = (casa / "applications/radiochat.desktop").read_text(); import re
    orden = next(l for l in e.splitlines() if l.startswith("Exec="))[5:].removeprefix("env ").replace("\\\\", "\\").replace("%%", "%"); assert orden[0] == orden[-1] == '"' and re.sub(r"\\(.)", r"\1", orden[1:-1]) == str(imagen), orden
    assert (casa / "icons/hicolor/256x256/apps/radiochat.png").stat().st_size > 5000
    b = T / "bin"; b.mkdir(); (b / "xdg-open").write_text(f'#!/bin/sh\necho "$1 $APPIMAGE" > "{T}/url"\n'); (b / "xdg-open").chmod(0o755); os.environ["PATH"] = f"{b}:{os.environ['PATH']}"
    assert es.abre("http://127.0.0.1:8073/") and (T / "url").read_text().split() == ["http://127.0.0.1:8073/"]; del os.environ["APPIMAGE"]; print("menú y navegador en Linux correctos")
# WASAPI necesita que se le pida convertir la frecuencia
import nucleo.audio as au
class Flujo:
    def __init__(s, **k): s.k = k
sd = types.ModuleType("sounddevice"); sd.InputStream = type("I", (Flujo,), {}); sd.OutputStream = type("O", (Flujo,), {}); sd.PortAudioError = OSError
sd.query_devices = lambda d=None, t=None: dict(hostapi=0); sd.query_hostapis = lambda i=None: dict(name=api); sd.WasapiSettings = lambda **k: k
sys.modules["sounddevice"] = sd; au.WINDOWS = True
for api, espera in (("Windows WASAPI", dict(auto_convert=True)), ("MME", None)):
    assert au.AudioTarjeta._abre(sd.InputStream, "x").k.get("extra_settings") == espera
print("audio de Windows correcto")
# macOS: un AppKit de mentira. El hilo principal atiende al Dock; el servidor va en otro y acaba antes de que se cierre la app
hechos, cola, fin = [], [], threading.Event()
class NSObject:
    @classmethod
    def alloc(c): return c()
    def init(s): return s
class App:
    def setDelegate_(s, d): s.d = d
    def setActivationPolicy_(s, p): pass
    def setMainMenu_(s, m): pass
    def terminate_(s, _):
        if s.d.applicationShouldTerminate_(s) == 1: hechos.append("cerrada"); fin.set()
    def run(s):
        s.d.applicationShouldHandleReopen_hasVisibleWindows_(s, False); s.terminate_(None)      # clic en el Dock, y Cmd+Q
        while not fin.wait(.02):
            while cola: f, a = cola.pop(0); f(*a)
class Menu(NSObject):
    def __getattr__(s, n): return lambda *a: None
app = App(); ak = types.ModuleType("AppKit"); ak.NSApplication = types.SimpleNamespace(sharedApplication=lambda: app); ak.NSApplicationActivationPolicyRegular = 0; ak.NSMenu = ak.NSMenuItem = Menu
fo = types.ModuleType("Foundation"); fo.NSObject = NSObject
pedido = []; fo.NSUserDefaults = types.SimpleNamespace(standardUserDefaults=lambda: types.SimpleNamespace(setBool_forKey_=lambda v, k: pedido.append((k, v))))
fo.NSProcessInfo = types.SimpleNamespace(processInfo=lambda: types.SimpleNamespace(beginActivityWithOptions_reason_=lambda o, r: pedido.append(o) or object())); po = types.ModuleType("PyObjCTools"); po.AppHelper = types.SimpleNamespace(callAfter=lambda f, *a: cola.append((f, a)))
sys.modules.update(AppKit=ak, Foundation=fo, PyObjCTools=po)
para = threading.Event(); srv = types.SimpleNamespace(abre_pagina=lambda: hechos.append("página"), sal=para.set)
def trabajo(): para.wait(5); hechos.append("servidor parado")
from nucleo import mac; mac.corre(trabajo, srv)
assert hechos == ["página", "servidor parado", "cerrada"], hechos; assert pedido == [("NSAppSleepDisabled", True), 0xFF00EFFFFF], pedido; print("Dock de macOS correcto, y sin App Nap"); print("TODO BIEN")
