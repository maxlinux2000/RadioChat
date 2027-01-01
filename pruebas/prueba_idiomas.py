"""Cada texto del programa tiene traducción en todos los idiomas, con los mismos datos, y no sobra ninguna.

Con --lista escribe los textos que faltan, para traducirlos.
"""
import ast, json, re, sys, pathlib
from html.parser import HTMLParser
RAIZ = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(RAIZ))
# iguales en todas partes, o ejemplos que no se traducen
IGUAL = {"RadioChat", "30XYZ123", "IN80DK", "RTS", "DTR", "0/128", "ABCD-EFGH-JKLM-NPQR", "PMR446", "CB, 27 MHz", "VHF, 145 MHz", "UHF, 433 MHz", "MHz", "Hamlib (rigctld)", "Natural Earth · GeoNames"}
textos = {}
def anota(t, donde):
    if t and t not in IGUAL and re.search("[a-zA-Zñáéíóú]{2}", t): textos.setdefault(t, donde)
def python(f):
    for n in ast.walk(ast.parse(f.read_text("utf8"))):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_", "t") and n.args and isinstance(n.args[0], ast.Constant): anota(n.args[0].value, f.name)
class Html(HTMLParser):
    mudo = 0
    def __init__(s, donde): super().__init__(); s.donde = donde
    def handle_starttag(s, t, a):
        s.mudo += t in ("script", "style")
        for k, v in a:
            if k in ("title", "placeholder", "aria-label"): anota(v, s.donde)
    def handle_endtag(s, t): s.mudo -= t in ("script", "style")
    def handle_data(s, d):
        if not s.mudo: anota(d.strip(), s.donde)
def js(t, donde):
    for m in re.finditer(r"(?<![\w$.])_\(", t):
        k, prof, i = m.end(), 1, m.end()
        while prof:                               # hasta la coma de los datos o el paréntesis de cierre
            if t[i] == '"':
                f = re.compile(r'"((?:[^"\\]|\\.)*)"').match(t, i); anota(f[1], donde); i = f.end(); continue
            prof += (t[i] == "(") - (t[i] == ")")
            if t[i] == "," and prof == 1: break
            i += 1
for f in [RAIZ / "radiochat.py", *(RAIZ / "nucleo").glob("*.py"), *(RAIZ / "modos").rglob("*.py")]: python(f)
for f in (RAIZ / "web").glob("*.html"):
    t = f.read_text("utf8"); Html(f.name).feed(t); js(t, f.name)
for n in ("mapa.js", "actividad.js", "agenda.js", "mando.js", "ordenes.js", "punto.js", "buscador.js", "partes.js", "vision.js"):
    t = (RAIZ / "web" / n).read_text("utf8"); js(t, n)
    if n != "vision.js":                          # allí cada texto lleva ya su _()
      for x in re.findall(r"innerHTML=`(<canvas.*?|<header.*?)`;", t, re.S): Html(n).feed(x)
if "--lista" in sys.argv:
    en = json.loads((RAIZ / "idiomas/en.json").read_text("utf8")); print("\n".join(t for t in textos if t not in en)); sys.exit()
mal = 0
for i in ("en", "fr", "it", "de"):
    d = json.loads((RAIZ / "idiomas" / f"{i}.json").read_text("utf8")); hueco = lambda x: sorted(re.findall(r"\{\w+\}", x))
    for t, donde in textos.items():
        if t not in d: print(f"{i}: falta  {t!r} ({donde})"); mal += 1
        elif hueco(t) != hueco(d[t]): print(f"{i}: datos distintos  {t!r} -> {d[t]!r}"); mal += 1
    for t in d.keys() - textos.keys(): print(f"{i}: sobra  {t!r}"); mal += 1
from nucleo.idioma import _, traduce
import copy
e = ValueError(_("La nota admite {n} caracteres como máximo", n=60)); x = traduce(dict(t="error", texto=str(e), l=[copy.deepcopy(_("{nombre}: {s} s por trama, {hz} Hz", nombre=_("Rápido"), s=0.3, hz=2000))]), "en")
assert "60" in x["texto"] and x["texto"] != str(e) and x["l"][0].startswith("Fast: 0.3"), x
print(len(textos), "textos en 5 idiomas:", "HAY FALLOS" if mal else "TODO BIEN"); sys.exit(bool(mal))
