"""Heartbeat y CQ del modo JS8Call: el menú de intervalos, el botón y las configuraciones de antes."""
import sys, pathlib, asyncio, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, completa_config, valida_config
F = []
def di(n, ok, x=""): print("OK  " if ok else "MAL ", n, x, flush=True); F.append(not ok)
async def hasta(f, s):
    t = time.time()
    while time.time() - t < s:
        if f(): return True
        await asyncio.sleep(.05)
def cfg(red="js8", minutos=0, **js8): return valida_config(dict(indicativo="30XYZ101", localizador="IN80DK", red=red, anuncio_min=minutos, simulado=1, modos={"js8": {"velocidad": "js8turbo", **js8}}))
async def main():
    for viejo, hb, n in ((15, "15", 15), (0, "0", 20), (25, "n", 25), (60, "60", 60)):
        j = completa_config(dict(indicativo="30XYZ101", anuncio_min=viejo, modos={"js8": {"velocidad": "js8normal"}}))["modos"]["js8"]
        di(f"una configuración de antes con {viejo} min se conserva", (j["hb"], j["hb_n"]) == (hb, n), j)
    j = completa_config({})["modos"]["js8"]; di("instalación nueva: cada 15 minutos", j["hb"] == "15")
    c = CanalSimulado(5, 3); e = Estacion(tempfile.mkdtemp(), lambda d: None, c.punto(), agil=True); e.cfg = cfg(hb="0"); await e.arranca(); m = e.elegido; r = m.est; S = []
    async def emite(tramas, vel, latido=False): S.append(("hb" if latido else "cq", tramas))
    m._emite = emite
    di("a petición no se programa nada", not await hasta(lambda: r.anuncio_en or S, 1.5))
    r.anunciate(); di("el botón Heartbeat transmite", await hasta(lambda: S, 3) and [x[0] for x in S] == ["hb"])
    await asyncio.sleep(1); di("y no se repite", len(S) == 1 and not r.anuncio_en and e.estado()["hb"] == 0, r.anuncio_en)
    S.clear(); r.llama(); di("Anunciarme transmite un CQ", await hasta(lambda: S, 3) and [x[0] for x in S] == ["cq"])
    for hb, n in (("10", 10), ("60", 60), ("n", 7)):
        d = cfg(hb=hb, hb_n=7, minutos=33); await e._estrena(d); S.clear()
        di(f"intervalo {hb}: el modo dice {n} min", e.elegido.periodo_anuncio() == n * 60)
        await hasta(lambda: r.anuncio_en, 3); falta = (r.anuncio_en or 0) - time.monotonic()
        di("   queda programado dentro de ese plazo", 0 < falta <= n * 60 * 1.1 + 1 and e.estado()["hb"] >= 1, f"{falta:.0f} s")
        r.anunciate(); await hasta(lambda: S, 3); await hasta(lambda: (r.anuncio_en or 0) > time.monotonic() + 1, 3); falta = r.anuncio_en - time.monotonic()
        di("   tras transmitir, la cuenta empieza de nuevo", n * 60 * .88 < falta < n * 60 * 1.12 and len(S) == 1, f"{falta:.0f} s")
        antes = r.anuncio_en; r.llama(); await hasta(lambda: len(S) == 2, 3); di("   un CQ no mueve el heartbeat", r.anuncio_en == antes)
    try: cfg(hb="7"); di("se rechaza un intervalo que no está en el menú", False)
    except ValueError as x: di("se rechaza un intervalo que no está en el menú", True, x)
    j = cfg(hb="n", hb_n=2)["modos"]["js8"]["hb_n"]; di("el intervalo propio no baja de 5 minutos", j == 5, j)
    await e._estrena(cfg(red="chat", minutos=0, hb="15")); e.elegido.est.llama(); await asyncio.sleep(.5)
    di("en los otros modos no hay CQ, y manda el ajuste general", not e.elegido.est.llamada and e.elegido.periodo_anuncio() == 0)
    await e.para(); c.cierra(); print("HAY FALLOS" if any(F) else "TODO BIEN"); sys.exit(any(F))
asyncio.run(main())
