"""Otro RadioChat ya abierto: saber cuál es su proceso y, si está colgado, cerrarlo. Solo se mata lo que se ha comprobado que lo es.

Nunca se toca a sus procesos hijos: el navegador que abrió puede figurar como uno de ellos.
"""
import json
import logging
import os
import re
import signal
import subprocess
import threading
import time
from pathlib import Path
from .comun import VERSION
from .sistema import EMPAQUETADO, LINUX, RECURSOS, WINDOWS

log = logging.getLogger("radiochat")
RE_ORDEN = re.compile(r"(^|[/\\\s])radiochat\.py(\s|$)|RadioChat\.app/Contents/MacOS/|RadioChat\.exe", re.I)


def ponte_nombre():
    """Que en el monitor del sistema se lea «radiochat», y no «python3»."""
    if LINUX:
        try:
            import ctypes
            ctypes.CDLL(None).prctl(15, b"radiochat", 0, 0, 0)      # PR_SET_NAME
        except (OSError, AttributeError):
            pass


def _linea(pid):
    """La orden con la que se lanzó ese proceso, o «» si no existe o no es nuestro."""
    try:
        if LINUX:
            d = Path(f"/proc/{int(pid)}")
            if d.stat().st_uid != os.getuid() or (d / "stat").read_text().rpartition(")")[2].split()[0] == "Z":
                return ""
            return (d / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf8", "replace").strip()
        if WINDOWS:
            r = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"], capture_output=True, timeout=10,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            return r.stdout.decode("utf8", "replace")
        r = subprocess.run(["ps", "-o", "command=", "-U", str(os.getuid()), "-p", str(int(pid))], capture_output=True, timeout=10)
        return r.stdout.decode("utf8", "replace").strip()
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""


def es_radiochat(pid):
    return pid != os.getpid() and bool(RE_ORDEN.search(_linea(pid)))


def _dueno(puerto):
    """En Linux, el proceso que escucha en ese puerto. Sirve también con las versiones que no apuntaban su número."""
    try:
        nodos = {c[9] for n in ("tcp", "tcp6") if Path(f"/proc/net/{n}").exists()
                 for c in (x.split() for x in Path(f"/proc/net/{n}").read_text().splitlines()[1:])
                 if c[3] == "0A" and int(c[1].rpartition(":")[2], 16) == puerto}
    except (OSError, ValueError, IndexError):
        return None
    for d in Path("/proc").iterdir() if nodos else ():
        if d.name.isdigit():
            try:
                if any(os.readlink(f)[8:-1] in nodos for f in (d / "fd").iterdir() if os.readlink(f).startswith("socket:[")):
                    return int(d.name)
            except OSError:
                pass
    return None


def apunta(archivo, puerto):
    try:
        archivo.write_text(json.dumps(dict(pid=os.getpid(), puerto=puerto, version=VERSION)), "utf8")
    except OSError as x:
        log.warning("no se pudo apuntar el proceso: %s", x)


def borra(archivo):
    try:
        if json.loads(archivo.read_text("utf8"))["pid"] == os.getpid():
            archivo.unlink()
    except (OSError, ValueError, KeyError, TypeError):
        pass


def _apuntado(archivo, puerto):
    try:
        d = json.loads(archivo.read_text("utf8"))
        return int(d["pid"]) if d["puerto"] == puerto else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def mata(puerto, archivo):
    """Cierra al RadioChat que ocupa el puerto y no contesta. True si ya no está."""
    pid = _dueno(puerto) if LINUX else _apuntado(archivo, puerto)
    if not pid or not es_radiochat(pid):
        return False
    log.warning("se cierra RadioChat colgado, proceso %s", pid)
    try:
        if WINDOWS:                               # sin /T: sus hijos se quedan
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            os.kill(pid, signal.SIGTERM)          # que suelte el PTT si puede
        for i in range(60):
            time.sleep(0.1)
            if not es_radiochat(pid):
                return True
            if i == 35 and not WINDOWS:
                os.kill(pid, signal.SIGKILL)
        return False
    except ProcessLookupError:
        return True
    except (OSError, subprocess.SubprocessError) as x:
        log.warning("no se pudo cerrar: %s", x)
        return False


def sigue_al_appimage(acaba):
    """Si alguien mata el proceso «RadioChat-….AppImage», los archivos del programa desaparecen: hay que acabar también."""
    if not os.environ.get("APPIMAGE") or EMPAQUETADO:
        return
    pieza = RECURSOS / "radiochat.py"

    def mira():
        faltas = 0
        while faltas < 2:
            time.sleep(2)
            try:
                os.stat(pieza)
                faltas = 0
            except OSError:
                faltas += 1
        acaba()
        time.sleep(8)
        os._exit(0)
    threading.Thread(target=mira, name="appimage", daemon=True).start()
