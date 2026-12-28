"""Avisos del tiempo por radio. Con la ruta del código de mcp-meteo como argumento, prueba también con el servidor de verdad (sin Internet)."""
import sys, pathlib, asyncio, json, tempfile, time, shutil, os, subprocess
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from datetime import datetime, timedelta, timezone
from nucleo import meteo as W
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
CET = timezone(timedelta(hours=1)); AHORA = datetime(2026, 12, 28, 0, 20, tzinfo=CET)
# de mar, como las zonas costeras: la playa de Roses (3.17 E) queda fuera por poco
AMPURDAN = [[3.19, 41.7], [3.5, 41.7], [3.5, 42.42], [3.19, 42.42], [3.19, 41.7]]
MENORCA = [[3.7, 39.7], [4.5, 39.7], [4.5, 40.2], [3.7, 40.2], [3.7, 39.7]]
def f(nivel, fen, zona, anillo, ini, fin, **k):
    return dict(type="Feature", properties=dict(level=nivel, phenomenon=fen, area=zona, zone=zona, coastal=fen == "CO", onset=ini.isoformat(), expires=fin.isoformat(), **k), geometry=dict(type="MultiPolygon", coordinates=[[anillo]]))
def h(d, hh, mm=0): return datetime(2026, 12, d, hh, mm, tzinfo=CET)
def capa(*fs, dato=AHORA - timedelta(minutes=5), **k):
    return {**dict(checked=dato.isoformat(), max_age_min=60, coverage=[[-1.8, 40.5, 3.1, 42.35], [1.1, 38.6, 4.4, 40.1], [-6.1, 37.4, -0.9, 42.5]], features=list(fs)), **k}
C1, C2 = f("naranja", "CO", "Costa - Ampurdán", AMPURDAN, h(27, 0), h(28, 8, 59)), f("amarillo", "CO", "Costa - Menorca", MENORCA, h(27, 0), h(28, 19, 59))
def di(c, z):
    try: return W.frase(*W.busca(c, z, AHORA), AHORA)
    except W.NoSeSabe as x: return W.no_se_sabe(x)
def puras():
    c = capa(C1, C2); s, o, n, e = W.caja("JN12OG00AA"); ok("casillas de 10", 0 < n - s < .0003 and abs(s - 42.25) < 1e-6 and abs(o - 3.1666667) < 1e-4)
    for z, t in (("JN12OG", "NARANJA costeros, Costa-Ampurdán, hasta 08:59."), ("JN12OG03AA", "NARANJA costeros"), ("JM29BW", "AMARILLO costeros, Costa-Menorca, hasta 19:59."), ("IN80DK", "sin avisos oficiales"), ("JN12MH", "sin avisos")):
        r = di(c, z); ok(z, t in r and "AEMET 2" in r and len(r.encode()) <= W.OCTETOS, r)
    ok("dato viejo: no tranquiliza", "NO SE SABE" in di(capa(dato=AHORA - timedelta(hours=2)), "IN80DK"), di(capa(dato=AHORA - timedelta(hours=2)), "IN80DK"))
    ok("dato viejo con aviso: avisa", "NARANJA" in di(capa(C1, dato=AHORA - timedelta(hours=2)), "JN12OG"))
    ok("fuera de España o sin cobertura", all("NO SE SABE" in x for x in (di(c, "JN03AA"), di(capa(coverage=None), "IN80DK"), di({}, "IN80DK"))), di(c, "JN03AA"))
    ok("aviso que no se entiende", "NO SE SABE" in di(capa(dict(type="Feature", properties={}, geometry={})), "IN80DK"))
    ok("caducado", "sin avisos" in di(capa(f("rojo", "PR", "Madrid", [[-5, 40], [-3, 40], [-3, 41], [-5, 41], [-5, 40]], h(27, 0), h(28, 0))), "IN80DK"))
    q = [[-5, 40], [-3, 40], [-3, 41], [-5, 41], [-5, 40]]; larga = "Área Metropolitana y Corredor del Henares con un nombre larguísimo de verdad"
    v = di(capa(*(f(n, x, larga, q, h(28, a), h(28, a + 6)) for n, x, a in (("amarillo", "VI", 3), ("rojo", "TO", 6), ("naranja", "PR", 9), ("amarillo", "NE", 12), ("amarillo", "BT", 14)))), "IN80DK")
    ok("varios: el peor primero y cabe", v.startswith("METEO: ROJO tormentas") and "+" in v and "06:00-12:00" in v and len(v.encode()) <= W.OCTETOS, len(v.encode()), v)
