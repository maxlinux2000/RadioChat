"""Buzón para terceros, grupos, estado y latidos en modo JS8Call (velocidad Turbo)."""
import sys, pathlib, asyncio, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, valida_config
A, B, C = "30XYZ101", "30XYZ102", "30XYZ103"
def ms(e, mio): return [dict(m) for m in e.bd.execute("select * from mensajes where mio=? and tipo='msg' order by n", (mio,))]
async def hasta(f, s):
    t = time.time()
    while time.time() - t < s:
        if f(): return time.time() - t
        await asyncio.sleep(.1)
F = []; s = lambda t: f"{t:.0f} s" if t else "sin acabar"
def di(n, ok, x=""): print("OK  " if ok else "MAL ", n, x, flush=True); F.append(not ok)
async def main():
    c = CanalSimulado(5, 3); E = []
    # A y C no se oyen; B, en medio, oye a los dos
    c.enlaces = [[None, 5, None], [5, None, 5], [None, 5, None]]
    for i, n in enumerate((A, B, C)):
        e = Estacion(tempfile.mkdtemp(), lambda d: None, c.punto(), agil=True); e.cfg = valida_config(dict(indicativo=n, localizador="IN80DK", red="js8", anuncio_min=0, info="12 W", grupos="@SIERRA" if i < 2 else "",
            modos={"js8": {"velocidad": "js8turbo", "estado": "En casa hasta las 20", "hz": 1200 + 300 * i}})); E.append(e); await e.arranca()
    a, b, x = E; await asyncio.sleep(1); quieto = lambda: not any(e.trabajos or e.bd.execute("select 1 from mensajes where estado='cola'").fetchone() for e in E)
    b.anunciate(); t = await hasta(lambda: any(k["indicativo"] == A and k.get("me_oye") is not None for k in b.contactos()) or any(k["indicativo"] == C and k.get("me_oye") is not None for k in b.contactos()), 90)
    di("contestan al latido de B", t, s(t)); await hasta(quieto, 60); await asyncio.sleep(3)
    di("vías que se ofrecen a A para llegar a C", [v[0] for v in a.elegido.vias(C)] == [f"buzon:{B}", f"relevo:{B}"], str(a.elegido.vias(C)))
    a.manda(C, "Llámame mañana", f"buzon:{B}"); t = await hasta(lambda: ms(a,1)[-1]["estado"] == "guardado", 120); di("A deja en el buzón de B un mensaje para C", t, f"{s(t)}; {b.elegido.aviso()}")
    x.manda(B, "query msgs"); t = await hasta(lambda: ms(x,0), 200); m = ms(x,0) and ms(x,0)[0]
    di("C pregunta y lo recoge, a nombre de A", t and (m["otro"], m["texto"], m["via"]) == (A, "LLAMAME MANANA", B), s(t))
    t = await hasta(lambda: not b.elegido.aviso(), 90); di("con el ACK sale del buzón", t is not None, s(t)); await hasta(quieto, 60)
    n = len(ms(x,0)); x.manda(B, "query msgs"); t = await hasta(lambda: len(ms(x,0)) > n, 120); di("sin mensajes contesta NO", t and ms(x,0)[-1]["texto"] == "NO", s(t)); await asyncio.sleep(61)
    b.elegido.saludadas.clear(); a.manda(C, "Otro recado", f"buzon:{B}"); t = await hasta(lambda: ms(a,1)[-1]["estado"] == "guardado", 120); await hasta(quieto, 60)
    n = len(ms(x,0)); x.anunciate(); t = await hasta(lambda: len(ms(x,0)) > n, 200); di("C se anuncia y B se lo entrega solo", t and ms(x,0)[-1]["texto"] == "OTRO RECADO", s(t)); await hasta(lambda: not b.elegido.aviso(), 60); await hasta(quieto, 60); await asyncio.sleep(61)
    a.manda(C, "Por relevo, hola", f"relevo:{B}"); t = await hasta(lambda: ms(a,1)[-1]["estado"] == "entregado", 240); di("relevo A>B>C con confirmación de vuelta", t and ms(x,0)[-1]["texto"] == "POR RELEVO, HOLA" and ms(x,0)[-1]["autor"] == A, s(t)); await hasta(quieto, 60); await asyncio.sleep(61)
    a.manda("@SIERRA", "¿Quién sube hoy?"); t = await hasta(lambda: any(m["otro"] == "@SIERRA" for m in ms(b,0)), 60); di("grupo con acentos", t and ms(b,0)[-1]["texto"] == "¿QUIÉN SUBE HOY?", s(t)); await hasta(quieto, 30)
    n = len(ms(a,0)); a.manda(B, "STATUS?"); t = await hasta(lambda: len(ms(a,0)) > n, 120); di("STATUS?", t and ms(a,0)[-1]["texto"] == "STATUS EN CASA HASTA LAS 20", s(t))
    n = len(ms(a,0)); a.manda(B, f"query call {C}?"); t = await hasta(lambda: len(ms(a,0)) > n, 120); di("QUERY CALL", t and ms(a,0)[-1]["texto"].startswith("YES +"), f"{s(t)}: {ms(a,0)[-1]['texto']}")
    for e in E: await e.para()
    c.cierra(); print("HAY FALLOS" if any(F) else "TODO BIEN"); sys.exit(any(F))
asyncio.run(main())
