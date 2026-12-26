"""Rattlegram por walkies con VOX, y puente con la CB, sin radios y en tiempo real (unos 6 minutos)."""
import sys, pathlib, asyncio, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import numpy as np
from modos.rattlegram.modem import Receptor, modula
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, valida_config
MAL = []
def ok(que, bien, *extra):
    print("OK  " if bien else "MAL ", que, *extra, flush=True); MAL.append(que) if not bien else None
async def hasta(f, s):
    t = time.time()
    while time.time() - t < s:
        r = f()
        if r: return r
        await asyncio.sleep(.1)
def msj(e, q="1=1"): return [dict(f) for f in e.bd.execute(f"select * from mensajes where tipo='msg' and {q} order by n")]
async def app(punto, nombre, texto):
    "Lo que transmitiría la app de Android"
    await punto.emite(modula(texto.encode(), nombre, 12000, .5, .5))
async def main():
    x = np.pad(modula("Hola ¿qué tal? ✓ 😀".encode(), "EA4ABC/P", 48000, .4, .3), 24000)[::4]; r = Receptor(); v = [y for i in range(0, len(x), 700) for y in r.alimenta(x[i:i + 700])]
    ok("módem", [y.texto for y in v] == [None, "Hola ¿qué tal? ✓ 😀"] and v[-1].nombre == "EA4ABC/P")
    from modos.rattlegram.modem import biblioteca
    y = np.zeros(36000, np.int16); n = biblioteca().rat_emite(12000, b"", 0, b"PACO", 1500, y.ctypes.data, len(y)); v = Receptor().alimenta(np.pad(y[:n] / 40000, 8000).astype("f4"))
    ok("ping de la app", [(z.nombre, z.texto) for z in v] == [("PACO", "")], v)
    # W1 y W2: solo walkie. P: walkie y CB, con el puente. C1: solo CB. APP: un teléfono con Rattlegram
    cb, pmr = CanalSimulado(12), CanalSimulado(25, vox=1.2); E = {}
    oidos = []
    def nueva(n, red, dos=False, **k):
        au = dict(cb=cb.punto(), pmr=pmr.punto()) if dos else dict(cb=cb.punto() if red != "rattlegram" else None, pmr=pmr.punto() if red == "rattlegram" else None)
        e = Estacion(tempfile.mkdtemp(), lambda d: oidos.append((n, d)) if d["t"] == "error" else None, au); c = dict(indicativo=n, red=red, anuncio_min=0, localizador="IN80DK", simulado=1, **k)
        if dos: c["radio2"] = dict(activa=1, red="rattlegram", previo_ms=600)
        else: c["previo_ms"] = 600 if red == "rattlegram" else 100
        e.cfg = valida_config(c); E[n] = e; return e
    w1, w2 = nueva("30W1", "rattlegram"), nueva("30W2", "rattlegram", info="Walkie en el tejado"); p = nueva("30P1", MODO, True, puente=1); c1 = nueva("30C1", MODO, puente=0); tel = pmr.punto(); await tel.abre(lambda x: None)
    for e in E.values(): await e.arranca()
    ok("dos radios, cada una con su modo", [r.red for r in p.radios] == [MODO, "rattlegram"] and p.modos["rattlegram"].activo and p.modos[MODO].activo and p.modos["js8" if MODO == "chat" else "chat"].activo is False)
    await asyncio.sleep(2)
    for e in E.values():
        for r in e.radios: r.anunciate(); await asyncio.sleep(3 if MODO == "chat" or r.red == "rattlegram" else 20)
    ok("se oyen por los walkies", await hasta(lambda: {c["indicativo"] for c in w1.vecinos("rattlegram")} >= {"30W2", "30P1"}, 30), [c["indicativo"] for c in w1.vecinos("rattlegram")])
    ok("la CB se oye", await hasta(lambda: "30C1" in {c["indicativo"] for c in p.vecinos(MODO)}, 60))
    t = time.time(); w1.manda("30W2", "hola ¿me copias? 😀")
    f = await hasta(lambda: msj(w1, "mio=1 and estado='entregado'"), 30); m = msj(w2, "mio=0")
    ok("directo con confirmación y VOX", f and f[0]["intentos"] == 1 and len(m) == 1 and m[0]["texto"] == "hola ¿me copias? 😀" and m[0]["otro"] == "30W1", f"{time.time() - t:.0f} s")
    w1.manda("30W2", "INFO?"); ok("respuesta automática", await hasta(lambda: msj(w1, "mio=0 and texto='INFO: Walkie en el tejado'"), 30))
    # la app de Android: texto sin más, y nombre sin cifras
    await asyncio.sleep(8); await app(tel, "PACO", "hola desde el movil"); ok("la app, para todos", await hasta(lambda: msj(w1, "otro='TODOS' and autor='PACO'"), 8), msj(w1, "autor='PACO'")[-1:] and "")
    ok("y cruza a la CB", await hasta(lambda: msj(c1, "autor='PACO'"), 120 if MODO == "js8" else 40), [(m["texto"], m["autor"], m["via"]) for m in msj(c1, "autor='PACO'")])
    await app(tel, "PACO", "30W2 me lees"); m = await hasta(lambda: msj(w2, "otro='PACO'"), 8); ok("la app, a una estación", m and m[0]["texto"] == "me lees")
    w2.manda("PACO", "perfecto"); ok("contestarle, sin pedir confirmación", await hasta(lambda: msj(w2, "otro='PACO' and mio=1 and estado='enviado'"), 15))
    # de la CB al walkie, para todos
    await hasta(lambda: not msj(p, "estado in ('cola','enviando')"), 120); await asyncio.sleep(3); t = time.time(); c1.manda("TODOS", "buenas desde la CB")
    m = await hasta(lambda: msj(w1, "autor='30C1'") and msj(w2, "autor='30C1'"), 200 if MODO == "js8" else 40); ok("de la CB a los walkies", m and m[0]["via"] == "30P1" and m[0]["otro"] == "TODOS", m and m[0]["texto"], f"{time.time() - t:.0f} s")
    # dirigido a través del puente, con la confirmación de vuelta
    if MODO == "chat":
        await hasta(lambda: "30C1" in {i for l in w1.enlaces("rattlegram").values() for i in l}, 1) or p.radios[1].anunciate()
        ok("el walkie sabe que se llega a la CB por el puente", await hasta(lambda: "30C1" in w1.enlaces("rattlegram").get("30P1", {}), 20))
        w1.manda("30C1", "mensaje que cruza"); m = await hasta(lambda: msj(c1, "autor='30W1'"), 60); ok("del walkie a uno de la CB", m and m[0]["texto"] == "mensaje que cruza" and m[0]["otro"] == "30W1" and m[0]["via"] == "30P1", m)
        ok("y vuelve el ✓✓", await hasta(lambda: msj(w1, "otro='30C1' and estado='entregado'"), 60), [m["estado"] for m in msj(w1, "otro='30C1'")])
        p.radios[0].anunciate(); await hasta(lambda: "30W1" in {i for l in c1.enlaces("chat").values() for i in l}, 30)
        c1.manda("30W1", "respuesta desde la CB"); m = await hasta(lambda: msj(w1, "autor='30C1' and otro='30C1'"), 90); ok("de la CB a un walkie", m and m[0]["texto"] == "respuesta desde la CB", m)
        ok("con su ✓✓", await hasta(lambda: msj(c1, "otro='30W1' and mio=1 and estado='entregado'"), 90), [(m["estado"], m["via"]) for m in msj(c1, "otro='30W1' and mio=1")])
    else:
        w1.manda("30C1", "mensaje que cruza"); m = await hasta(lambda: msj(c1, "autor='30W1'"), 240); ok("del walkie a uno de JS8Call", m and m[0]["otro"] == "30W1" and "MENSAJE QUE CRUZA" in m[0]["texto"], m)
        ok("y vuelve el ✓✓", await hasta(lambda: msj(w1, "otro='30C1' and estado='entregado'"), 150), [m["estado"] for m in msj(w1, "otro='30C1'")])
    n = {k: len(msj(e, "texto like '%CB%' or texto like '%movil%'")) for k, e in E.items()}; await asyncio.sleep(20)
    ok("sin repetidos ni bucles", n == {k: len(msj(e, "texto like '%CB%' or texto like '%movil%'")) for k, e in E.items()} and not p.bd.execute("select 1 from mensajes where texto like '%> %> %'").fetchone(), n)
    p.pon_puente(False); a = len(msj(p)); w1.manda("TODOS", "esto no pasa"); await asyncio.sleep(15); ok("con el puente cerrado no pasa", not msj(c1, "texto like '%no pasa%'") and not msj(p, "mio=1 and texto like '%no pasa%'") and msj(p, "mio=0 and texto='esto no pasa'"))
    await p.cambia_config({"radio2.activa": 0}); ok("quitar la segunda radio", len(p.radios) == 1 and p.modos["rattlegram"].est is p.radios[0])
    await p.cambia_config({"radio2.activa": 1}); ok("y volver a ponerla", len(p.radios) == 2 and p.radios[1].red == "rattlegram")
    print("errores avisados:", [(n, str(d["texto"])) for n, d in oidos])
    for e in E.values(): await e.para()
    cb.cierra(); pmr.cierra()
MODO = sys.argv[1] if len(sys.argv) > 1 else "chat"
asyncio.run(main()); print("FALLAN: " + ", ".join(MAL) if MAL else "TODO BIEN"); sys.exit(bool(MAL))