class Falso:
    def __init__(self): self.c = None
    async def capa(self):
        if isinstance(self.c, Exception): raise self.c
        return self.c
async def nueva(punto, n, red, loc, **k):
    e = Estacion(tempfile.mkdtemp(), lambda d: None, punto); e.cfg = valida_config(dict(indicativo=n, red=red, anuncio_min=0, localizador=loc, simulado=1, previo_ms=600 if red == "rattlegram" else 100, **k)); await e.arranca(); return e
def msj(e, q="1=1"): return [dict(x) for x in e.bd.execute(f"select * from mensajes where {q} order by n")]
async def por_radio(servidor, red, vox):
    c = CanalSimulado(20, **({"vox": vox} if vox else {})); r = await nueva(c.punto(), "30ORD1", red, "JN12OG", meteo=1); a = await nueva(c.punto(), "30A1", red, "IN80DK"); r.meteo.servidor = servidor
    await asyncio.sleep(1); a.manda("30ORD1", "METEO? JN12OG03AA"); m = await hasta(lambda: msj(a, "mio=0 and texto like 'METEO: NARANJA%'"), 90)
    ok(f"{red}: preguntar y contestar", m and "Ampurd" in m[0]["texto"], m and m[0]["texto"]); await asyncio.sleep(6)
    if isinstance(servidor, Falso):
        a.manda("30ORD1", "METEO?"); m = await hasta(lambda: msj(a, "mio=0 and texto like 'METEO: falta%'"), 90); ok(f"{red}: sin posición la pide", m); await asyncio.sleep(6)
        servidor.c = W.NoSeSabe("sin datos de AEMET"); a.manda("30ORD1", "METEO? IN80DK"); m = await hasta(lambda: msj(a, "mio=0 and texto like 'METEO: NO SE SABE%'"), 90); ok(f"{red}: sin datos lo dice", m, m and m[0]["texto"]); await asyncio.sleep(6)
        t = lambda: [x["texto"] for x in msj(r, "mio=1 and otro='TODOS'")]; v = r.meteo; hoy = datetime.now(timezone.utc); viva = lambda **k: f("naranja", "CO", "Costa - Ampurdán", AMPURDAN, hoy - timedelta(hours=1), hoy + timedelta(hours=5), **k)
        servidor.c = capa(dato=hoy, coverage=[[3, 42, 3.4, 42.5]]); await v.repasa(0); ok("vigila: sin avisos, callado", not t())
        x = viva(); servidor.c["features"] = [x]; await v.repasa(60); ok("aparece: avisa", len(t()) == 1, t()); await v.repasa(120); ok("no repite antes de la hora", len(t()) == 1); await v.repasa(60 + 3600); ok("repite a la hora", len(t()) == 2)
        x["properties"]["level"] = "rojo"; await v.repasa(3700); ok("empeora: avisa ya", len(t()) == 3 and "ROJO" in t()[-1])
        servidor.c["features"] = []; servidor.c["checked"] = (hoy - timedelta(hours=3)).isoformat()
        try: await v.repasa(3800); no = False
        except W.NoSeSabe: no = True
        ok("sin datos frescos no da el fin", no and len(t()) == 3); servidor.c["checked"] = hoy.isoformat(); await v.repasa(3900); await v.repasa(9999); ok("fin del aviso, una vez", len(t()) == 4 and "FIN DEL AVISO" in t()[-1] and len(t()[-1].encode()) <= W.OCTETOS, t()[-1:])
        m = await hasta(lambda: msj(a, "mio=0 and otro='TODOS' and texto like '%FIN DEL AVISO%'"), 120); ok(f"{red}: el aviso a todos llega", m)
    for x in (r, a): await x.para()
    c.cierra()
