"""Versiones anteriores de RadioChat que se han quedado en el disco. Se enseñan, y van a la papelera solo si la persona quiere.

Linux: los AppImage de la misma carpeta. Windows: las carpetas de la versión portable, junto a esta. macOS: nada, la persona
sustituye la app al arrastrarla. Nunca se toca el código suelto, ni una carpeta con datos, ni una versión más nueva.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote
from .comun import VERSION
from .escritorio import entorno
from .sistema import EMPAQUETADO, WINDOWS

RE_IMAGEN = re.compile(r"^RadioChat-(\d+)\.(\d+)\.(\d+)-linux-\w+(?: ?\(\d+\))?\.AppImage$")
RE_CARPETA = re.compile(r"^RadioChat-(\d+)\.(\d+)\.(\d+)-windows-x64-portable(?: ?\(\d+\))?$")


def _numero(v):
    return tuple(map(int, v.split(".")))


def _peso(p):
    return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def _es_imagen(p):
    """Un AppImage de verdad: programa de Linux con la marca AI y un disco comprimido dentro."""
    with open(p, "rb") as f:
        c = f.read(11)
        if c[:4] != b"\x7fELF" or c[8:] != b"AI\x02":
            return False
        f.seek(0)
        return b"hsqs" in f.read(4 << 20)


def _es_radiochat(p):
    """Mira dentro del AppImage sin abrir el programa: solo saca su ficha."""
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([str(p), "--appimage-extract", "radiochat.desktop"], cwd=t, env=entorno(), timeout=20, check=False,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        f = Path(t) / "squashfs-root/radiochat.desktop"
        return f.is_file() and "Name=RadioChat\n" in f.read_text("utf8")


def busca():
    """[{ruta, nombre, version, mb}], de la más vieja a la más nueva."""
    v, yo = [], _numero(VERSION)
    try:
        if WINDOWS and EMPAQUETADO:
            esta = Path(sys.executable).resolve().parent
            raiz = esta.parent if RE_CARPETA.match(esta.parent.name) else esta      # el zip lleva dentro la carpeta RadioChat
            for p in raiz.parent.iterdir():
                m = RE_CARPETA.match(p.name)
                if m and p.is_dir() and p != raiz and tuple(map(int, m.groups())) < yo and any(p.glob("RadioChat/RadioChat.exe")) \
                        and not any(p.glob("**/datos")) and not any(p.glob("**/portable.txt")):
                    v.append((p, m))
        elif os.environ.get("APPIMAGE"):
            esta = Path(os.environ["APPIMAGE"]).resolve()
            for p in esta.parent.iterdir():
                m = RE_IMAGEN.match(p.name)
                if m and p.is_file() and not p.is_symlink() and p.resolve() != esta and tuple(map(int, m.groups())) < yo and _es_imagen(p):
                    v.append((p, m))
        v.sort(key=lambda x: tuple(map(int, x[1].groups())))
        return [dict(ruta=str(p), nombre=p.name, version=".".join(m.groups()), mb=round(_peso(p) / 1e6)) for p, m in v]
    except OSError:
        return []


def quita(rutas):
    """A la papelera las que se han pedido y siguen valiendo. Devuelve (cuántas, nombres de las que no se ha podido)."""
    bien, mal, hay = 0, [], {x["ruta"]: x for x in busca()}
    for r in rutas:
        if r not in hay:
            continue
        p = Path(r)
        try:
            if p.is_file() and not _es_radiochat(p):
                raise OSError("no es RadioChat")
            _papelera(p)
            bien += 1
        except (OSError, subprocess.SubprocessError):
            mal.append(p.name)
    return bien, mal


def _papelera(p):
    if WINDOWS:
        return _papelera_windows(p)
    if shutil.which("gio") and subprocess.run(["gio", "trash", "--", str(p)], env=entorno(), timeout=30, stdin=subprocess.DEVNULL,
                                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode == 0 and not p.exists():
        return
    # como dice la norma de freedesktop.org: el archivo por un lado y de dónde vino por otro
    casa = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "Trash"
    for d in ("files", "info"):
        (casa / d).mkdir(parents=True, exist_ok=True, mode=0o700)
    n = next(x for x in [p.name, *(f"{p.stem} {i}{p.suffix}" for i in range(2, 1000))] if not (casa / "files" / x).exists())
    ficha = casa / "info" / (n + ".trashinfo")
    ficha.write_text(f"[Trash Info]\nPath={quote(str(p))}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n", "utf8")
    try:
        shutil.move(str(p), str(casa / "files" / n))
    except OSError:
        ficha.unlink(missing_ok=True)
        raise


def _papelera_windows(p):
    import ctypes
    from ctypes import wintypes

    class Op(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", wintypes.LPCWSTR)]
    # borrar, guardando para deshacer, sin preguntas ni ventanas
    op = Op(None, 3, str(p) + "\0", None, 0x40 | 0x10 | 0x4 | 0x400, False, None, None)
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or op.fAnyOperationsAborted or p.exists():
        raise OSError("la papelera no lo ha aceptado")
