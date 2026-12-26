"""Red de walkies: un repetidor en un alto, rutas de varios saltos y puente a la CB. En tiempo real, unos 4 minutos."""
import sys, pathlib, asyncio, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from modos.rattlegram.modem import modula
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
def msj(e, q="1=1"): return [dict(f) for f in e.bd.execute(f"select * from mensajes where {q} order by n")]
def est(punto, n, cb=None, **k):
    e = Estacion(tempfile.mkdtemp(), lambda d: None, dict(pmr=punto, cb=cb)); c = dict(indicativo=n, red="chat" if cb else "rattlegram", anuncio_min=0, localizador="IN80DK", simulado=1, previo_ms=600, modos={"rattlegram": k})
    if cb: c.update(previo_ms=100, puente=1, radio2=dict(activa=1, red="rattlegram", previo_ms=600))
    e.cfg = valida_config(c); return e
async def anuncia(*E):
    for e in E: e.radios[-1].anunciate(); await asyncio.sleep(5)
async def repetidor():
    # A, C y un teléfono con la app no se oyen entre sí; al repetidor lo oyen todos, y P además está en la CB con X
    pmr, cb = CanalSimulado(25, vox=1.2), CanalSimulado(12)
    a, c, r = est(pmr.punto(), "30A1"), est(pmr.punto(), "30C1"), est(pmr.punto(), "30RPT1", repetidor=1); p = est(pmr.punto(), "30P1", cb.punto()); tel = pmr.punto(); await tel.abre(lambda x: None)
    x = Estacion(tempfile.mkdtemp(), lambda d: None, cb.punto()); x.cfg = valida_config(dict(indicativo="30X1", red="chat", anuncio_min=0, previo_ms=100, simulado=1))
    for i in range(5):
        for j in range(5): pmr.enlaces[i][j] = 25 if i != j and 2 in (i, j) else None
    E = [a, c, r, p, x]
    for e in E: await e.arranca()
    await asyncio.sleep(1); x.anunciate(); await asyncio.sleep(3); p.radios[0].anunciate(); await asyncio.sleep(3); await anuncia(a, c, p, r)
    ok("A sabe que se llega a C por el repetidor", a.modos["rattlegram"]._alcance().get("30C1") == (1, "30RPT1"), a.modos["rattlegram"]._alcance()); ok("y a la CB, dos más allá", a.modos["rattlegram"]._alcance().get("30X1") == (2, "30RPT1"))
    t = time.time(); a.manda("30C1", "hola desde el valle"); m = await hasta(lambda: msj(c, "tipo='msg' and mio=0"), 30); ok("A → C", m and (m[0]["texto"], m[0]["autor"], m[0]["otro"], m[0]["via"]) == ("hola desde el valle", "30A1", "30A1", "30RPT1"), m and f"{time.time() - t:.0f} s")
    ok("✓✓ de vuelta", await hasta(lambda: msj(a, "estado='entregado'"), 20), f"{time.time() - t:.0f} s")
    c.manda("TODOS", "buenas a todos"); ok("para todos, repetido", await hasta(lambda: msj(a, "otro='TODOS' and autor='30C1' and texto='buenas a todos'") and msj(p, "otro='TODOS' and autor='30C1'"), 20)); ok("y cruza a la CB", await hasta(lambda: msj(x, "autor='30C1'"), 30))
    await asyncio.sleep(5); await tel.emite(modula("me oye alguien".encode(), "PACO", 12000, .5, .5)); ok("la app original, repetida", await hasta(lambda: msj(a, "autor='PACO'") and msj(c, "autor='PACO'"), 20))
    await asyncio.sleep(8); t = time.time(); a.manda("30X1", "del valle a la CB"); m = await hasta(lambda: msj(x, "autor='30A1'"), 60); ok("walkie → repetidor → puente → CB", m and m[0]["texto"] == "del valle a la CB", f"{time.time() - t:.0f} s"); ok("✓✓ por todo el camino", await hasta(lambda: msj(a, "otro='30X1' and estado='entregado'"), 60), f"{time.time() - t:.0f} s")
    p.radios[0].anunciate(); await asyncio.sleep(6); t = time.time(); x.manda("30A1", "de la CB al valle"); m = await hasta(lambda: msj(a, "autor='30X1'"), 90); ok("la CB sabe llegar al valle", "30A1" in x.modos["chat"]._alcance(), x.modos["chat"]._alcance()); ok("CB → puente → repetidor → walkie", m and m[0]["texto"] == "de la CB al valle" and m[0]["otro"] == "30X1", f"{time.time() - t:.0f} s"); ok("✓✓ a la CB", await hasta(lambda: msj(x, "otro='30A1' and estado='entregado'"), 60), f"{time.time() - t:.0f} s")
    # C se apaga: el repetidor lo guarda y se lo da cuando vuelve
    pmr.enlaces[1][2] = pmr.enlaces[2][1] = None; a.manda("30C1", "para cuando vuelvas"); ok("el repetidor se hace cargo", await hasta(lambda: msj(a, "texto='para cuando vuelvas' and estado='camino'"), 30)); await hasta(lambda: msj(r, "texto like '%cuando vuelvas' and estado='espera'"), 60)
    pmr.enlaces[1][2] = pmr.enlaces[2][1] = 25; r.bd.execute("update mensajes set ultimo=ultimo-60"); await anuncia(c); ok("y lo entrega al volver", await hasta(lambda: msj(c, "texto='para cuando vuelvas'") and msj(a, "texto='para cuando vuelvas' and estado='entregado'"), 40))
    await asyncio.sleep(15); rep = [f["texto"] for f in msj(r, "tipo='repite'")]; ok("nada se repite dos veces", len(rep) == len(set(rep)), rep); ok("ni llega dos veces", all(len({(m["autor"], m["texto"]) for m in msj(e, "mio=0 and tipo='msg'")}) == len(msj(e, "mio=0 and tipo='msg'")) for e in E))
    for e in E: await e.para()
    pmr.cierra(); cb.cierra()
async def cadena():
    # 1 — 2 — 3 — 4, sin repetidor
    pmr = CanalSimulado(25, vox=1.2); E = [est(pmr.punto(), f"30Z{i}") for i in range(1, 5)]
    for i in range(4):
        for j in range(4): pmr.enlaces[i][j] = 25 if abs(i - j) == 1 else None
    for e in E: await e.arranca()
    await asyncio.sleep(1); await anuncia(*E, *E[::-1]); m = E[0].modos["rattlegram"]; ok("cadena: 1 conoce a 4", m._alcance().get("30Z4") == (2, "30Z2"), m._alcance())
    t = time.time(); E[0].manda("30Z4", "tres saltos"); r = await hasta(lambda: msj(E[3], "tipo='msg' and mio=0"), 60); ok("cadena: llega", r and r[0]["autor"] == "30Z1" and r[0]["texto"] == "tres saltos", f"{time.time() - t:.0f} s"); ok("cadena: ✓✓", await hasta(lambda: msj(E[0], "estado='entregado'"), 40), f"{time.time() - t:.0f} s")
    E[3].manda("30Z1", "INFO?"); ok("cadena: consulta contestada", await hasta(lambda: msj(E[3], "mio=0 and texto like 'INFO:%'"), 90))
    for e in E: await e.para()
    pmr.cierra()
asyncio.run(repetidor()); asyncio.run(cadena()); print("FALLAN: " + ", ".join(MAL) if MAL else "TODO BIEN"); sys.exit(bool(MAL))
