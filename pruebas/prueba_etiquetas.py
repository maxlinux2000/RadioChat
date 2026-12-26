"""Muchos mensajes seguidos con la misma etiqueta y casi el mismo texto: ninguno se pierde ni se da por entregado en falso."""
import sys, pathlib, asyncio, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import random
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, valida_config
async def ronda(snr):
    c = CanalSimulado(snr); E = []
    for n in ("30XYZ101", "30XYZ102"):
        e = Estacion(tempfile.mkdtemp(), lambda d: None, c.punto()); e.cfg = valida_config(dict(indicativo=n, anuncio_min=0, modo="rapido")); E.append(e); await e.arranca()
    a, b = E; await asyncio.sleep(1); T = [f"{k} subimos al cerro con la antena nueva y el equipo de repuesto" for k in "ABCDEFGHIJ"]
    for i, t in enumerate(T): a.manda("30XYZ102", t); a.bd.execute("update mensajes set ident=? where texto=?", (7 + 32 * i, t)); a.bd.commit()
    t0 = time.time(); q = "select count(*) from mensajes where estado='entregado'"
    while time.time() - t0 < 240 and a.bd.execute(q).fetchone()[0] < len(T): await asyncio.sleep(.2)
    ent = {r[0] for r in a.bd.execute("select texto from mensajes where estado='entregado'")}; rec = [r[0] for r in b.bd.execute("select texto from mensajes")]
    print(f"{snr} dB: entregados {len(ent)}, recibidos {len(rec)}, {time.time()-t0:.0f} s"); assert ent <= set(rec) and len(rec) == len(set(rec)) and len(ent) == len(T)
    for e in E: await e.para()
    c.cierra()
async def main(): await asyncio.gather(ronda(10), ronda(0), ronda(-1), ronda(-2)); print("TODO BIEN")
asyncio.run(main())