async def de_verdad(origen):
    ia = pathlib.Path(tempfile.mkdtemp()); d = ia / "MCP" / "meteo"; shutil.copytree(origen, d, ignore=shutil.ignore_patterns(".git")); (d / ".venv/bin").mkdir(parents=True); (d / ".venv/bin/python").symlink_to(sys.executable); (d / "data").mkdir(exist_ok=True)
    sys.path.insert(0, str(d / "src")); import avisos as A
    hoy = datetime.now(timezone.utc); x = f("naranja", "CO", "Costa - Ampurdán", AMPURDAN, hoy - timedelta(hours=1), hoy + timedelta(hours=5)); p = x["properties"]
    al = dict(id="1", zone="691703C", level="naranja", phenomenon="CO", onset=p["onset"], expires=p["expires"], sent=hoy.isoformat(), effective=hoy.isoformat(), probability="40%-70%", coastal=True, references=[], msg_type="Alert", text={"es": dict(area=p["area"], headline="", parameter="", instruction="")}, polygons=[AMPURDAN])
    (d / "data/avisos.geojson").write_text(json.dumps(A.to_geojson([al], hoy.isoformat(), 60, A.COVERAGE_AE))); (d / "data/state.json").write_text(json.dumps(dict(updated=hoy.isoformat(), last_attempt=hoy.isoformat())))
    s = W.Servidor(); os.environ["IA_DIR"] = str(ia); ok("usa $IA_DIR", s.carpeta == d); c = await s.capa(20); ok("lo arranca si no está en marcha", len(c["features"]) == 1 and s.proceso.poll() is None)
    await por_radio(s, "rattlegram", 1.2); pid = s.proceso; s.para(); ok("para el que arrancó", pid.poll() is not None and s._capa() is None)
    otro = subprocess.Popen(["sh", str(d / "start-mcp-meteo.sh")], stdout=subprocess.DEVNULL); await asyncio.sleep(2); s = W.Servidor(); ok("si ya está en marcha lo usa", (await s.capa(20))["features"] and s.proceso is None); s.para(); ok("y no lo para", otro.poll() is None); otro.terminate(); otro.wait()
    (d / "data/state.json").write_text(json.dumps(dict(updated=(hoy - timedelta(hours=5)).isoformat(), last_attempt=(hoy - timedelta(hours=5)).isoformat()))); g = json.loads((d / "data/avisos.geojson").read_text()); g["features"] = []; (d / "data/avisos.geojson").write_text(json.dumps(g))
    v = W.Meteo(None, s); s.capa = lambda f=s.capa: f(6); os.environ["HTTPS_PROXY"] = "http://127.0.0.1:9"; t = await v.consulta("IN80DK"); ok("sin Internet y con datos viejos", "NO SE SABE" in t, t); s.para()
    j = json.loads((d / "mcp.json").read_text()); j["enabled"] = False; (d / "mcp.json").write_text(json.dumps(j)); t = await v.consulta("IN80DK"); ok("desactivado en KASAII: no se arranca", "desactivado" in t and s.proceso is None, t)
async def main():
    puras(); s = W.Servidor(tempfile.mkdtemp()); t = await W.Meteo(None, s).consulta("IN80DK"); ok("sin instalar", "no está instalado" in t, t)
    for red, vox in (("rattlegram", 1.2), ("chat", None)):
        z = Falso(); hoy = datetime.now(timezone.utc); z.c = capa(f("naranja", "CO", "Costa - Ampurdán", AMPURDAN, hoy - timedelta(hours=1), hoy + timedelta(hours=5)), dato=hoy, coverage=[[3, 42, 3.4, 42.5]])
        await por_radio(z, red, vox)
    if len(sys.argv) > 1: await de_verdad(sys.argv[1])
asyncio.run(main()); print("FALLAN: " + ", ".join(MAL) if MAL else "TODO BIEN"); sys.exit(bool(MAL))
