"""Estaciones completas por el canal simulado, en tiempo real."""
import sys, pathlib, asyncio, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, valida_config
N = ["30XYZ101", "30XYZ102", "30XYZ103", "30XYZ104"]; A, B, C, D = N
G = ["IN80DK", "IN80FL", "IN80HM", "IN80JN"]
async def red(k=2, snr=10, modo="normal", cadena=False, **x):
    c = CanalSimulado(snr, k); r = []
    if cadena: c.enlaces = [[snr if abs(i - j) == 1 else None for j in range(k)] for i in range(k)]
    for i in range(k):
        e = Estacion(tempfile.mkdtemp(), lambda d: None, c.punto(), agil=True)
        e.cfg = valida_config({**dict(indicativo=N[i], localizador=G[i], modo=modo, anuncio_min=0, info="Emisora de prueba"), **x}); r.append(e)
    for e in r: await e.arranca()
    await asyncio.sleep(1.5); return c, *r
def ms(e, mio): return [dict(m) for m in e.bd.execute("select * from mensajes where mio=? and tipo='msg' order by n", (mio,))]
async def hasta(f, s):
    t = time.time()
    while time.time() - t < s:
        if f(): return time.time() - t
        await asyncio.sleep(.1)
    return None
fin = lambda e: all(m["estado"] in ("entregado", "enviado", "fallo", "espera") for m in ms(e, 1))
async def cierra(c, *e):
    for x in e: await x.para()
    c.cierra()
todo = True
def di(n, ok, extra=""):
    global todo; todo &= bool(ok); print("OK  " if ok else "MAL ", n, extra, flush=True)
s = lambda t: f"{t:.0f} s" if t else "sin acabar"
async def basicas():
    c, a, b = await red()
    a.manda(B, "Hola, ¿me recibes bien?"); t = await hasta(lambda: fin(a), 30)
    di("mensaje y confirmación", ms(a,1)[0]["estado"] == "entregado" and ms(b,0)[0]["texto"] == "Hola, ¿me recibes bien?", s(t))
    a.manda("TODOS", "CQ vecinos"); b.anunciate(); await hasta(lambda: fin(a), 20); await asyncio.sleep(5)
    k = a.contactos(); di("a todos, y anuncio con distancia", ms(b,0)[-1]["otro"] == "TODOS" and k[0].get("km") == 15, f"{k[0].get('km')} km")
    n = len(ms(b,0)); ts = []
    for k in range(5):
        a.manda(B, f"Salen a la vez A{k}"); b.manda(A, f"Salen a la vez B{k}"); ts.append(await hasta(lambda: fin(a) and fin(b), 90))
    di("los dos a la vez, 5 veces", all(m["estado"] in ("entregado", "enviado") for m in ms(a,1) + ms(b,1)) and len(ms(b,0)) == n + 5, " ".join(map(s, ts)))
    env = []; orig = a.modos["chat"]._emite
    async def cuenta(tr, m): env.append(len(tr)); assert tr[0][0] == 1 or tr[0][1:5] == [0]*4; await orig(tr, m)
    a.modos["chat"]._emite = cuenta; n0 = [None]
    def corta(n):
        if a.transmite and n0[0] is None: n0[0] = n
        return n0[0] is not None and 30000 < n - n0[0] < 45600
    c.corta = corta
    largo = "Mañana quedamos a las 10:30 en el repetidor, lleva el walkie y la antena pequeña que hicimos el sábado. ¡Un abrazo a todos, José!"[:128]
    a.manda(B, largo); t = await hasta(lambda: fin(a), 60); c.corta = None
    di("128 caracteres con un corte", ms(b,0)[-1]["texto"] == largo and fin(a) and len(env) == 2 and env[1] < env[0], f"{s(t)}, tramas {env}")
    a.modos["chat"]._emite = orig
    for q in ("INFO?", "snr?", "HEARING?", "GRID?"):
        n = len(ms(a,0)); a.manda(B, q); await hasta(lambda: len(ms(a,0)) > n and fin(b), 40)
    r = [m["texto"] for m in ms(a,0)[-4:]]; di("respuestas automáticas", r[0] == "INFO: Emisora de prueba" and r[1].startswith("SNR: ") and r[2] == "HEARING: -" and r[3] == "GRID: IN80FL", str(r))
    await cierra(c, a, b)
