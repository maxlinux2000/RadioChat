"""Textos en varios idiomas. El original es el español, y es también la clave de cada traducción (idiomas/*.json).

El programa no sabe en qué idioma lee cada persona: cada navegador elige el suyo. Por eso _() devuelve un texto en
español que recuerda su plantilla y sus datos, y se traduce al enviarlo a cada uno (traduce).
"""
import json
import locale
import os
import sys
from .sistema import RECURSOS

IDIOMAS = ("es", "en", "fr", "it", "de")
TEXTOS = {i: json.loads((RECURSOS / "idiomas" / f"{i}.json").read_text("utf8")) for i in IDIOMAS[1:]}


def _pone(clave, datos, idioma):
    t = TEXTOS.get(idioma, {}).get(clave, clave)
    if not datos:
        return t
    d = {}
    for k, v in datos.items():
        if isinstance(v, float):
            v = str(v) if idioma == "en" else str(v).replace(".", ",")
        d[k] = v.en(idioma) if isinstance(v, Texto) else v
    return t.format(**d)


class Texto(str):
    def __new__(cls, clave, **datos):
        t = super().__new__(cls, _pone(clave, datos, "es"))
        t.clave, t.datos = clave, datos
        return t

    def en(self, idioma):
        return _pone(self.clave, self.datos, idioma)

    def __str__(self):                            # así str(ValueError(_("..."))) sigue siendo traducible
        return self

    def __copy__(self):
        return self

    def __deepcopy__(self, _):
        return self

    def __reduce__(self):
        return str, (self[:],)


_ = Texto


def traduce(x, idioma):
    """Traduce los textos que haya dentro de lo que se envía a un navegador."""
    if idioma == "es":
        return x
    if isinstance(x, Texto):
        return x.en(idioma)
    if isinstance(x, dict):
        return {k: traduce(v, idioma) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [traduce(v, idioma) for v in x]
    return x


def del_sistema():
    """Idioma para la terminal y para los avisos de antes de abrir la página."""
    c = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    if not c and sys.platform == "win32":
        import ctypes
        c = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
    return c[:2].lower() if c[:2].lower() in IDIOMAS else "en" if c else "es"
