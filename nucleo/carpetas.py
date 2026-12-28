"""Dónde guarda RadioChat cada cosa, según lo aconsejado en cada sistema, y la mudanza desde donde lo guardaban las versiones anteriores.

La mudanza copia primero y quita después: si se corta a medias, la próxima vez empieza de nuevo y no se ha perdido nada.
"""
import logging
import os
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from .sistema import EMPAQUETADO, MAC, WINDOWS

log = logging.getLogger("radiochat")


class Carpetas:
    """datos: mensajes, agenda, fondo y relieve. ajustes: config.json, con las claves del mando. registro: diario y cuelgues."""

    def __init__(self, datos, ajustes=None, registro=None):
        self.datos, self.ajustes, self.registro = Path(datos), Path(ajustes or datos), Path(registro or datos)

    def crea(self):
        for d in (self.datos, self.ajustes, self.registro):
            d.mkdir(parents=True, exist_ok=True)


def _xdg(var, defecto):
    v = os.environ.get(var) or ""
    return (Path(v) if os.path.isabs(v) else Path.home() / defecto) / "radiochat"


def del_sistema():
    if WINDOWS:
        junto = Path(sys.executable).resolve().parent
        if EMPAQUETADO and (junto / "portable.txt").exists():       # modo USB: todo junto al programa
            return Carpetas(junto / "datos")
        va, loc = os.environ.get("APPDATA"), os.environ.get("LOCALAPPDATA")
        casa = Path.home() / "AppData"
        d = Path(loc or casa / "Local") / "RadioChat"
        return Carpetas(d, Path(va or casa / "Roaming") / "RadioChat", d)
    if MAC:
        return Carpetas(Path.home() / "Library/Application Support/RadioChat", registro=Path.home() / "Library/Logs/RadioChat")
    return Carpetas(_xdg("XDG_DATA_HOME", ".local/share"), _xdg("XDG_CONFIG_HOME", ".config"), _xdg("XDG_STATE_HOME", ".local/state"))


def _anteriores(c):
    """Carpetas donde pudo dejar los datos una versión anterior, la más reciente primero."""
    v = []
    if WINDOWS:
        if EMPAQUETADO:                           # «datos», junto a este programa o junto al de otra versión
            aqui = Path(sys.executable).resolve().parent
            v = [aqui / "datos", *aqui.parent.glob("*/datos")]
        v.append(c.ajustes)
    v.append(c.datos.parent / "js8chat")          # cuando se llamaba JS8Chat
    v = [d for d in dict.fromkeys(v) if d != c.datos and _base(d)]
    return sorted(v, key=lambda d: -_base(d).stat().st_mtime)


def _base(d):
    return next((f for f in (d / "radiochat.db", d / "js8chat.db") if f.is_file()), None)


def _copia(vieja, nueva):
    """A una carpeta provisional, y de golpe a su sitio."""
    tmp = nueva.with_name(nueva.name + ".mudanza")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    b = _base(vieja)
    with closing(sqlite3.connect(b)) as a, closing(sqlite3.connect(tmp / "radiochat.db")) as z:
        a.backup(z)                               # así entra también lo que estuviera a medio escribir
        if z.execute("pragma integrity_check").fetchone()[0] != "ok":
            raise OSError("base de datos dañada: " + str(b))
    for f in vieja.iterdir():
        if f.name in ("laboratorio", "radiochat.log", "cuelgue.txt", ".prueba") or f.name.startswith(b.name):
            continue
        (shutil.copytree if f.is_dir() else shutil.copy2)(f, tmp / f.name)
    if nueva.exists():                            # solo se llega aquí si no tiene mensajes
        for f in nueva.iterdir():
            if not (tmp / f.name).exists():
                shutil.move(str(f), str(tmp / f.name))
        nueva.rmdir()
    tmp.rename(nueva)


def muda(c):
    """Trae lo de versiones anteriores a las carpetas de ahora. Devuelve de dónde ha venido, o None."""
    vino = None
    if not _base(c.datos):
        for vieja in _anteriores(c):
            try:
                _copia(vieja, c.datos)
                vino = vieja
                if vieja.name == "datos":         # que quede claro cuál es la buena; no se borra nada
                    libre = next(x for x in (vieja.with_name("datos-trasladados" + s) for s in ("", "-2", "-3", "-4", "-5")) if not x.exists())
                    vieja.rename(libre)
                break
            except (OSError, sqlite3.Error, StopIteration) as x:
                log.warning("no se pudieron traer los datos de %s: %s", vieja, x)
                if vino:
                    break
    c.crea()
    if c.ajustes != c.datos:
        de, a = c.datos / "config.json", c.ajustes / "config.json"
        if de.exists():
            try:
                if not a.exists():
                    escribe(a, de.read_bytes())
                    vino = vino or c.datos
                    de.unlink()
                elif de.read_bytes() == a.read_bytes():
                    de.unlink()
            except OSError as x:
                log.warning("no se pudieron mudar los ajustes: %s", x)
    if c.registro != c.datos:
        for n in ("cuelgue.txt", "radiochat.log"):
            if (c.datos / n).exists() and not (c.registro / n).exists():
                try:
                    shutil.move(str(c.datos / n), str(c.registro / n))
                except OSError:
                    pass
    return vino


def escribe(f, datos):
    """De golpe, para que un corte de luz no deje medio archivo, y que solo lo lea su dueño: lleva claves."""
    tmp = f.with_name(f.name + ".tmp")
    tmp.unlink(missing_ok=True)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "wb") as s:
        s.write(datos)
        s.flush()
        os.fsync(s.fileno())
    os.replace(tmp, f)
