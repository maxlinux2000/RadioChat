"""Carga los modos: cada carpeta de modos/ con una clase MODO es un modo. No hay que apuntarlo en ningún sitio."""
import importlib
import logging
import pkgutil
from nucleo.carpetas import del_sistema
from .base import Modo

# modos añadidos por la persona: los paquetes no se pueden modificar por dentro
__path__.append(str(del_sistema().datos / "modos"))


def carga():
    """[clases de modo], en el orden del interruptor. Uno que falle no impide usar los demás."""
    salida = []
    for m in pkgutil.iter_modules(__path__):
        if not m.ispkg:
            continue
        try:
            c = importlib.import_module(f"{__name__}.{m.name}").MODO
            if not (issubclass(c, Modo) and c.clave and c.nombre):
                raise TypeError("MODO debe heredar de modos.base.Modo y tener clave y nombre")
            if c.clave in [x.clave for x in salida]:
                raise ValueError(f"la clave {c.clave!r} ya la usa otro modo")
            salida.append(c)
        except Exception:
            logging.getLogger("radiochat").exception("no se pudo cargar el modo %s", m.name)
    return sorted(salida, key=lambda c: (c.orden, c.nombre))