async def grupos():
    c, a, b, x = await red(3, modo="rapido"); a.cfg["grupos"] = b.cfg["grupos"] = "@SIERRA"
    a.manda("@sierra", "¿Quién sube hoy?"); t = await hasta(lambda: ms(b,0), 30); await asyncio.sleep(2)
    di("grupos: solo lo recibe quien está apuntado", t and ms(b,0)[0]["otro"] == "@SIERRA" and ms(b,0)[0]["autor"] == A and not ms(x,0), s(t)); await cierra(c, a, b, x)
async def ruido():
    c, a, b = await red(snr=-7)
    a.manda(B, "Con mucho ruido baja la velocidad"); t = await hasta(lambda: fin(a), 150); m = ms(a,1)[0]
    di("-7 dB: baja sola de velocidad", m["estado"] == "entregado" and len(ms(b,0)) == 1, f"{s(t)}, {m['modo']}"); await cierra(c, a, b)
async def espera():
    c, a, b = await red(modo="rapido"); c.enlaces = [[None]*2]*2
    a.manda(B, "¿Hay alguien?"); t = await hasta(lambda: ms(a,1)[0]["estado"] == "espera", 120)
    di("sin nadie: queda en espera", t, s(t)); c.enlaces = [[None, 10], [10, None]]
    a.bd.execute("update mensajes set ultimo=ultimo-60"); b.anunciate()
    t = await hasta(lambda: ms(a,1)[0]["estado"] == "entregado", 40); di("al oír al otro, lo entrega solo", t and len(ms(b,0)) == 1, s(t))
    a.bd.execute("update mensajes set estado='espera', hora=hora-80*3600"); a.bd.commit(); await asyncio.sleep(3)
    di("caduca a las 72 h", ms(a,1)[0]["estado"] == "fallo"); await cierra(c, a, b)
async def cadena():
    c, a, b, x, d = await red(4, cadena=True, modo="rapido", anuncio_min=15)
    t = await hasta(lambda: D in a.modos["chat"]._alcance() and A in d.modos["chat"]._alcance(), 200)
    di("cadena A-B-C-D: A descubre a D", t and a.modos["chat"]._alcance()[D] == (2, B), f"{s(t)}, {a.modos["chat"]._alcance()}")
    a.manda(D, "Hola D, esto va dando saltos"); t = await hasta(lambda: ms(d,0), 90)
    di("llega con dos intermediarios", t and ms(d,0)[0]["autor"] == A and ms(d,0)[0]["via"] == C and ms(d,0)[0]["saltos"] == 2, s(t))
    t = await hasta(lambda: ms(a,1)[0]["estado"] == "entregado", 120); di("vuelve el recibo hasta A", t is not None, s(t))
    await asyncio.sleep(8); di("nadie recibe copias", len(ms(d,0)) == 1 and not ms(b,0) and not ms(x,0))
    a.manda(D, "INFO?"); t = await hasta(lambda: ms(a,0), 400); di("INFO? automático a través de la red", t and ms(a,0)[0]["texto"] == "INFO: Emisora de prueba", s(t))
    x.cfg["reenvio"] = 0; a.manda(D, "¿Y si C no reenvía?"); t = await hasta(lambda: b.bd.execute("select 1 from mensajes where tipo='paso' and estado='espera'").fetchone(), 240)
    di("si C no reenvía, B lo guarda", t and ms(a,1)[-1]["estado"] == "camino", s(t)); await cierra(c, a, b, x, d)
async def main():
    await asyncio.gather(basicas(), grupos(), ruido(), espera(), cadena()); print("TODO BIEN" if todo else "HAY FALLOS"); sys.exit(not todo)
asyncio.run(main())
