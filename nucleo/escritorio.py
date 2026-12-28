"""Escritorio de Linux: abrir el navegador, y que el AppImage salga con su icono en el menú y en la carpeta."""
import os
import shutil
import subprocess
import webbrowser
from pathlib import Path
from .sistema import MAC, RECURSOS, WINDOWS

ENTRADA = """[Desktop Entry]
Type=Application
Name=RadioChat
GenericName=Radio chat
GenericName[es]=Chat por radio
GenericName[fr]=Messagerie par radio
GenericName[it]=Chat via radio
GenericName[de]=Funk-Chat
Exec={orden}
TryExec={ruta}
Icon={icono}
Terminal=false
StartupNotify=false
Categories=Network;HamRadio;
"""


def entorno():
    """El entorno sin lo que añade el AppImage: el navegador lo hereda y puede vivir más que nosotros."""
    return {k: v for k, v in os.environ.items() if k not in ("APPDIR", "APPIMAGE", "ARGV0", "OWD", "RADIOCHAT_PORTAUDIO",
                                                             "APPIMAGE_EXTRACT_AND_RUN")}


def _lanza(*orden):
    """True si la orden existe y no falla enseguida."""
    if not shutil.which(orden[0]):
        return False
    try:
        p = subprocess.Popen(orden, env=entorno(), start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return p.wait(8) == 0
    except subprocess.TimeoutExpired:             # el navegador ha arrancado y sigue abierto
        return True
    except OSError:
        return False


def abre(url):
    """Abre la página. Prueba varias formas, y si ninguna sirve avisa de la dirección."""
    if _lanza("xdg-open", url) or _lanza("gio", "open", url) or webbrowser.open(url):
        return True
    _lanza("notify-send", "RadioChat", url)
    return False


def abre_carpeta(d):
    """En el explorador de archivos de cada sistema."""
    if WINDOWS:
        os.startfile(d)                           # noqa: S606
        return True
    if MAC:
        return subprocess.run(["open", str(d)], check=False).returncode == 0
    return _lanza("xdg-open", str(d)) or _lanza("gio", "open", str(d))


def _escribe(f, datos):
    if not f.exists() or f.read_bytes() != datos:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(datos)


def registra():
    """Pone el AppImage en el menú de aplicaciones y su icono en el archivo. Si se mueve, se corrige al abrirlo;
    si se borra, TryExec hace que deje de salir en el menú."""
    imagen, dibujo = os.environ.get("APPIMAGE"), RECURSOS.parent / "radiochat.png"
    if not imagen or not dibujo.exists():
        return
    imagen = os.path.realpath(imagen)
    casa = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    icono = casa / "icons/hicolor/256x256/apps/radiochat.png"
    # reglas de Exec: entre comillas, con \ delante de lo especial, y otra vez \ por ser un valor de texto
    q = "".join("\\" + c if c in '"`$\\' else c for c in imagen).replace("\\", "\\\\").replace("%", "%%")
    try:
        _escribe(icono, dibujo.read_bytes())
        _escribe(casa / "applications/radiochat.desktop", ENTRADA.format(
            # con un % en la ruta, GNOME la busca sin deshacer el %% y no la encuentra: por eso va a través de env
            orden=("env " if "%" in q else "") + f'"{q}"', ruta=imagen.replace("\\", "\\\\"), icono=str(icono).replace("\\", "\\\\")).encode())
        subprocess.run(["gio", "set", imagen, "metadata::custom-icon", icono.as_uri()], env=entorno(), timeout=5,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        os.utime(imagen)                          # para que una carpeta ya abierta vuelva a mirar el icono
    except (OSError, subprocess.TimeoutExpired):
        pass                                      # sin menú se puede usar igual
