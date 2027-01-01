"""Barra de actividad de JS8Call: dos estaciones de verdad, una manda un heartbeat y la otra contesta y pregunta."""
import re, sys, pathlib, asyncio, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, valida_config
import radiochat
F = []
def di(n, ok, x=""): print("OK  " if ok else "MAL ", n, x, flush=True); F.append(not ok)
async def hasta(f, s):
    t = time.time()
    while time.time() - t < s:
        if f(): return True
        await asyncio.sleep(.1)
def cfg(n): return valida_config(dict(indicativo=n, localizador="IN80DK", red="js8", info="12 W EN EL TEJADO", anuncio_min=0, simulado=1, modos={"js8": {"velocidad": "js8turbo", "hb": "0"}}))
async def main():
    usa = set(re.findall(r'src="/web/([^"]+)"', (pathlib.Path(radiochat.__file__).parent / "web/index.html").read_text("utf8"))) - {"textos.js"}
    di("la página solo pide archivos que el programa sirve", usa <= set(radiochat.WEB), usa - set(radiochat.WEB))
    c = CanalSimulado(5, 3); E = []; W = ([], [])
    for i, n in enumerate(("30AAA101", "30BBB202")):
        e = Estacion(tempfile.mkdtemp(), W[i].append, c.punto(), agil=True); e.cfg = cfg(n); await e.arranca(); E.append(e)
    a, b = E; v = lambda e, t: [m for m in e.todo()["actividad"] if m["tipo"] == t]
    a.elegido.est.anunciate()
    di("la otra estación contesta al heartbeat y sale en la lista", await hasta(lambda: v(a, "teoye"), 90), v(a, "teoye"))
    m = (v(a, "teoye") or [{}])[0]; di("   con quién es, cómo nos recibe y cómo la recibimos", m.get("de") == "30BBB202" and m.get("num") is not None and m.get("snr") is not None)
    di("   el heartbeat propio queda apuntado antes", [x["tipo"] for x in a.todo()["actividad"]][:2] == ["heartbeat", "teoye"], [x["tipo"] for x in a.todo()["actividad"]])
    di("   la otra apunta el heartbeat oído y su contestación", await hasta(lambda: v(b, "latido") and v(b, "contestas"), 20), v(b, "contestas"))
    di("   y no abre una conversación", not [x for x in a.todo()["mensajes"]])
    b.manda("30AAA101", "INFO?")
    di("si preguntan INFO? se apunta la pregunta", await hasta(lambda: v(a, "pide"), 90) and v(a, "pide")[0]["texto"] == "INFO?", v(a, "pide"))
    di("   y lo que se contesta", await hasta(lambda: v(a, "contestas"), 90) and "TEJADO" in v(a, "contestas")[0]["texto"], v(a, "contestas"))
    di("   quien pregunta ve la respuesta en su lista", await hasta(lambda: v(b, "responde"), 60) and "TEJADO" in v(b, "responde")[0]["texto"], v(b, "responde"))
    di("la página se entera al momento", {x["m"]["tipo"] for x in W[0] if x["t"] == "actividad"} >= {"heartbeat", "teoye", "pide", "contestas"})
    for i in range(320): a.anota("js8", "latido", "30CCC303")
    di("se conservan solo los 300 últimos", len(a.todo()["actividad"]) == 300)
    for e in E: await e.para()
    c.cierra(); print("HAY FALLOS" if any(F) else "TODO BIEN"); sys.exit(any(F))
asyncio.run(main())
