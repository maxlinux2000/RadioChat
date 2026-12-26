"""Lo que cambia entre Linux, Windows y macOS, y entre el código suelto y los paquetes."""
import os
import subprocess
import sys
from pathlib import Path

WINDOWS, MAC, LINUX = sys.platform == "win32", sys.platform == "darwin", sys.platform.startswith("linux")
EMPAQUETADO = getattr(sys, "frozen", False)       # PyInstaller: Windows portable y app de macOS
RECURSOS = Path(sys._MEIPASS) if EMPAQUETADO else Path(__file__).resolve().parent.parent


def _se_puede_escribir(d):
    try:
        d.mkdir(parents=True, exist_ok=True)
        p = d / ".prueba"
        p.write_text("")
        p.unlink()
        return True
    except OSError:
        return False


def carpeta_datos():
    """Mensajes y ajustes. En Windows portable van junto al programa, para llevarlos en un USB."""
    if WINDOWS:
        if EMPAQUETADO:
            d = Path(sys.executable).resolve().parent / "datos"
            if _se_puede_escribir(d):
                return d
        return Path(os.environ.get("APPDATA") or Path.home()) / "RadioChat"
    if MAC:
        return Path.home() / "Library/Application Support/RadioChat"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "radiochat"


def aviso_grave(texto):
    """Un error de antes de poder abrir la página. Sin terminal nadie lo leería: sale en una ventana."""
    print(texto, file=sys.stderr, flush=True)
    if not EMPAQUETADO or os.environ.get("RADIOCHAT_SIN_VENTANAS"):
        return
    if WINDOWS:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(texto), "RadioChat", 0x10)
    elif MAC:
        subprocess.run(["osascript", "-e", "on run a", "-e",
                        'display dialog (item 1 of a) with title "RadioChat" buttons {"OK"} default button 1 with icon stop',
                        "-e", "end run", str(texto)], check=False)
