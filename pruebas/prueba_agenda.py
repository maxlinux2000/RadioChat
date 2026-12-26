"""Agenda: directas, indirectas por una o varias, zonas, turnos con más de 7, notas y lo que se deduce en JS8."""
import sys, pathlib, asyncio, tempfile, time
from types import SimpleNamespace as NS
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, valida_config
N = [f"30XYZ{i}" for i in range(101, 106)]; A, B, C, D, E = N
G = ["IN80DK", "IN80FL", "IN80HM", "IN80JN", "IN80LO"]
def di(n, ok, x=""):
    print("OK  " if ok else "MAL ", n, x, flush=True); assert ok, n
def ag(e): return {c["indicativo"]: c for c in e.contactos()}
async def main():
    # A oye a B y C; las dos oyen a D; solo C oye a E
    c = CanalSimulado(10, 5); r = []
    pares = {(0, 1), (0, 2), (1, 3), (2, 3), (2, 4)}
    c.enlaces = [[10 if (min(i, j), max(i, j)) in pares else None for j in range(5)] for i in range(5)]
    for i in range(5):
        e = Estacion(tempfile.mkdtemp(), lambda d: None, c.punto(), agil=True)
        e.cfg = valida_config(dict(indicativo=N[i], localizador=G[i], anuncio_min=15, modos={"chat": {"velocidad": "rapido"}})); r.append(e)
    for e in r: await e.arranca()
    quiero = {B: (True, []), C: (True, []), D: (False, [(B, 1), (C, 1)]), E: (False, [(C, 1)])}
    t = time.time()
    while time.time() - t < 240:
        x = ag(r[0])
        if {k: (v["directa"], v["vias"]) for k, v in x.items()} == quiero and all(x[n]["localizador"] == g for n, g in zip(N[1:], G[1:])): break
        await asyncio.sleep(.2)
    x = ag(r[0]); di("red en rombo: D cuelga de B y de C", {k: (v["directa"], v["vias"]) for k, v in x.items()} == quiero, f"{time.time() - t:.0f} s")
    di("zonas de las indirectas", [x[n]["localizador"] for n in (D, E)] == G[3:], f"D a {x[D]['km']} km, E a {x[E]['km']} km")
    r[0].anota(D, "  Paco,   Vallecas "); r[0].anota("30zzz9", "sin oír")
    x = ag(r[0]); di("notas", x[D]["nota"] == "Paco, Vallecas" and not x["30ZZZ9"]["directa"] and not x["30ZZZ9"]["vias"])
    for e in r: await e.para()
    c.cierra()
    # al volver a abrir, sigue todo
    c = CanalSimulado(10, 1); e = Estacion(r[0].carpeta, lambda d: None, c.punto()); x = ag(e)
    di("aguanta un reinicio", x[D]["nota"] == "Paco, Vallecas" and x[D]["vias"] == [(B, 1), (C, 1)] and e.modos["chat"]._ruta(E) == C)
    e.bd.execute("update contactos set oido=oido-7200"); e.bd.execute("update enlaces set hora=hora-7200"); x = ag(e)
    di("pasada una hora, sin conexión pero en la agenda", len(x) == 5 and not any(v["directa"] or v["vias"] for v in x.values()))
    e.olvida(D); di("quitar", D not in ag(e))
    # un camino que da la vuelta por nosotros no cuenta
    ch = e.modos["chat"]
    for i in (B, C): e.oido(i, ch, 5)
    e.enlaza(B, [(C, 2, None), (D, 2, None)], ch, True); e.enlaza(C, [(D, 1, "IN80JN")], ch, True); x = ag(e)
    di("sin caminos de vuelta", x[C]["vias"] == [] and x[D]["vias"] == [(C, 1)])
    e.enlaza(B, [(D, 2, "JN11BJ")], ch, True); di("la zona vale según quien la oye", ag(e)[D]["localizador"] == "IN80JN")
    # más de 7: se turnan
    for i in range(18): e.oido(f"30AAA{i}", ch, i, zona="IN80DK")
    dichas, zonas, tandas = set(), [], 0
    while len(dichas) < 21 and tandas < 9:
        l, completa = ch._para_contar(); tandas += 1; dichas |= {i for i, _, _ in l}; zonas.append(sum(z is not None for *_, z in l)); assert len(l) == 7 and not completa
    di("21 estaciones en 3 anuncios", tandas == 3, f"zonas por anuncio {zonas}")
    e.oido("30NUEVA1", ch, 0); di("la nueva sale en el siguiente", "30NUEVA1" in [i for i, *_ in ch._para_contar()[0]])
    ch.dura_anuncio = 7.3; di("con 22 vecinas espacia los anuncios", 1400 < ch.periodo_anuncio() < 1700, f"{ch.periodo_anuncio() / 60:.0f} min")
    # JS8Call: se aprende escuchando a los demás
    js = e.modos["js8"]; m = lambda de, a, orden, texto="", num=None: js._mensaje(dict(de=de, a=a, orden=orden, texto=texto, num=num, zona=None, latido=False, cq=None, entero=True, t=NS(snr=3, desvio=0, modo=NS(clave="js8normal"))))
    m("30JSA1", "30JSB2", " HEARTBEAT SNR", num=-5); m("30JSA1", "30QQQ1", " ", "HEARING 30JSC3 30JSD4"); m("30JSA1", "30QQQ1", " ", "GRID IN80FL"); x = ag(e)
    di("JS8Call: quién oye a quién sin transmitir nada", all(x[i]["vias"] == [("30JSA1", 1)] for i in ("30JSB2", "30JSC3", "30JSD4")) and x["30JSA1"]["localizador"] == "IN80FL")
    di("JS8Call: propone primero a quien la oye", js.vias("30JSB2")[0] == ("buzon:30JSA1", "Dejarlo en el buzón de 30JSA1, que la oye"))
    e.bd.close(); c.cierra(); print("TODO BIEN")
asyncio.run(main())
