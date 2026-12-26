"""Compara js8.py con JS8Call. Uso: prueba_js8.py [programa de referencia compilado con su código]"""
import sys, pathlib, random, subprocess
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from modos.js8 import mensajes as js8
from modos.js8.mensajes import *
from nucleo.modem import a_bits
random.seed(4)
P = "HOLA BUENAS TARDES QUE TAL SE ESCUCHA POR AHI MAÑANA SÁBADO QUEDAMOS A LAS 10:30 EN EL REPETIDOR ANTENA VERTICAL 12W ¿VIENES? OK, 73! THE QUICK BROWN FOX XQZWK #5 (PRUEBA) 27.245 A".split()
N = ["30XYZ123", "30ABC456", "EA4ABC", "EA1XYZ/P", "K1A", "161DX102", "F/EA3QQ", "26AT101", "3DA0XY", "3XABC1"[:6]]
def texto(): return " ".join(random.choice(P) for _ in range(random.randint(1, 18)))[:128].strip()
def monta(T, per=15, falta=None):
    m, r = Montador(), []
    for i, (b, t) in enumerate(T):
        if i != falta: r += m.mete(b, t, 1500 + random.uniform(-2, 2), i * per, per, snr=0)
    return r
n = 0
for _ in range(600):
    yo, otro = random.sample(N[:9], 2); rap = random.random() < .5
    cmd = random.choice(["", "MSG ", "INFO ", "SNR -12", "SNR +05", "INFO?", "SNR?", "HEARING?", "ACK", "HEARING ", ">", "73"])
    t = texto() if cmd in ("", "MSG ", "INFO ", ">") else "30ABC456 EA4ABC" if cmd == "HEARING " else ""
    if cmd == "" and js8._RE_ORDEN.match(" " + t)[1] != " ": continue
    T = tramas_mensaje(yo, "IN80", otro, cmd + t, rap); r = monta(T); assert len(r) == 1, r
    r = r[0]; assert (r["de"], r["a"], r["texto"], r["entero"]) == (yo, otro, t, True), (cmd, t, r); n += 1
    assert r["num"] == {"SNR -12": -12, "SNR +05": 5}.get(cmd)
print(n, "mensajes de ida y vuelta en Python")
T = tramas_mensaje(N[0], "IN80", N[1], "MSG " + "HOLA " * 20, False); r = monta(T, falta=4); assert not r[0]["entero"] and "…" in r[0]["texto"]
assert monta(tramas_latido(N[0], "IN80"))[0]["zona"] == "IN80" and monta(tramas_latido(N[0], "IN80", True))[0]["cq"] == "CQ CQ CQ"
assert monta(tramas_mensaje(N[0], "IN80", TODOS, "HOLA A TODOS", False))[0]["a"] == TODOS
for g in ["IN80", "JN11", "AA00", "RR99", "FN42", "PF95"]: assert monta(tramas_latido(N[0], g))[0]["zona"] == g, g
if len(sys.argv) > 1:
    R = subprocess.Popen([sys.argv[1]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def pide(*a): R.stdin.write("\t".join(map(str, a)) + "\n"); R.stdin.flush(); return R.stdout.readline().rstrip("\n")
    ida = vuelta = nuestras = suyas = 0
    for _ in range(500):
        yo, otro = random.sample(N[:9], 2); sm = random.choice([0, 1, 2, 4]); cmd = random.choice(["", "MSG ", "SNR -07", "INFO?", "INFO ", ">", "ACK"])
        t = texto() if cmd in ("", "MSG ", "INFO ", ">") else ""
        if cmd == "" and js8._RE_ORDEN.match(" " + t)[1] != " ": continue
        T = tramas_mensaje(yo, "IN80", otro, cmd + t, sm != 0)
        leido = "".join(pide("D", a_caracteres(b), tp, sm) for b, tp in T)
        espera = t + (" " + suma(t) if cmd in ("MSG ", ">") else "")
        cab = f"{yo}: {otro}" + ("" if cmd == ">" else " ")
        assert leido.startswith(cab) and leido.rstrip().endswith((espera or cmd).strip()), (cmd, t, leido); ida += 1; nuestras += len(T)
        S = pide("E", yo, "IN80", f"{otro}{'' if cmd == '>' else ' '}{cmd}{t}", sm).split()
        r = monta([([v for ch in f.split(":")[0] for v in a_bits(ALF64.index(ch), 6)], int(f.split(":")[1])) for f in S])
        assert len(r) == 1 and (r[0]["de"], r[0]["a"], r[0]["texto"], r[0]["entero"]) == (yo, otro, t, True), (cmd, t, S, r); vuelta += 1; suyas += len(S)
    print(f"JS8Call entiende {ida} mensajes nuestros; nosotros {vuelta} suyos. Tramas: {nuestras} nuestras, {suyas} suyas")
    for g in ["IN80", "JN11", "FN42", "PF95", "RR99"]: assert pide("D", a_caracteres(tramas_latido(N[0], g)[0][0]), 3, 0).strip().endswith(g)
print("JS8 correcto")
