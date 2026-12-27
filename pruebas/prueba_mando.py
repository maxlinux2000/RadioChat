"""Mando a distancia, sin radios y en tiempo real: por walkie con repetidor en medio y por CB, con intentos de engañarlo (unos 4 minutos)."""
import sys, pathlib, asyncio, json, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo import mando as M
from nucleo.audio import CanalSimulado
from nucleo.estacion import Estacion, valida_config
MAL, K = [], "ABCDEFGH23456789"
def ok(que, bien, *extra):
    print("OK  " if bien else "MAL ", que, *extra, flush=True); MAL.append(que) if not bien else None
async def hasta(f, s):
    t = time.time()
    while time.time() - t < s:
        r = f()
        if r: return r
        await asyncio.sleep(.1)
def msj(e, q="1=1"): return [dict(f) for f in e.bd.execute(f"select * from mensajes where {q} order by n")]
def hay(e, trozo): return msj(e, f"mio=0 and auto=1 and texto like 'MANDO {trozo} %'")
async def nueva(punto, n, red, **k):
    e = Estacion(tempfile.mkdtemp(), lambda d: None, punto); e.cfg = valida_config(dict(indicativo=n, red=red, anuncio_min=0, localizador="IN80DK", simulado=1, previo_ms=600 if red == "rattlegram" else 100, **k)); await e.arranca(); return e
async def main():
    ok("firma igual que en Android", M.firma(K, "O", "30A1", "30RPT1", "RPT OFF 8H", 1_800_000_000) == "MANDO RPT OFF 8H TRO8W0 6SFKHHME")
    ok("clave", M.limpia_clave("abcd-efgh 2345-6789") == K and M.limpia_clave("ABCD") is None and M.limpia_clave("ABCDEFGH2345678O") is None and M.limpia_clave(M.nueva_clave()))
    # walkies: A y B solo oyen a R
    c = CanalSimulado(20, vox=1.2); r = await nueva(c.punto(), "30RPT1", "rattlegram", mando=K, modos={"rattlegram": dict(repetidor=1)}); a = await nueva(c.punto(), "30A1", "rattlegram"); b = await nueva(c.punto(), "30B1", "rattlegram"); c.enlaces[1][2] = c.enlaces[2][1] = None
    await asyncio.sleep(1)
    for x in (r, a, b): x.anunciate(); await asyncio.sleep(4)
    try: a.mando.ordena("30RPT1", "ESTADO"); no = False
    except ValueError: no = True
    ok("sin clave no se puede mandar", no); a.mando.llave("30rpt1", "abcd-efgh-2345-6789")
    a.mando.ordena("30RPT1", "ESTADO"); ok("estado", await hasta(lambda: hay(a, "OK RPT ON"), 40)); await asyncio.sleep(5)
    a.mando.ordena("30RPT1", "RPT OFF 8H"); ok("apagar 8 horas", await hasta(lambda: hay(a, "OK RPT OFF 8H"), 40)); ok("parado hasta entonces", 7.9 < (r.cfg["parado"] - time.time()) / 3600 < 8.1); await asyncio.sleep(5)
    b.manda("TODOS", "nadie me repite"); await asyncio.sleep(12); ok("apagado: no repite", msj(r, "texto='nadie me repite'") and not msj(a, "texto='nadie me repite'"))
    v = msj(a, "mio=1 and texto like '%RPT OFF%'")[-1]["texto"]; ok("repetida, la orden no vale", r.mando.recibe("30A1", v, r.modos["rattlegram"])[1] is None and r.mando.recibe("30A1", M.firma(K, "O", "30A1", "30RPT1", "RPT ON", 1_700_000_000), r.modos["rattlegram"])[1].startswith("MANDO NO VIEJA") and r.mando.parado)
    n = int(time.time()) + 50
    ok("ni con otra clave, otro nombre u otra estación", not any(r.mando.recibe(q, M.firma(k, "O", "30A1", p, "RPT ON", n), r.modos["rattlegram"])[0] for q, k, p in (("30A1", "B" * 16, "30RPT1"), ("30B1", K, "30RPT1"), ("30A1", K, "30OTR1"))))
    a.mando.ordena("30RPT1", "RPT ON"); ok("encender", await hasta(lambda: len(hay(a, "OK RPT ON")) == 2, 60)); await asyncio.sleep(20)
    await hasta(lambda: not any(msj(x, "estado in ('cola','enviando','espera')") for x in (r, a, b)), 60); await asyncio.sleep(4)
    b.manda("TODOS", "ahora sí"); m = await hasta(lambda: msj(a, "texto='ahora sí'"), 40); ok("encendido: repite", m, "" if m else [(x.yo, x.mando.parado, msj(x)[-3:]) for x in (r, a, b)])
    r.mando._pon(parado=time.time() + 1); await asyncio.sleep(2); ok("la parada por horas acaba sola", r.cfg["parado"] == 0 and r.mando.repite())
    a.mando.ordena("30RPT1", "BRG ON"); ok("sin segunda radio no hay puente", await hasta(lambda: hay(a, "NO ORDEN"), 40))
    ok("se guarda en el disco", (json.loads((r.carpeta / "config.json").read_text("utf8"))["mando_n"]) == a.cfg["llaves"]["30RPT1"]["n"]); t = json.dumps(a.todo()); ok("la clave ajena no sale hacia la página", K not in t.replace(f'"mando": "{K}"', "") and a.todo()["mando"]["llaves"] == ["30RPT1"])
    await a.cambia_config(dict(info="x", mando="", llaves={})); ok("el formulario no borra las claves", "30RPT1" in a.cfg["llaves"])
    n = a.guarda(otro="30NADIE1", mio=1, texto=M.firma(K, "O", "30A1", "30NADIE1", "RPT ON", 5), hora=time.time() - 700, estado="cola", autor="30A1", red="rattlegram", ident=1); await asyncio.sleep(3); ok("una orden atrasada no se manda", msj(a, f"n={n}")[0]["estado"] == "fallo")
    for x in (r, a, b): await x.para()
    c.cierra()
    # CB, con el modo RadioChat y otra estación en medio
    c = CanalSimulado(12); r = await nueva(c.punto(), "30RPT1", "chat", mando=K); a = await nueva(c.punto(), "30A1", "chat"); await asyncio.sleep(1)
    for x in (r, a): x.anunciate(); await asyncio.sleep(6)
    a.mando.llave("30RPT1", K); a.mando.ordena("30RPT1", "RPT OFF"); ok("por CB: apagar", await hasta(lambda: hay(a, "OK RPT OFF"), 90)); ok("deja de reenviar", not r.reenvia and r.cfg["parado"] == -1)
    a.mando.ordena("30RPT1", "RPT ON"); ok("por CB: encender", await hasta(lambda: hay(a, "OK RPT ON"), 90) and r.reenvia)
    for x in (r, a): await x.para()
    c.cierra()
asyncio.run(main()); print("FALLAN: " + ", ".join(MAL) if MAL else "TODO BIEN"); sys.exit(bool(MAL))
