"""Dos estaciones en modo JS8Call y el interruptor, por el canal simulado (velocidad Turbo)."""
import sys, pathlib, asyncio, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, valida_config
A, B, C = "30XYZ101", "30XYZ102", "EA4ABC"
def ms(e, mio): return [dict(m) for m in e.bd.execute("select * from mensajes where mio=? and tipo='msg' order by n", (mio,))]
async def hasta(f, s):
    t = time.time()
    while time.time() - t < s:
        if f(): return time.time() - t
        await asyncio.sleep(.1)
def di(n, ok, x=""): print("OK  " if ok else "MAL ", n, x, flush=True); F.append(not ok)
F = []; s = lambda t: f"{t:.0f} s" if t else "sin acabar"
async def main():
    c = CanalSimulado(5, 3); E = []
    for i, n in enumerate((A, B, C)):
        e = Estacion(tempfile.mkdtemp(), lambda d: None, c.punto(), agil=True); e.cfg = valida_config(dict(indicativo=n, localizador="IN80DK", red="js8", js8_modo="js8turbo", anuncio_min=0, info="12 W vertical", js8_hz=1200 + 300 * i)); E.append(e); await e.arranca()
    a, b, x = E; await asyncio.sleep(1)
    a.manda(B, "Mañana quedamos a las 10:30"); t = await hasta(lambda: ms(a,1)[0]["estado"] == "entregado", 120)
    di("MSG con ACK", t and ms(b,0)[0]["texto"] == "MANANA QUEDAMOS A LAS 10:30", s(t))
    a.cfg["modos"]["js8"]["confirma"] = 0; a.manda(B, "¿Sábado o mañana?"); x.manda("TODOS", "Hola vecinos"); t = await hasta(lambda: len(ms(b,0)) >= 3, 120)
    di("texto libre con acentos y mensaje a todos, a la vez", t and {"¿SÁBADO O MAÑANA?", "HOLA VECINOS"} <= {m["texto"] for m in ms(b,0)}, s(t))
    for q, r in (("INFO?", "INFO 12 W VERTICAL"), ("SNR?", "SNR +"), ("GRID?", "GRID IN80DK"), ("HEARING?", "HEARING")):
        n = len(ms(a,0)); a.manda(B, q); t = await hasta(lambda: len(ms(a,0)) > n, 120); u = ms(a,0)[-1]["texto"]; di(q, t and u.startswith(r), f"{s(t)}: {u}")
    a.manda(B, ">"[:0] + "x"); await hasta(lambda: ms(a,1)[-1]["estado"] == "enviado", 60)
    x.bd.execute("delete from contactos"); b.anunciate(); t = await hasta(lambda: any(k["indicativo"] == B and k["localizador"] == "IN80" for k in x.contactos()), 40); await hasta(lambda: not b.transmite, 9); di("latido con zona", t, s(t))
    a.cfg["modos"]["js8"]["confirma"] = 0; a.manda(B, f">{C} hola por relevo"); t = await hasta(lambda: any("RELEVO" in m["texto"] for m in ms(x,0)), 160); di("relevo A>B>C", t and ms(x,0)[-1]["autor"] == A and ms(x,0)[-1]["via"] == B, s(t))
    t = await hasta(lambda: a.transmite, 1) or a.manda(B, "mensaje largo que voy a cortar en cuanto empiece a salir por la antena"); await hasta(lambda: a.transmite, 60); a.calla(); t = await hasta(lambda: ms(a,1)[-1]["estado"] == "cancelado", 5); di("Parar corta la emisión", t is not None and not a.transmite)
    # interruptor: A pasa a JS8Chat; B sigue en JS8Call
    await a.cambia_red("chat"); await b.cambia_red("js8"); n = len(ms(b,0)); a.manda(B, "¿Me lees en JS8Chat?"); t = await hasta(lambda: len(ms(b,0)) > n, 60)
    di("en JS8Call se ve quien habla JS8Chat, sin contestarle", t and ms(b,0)[-1]["red"] == "chat" and A in b.estado()["ajena"].get("chat", []), s(t))
    t = await hasta(lambda: ms(a,1)[-1]["estado"] == "espera", 120); await b.cambia_red("chat"); b.anunciate(); a.bd.execute("update mensajes set ultimo=ultimo-60"); t = await hasta(lambda: ms(a,1)[-1]["estado"] == "entregado", 90)
    di("al cambiar B de red, llega la confirmación", t and len(ms(b,0)) == n + 1, s(t))
    for e in E: await e.para()
    c.cierra(); print("HAY FALLOS" if any(F) else "TODO BIEN"); sys.exit(any(F))
asyncio.run(main())
