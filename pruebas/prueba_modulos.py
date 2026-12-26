"""Un modo nuevo se añade dejando su carpeta en modos/, y uno roto no estorba."""
import sys, pathlib, asyncio, tempfile, shutil, time, json
RAIZ = pathlib.Path(__file__).resolve().parent.parent
T = pathlib.Path(tempfile.mkdtemp()); shutil.copytree(RAIZ, T / "p", ignore=shutil.ignore_patterns("entorno", "datos")); sys.path.insert(0, str(T / "p"))
doc = (RAIZ / "modos" / "LEEME.md").read_text("utf8"); ejemplo = doc.split("```python\n")[1].split("```")[0]
for n, t in (("pitido", ejemplo), ("roto", "import esto_no_existe\n")):
    (T / "p/modos" / n).mkdir(); (T / "p/modos" / n / "__init__.py").write_text(t, "utf8")
import logging; logging.disable(logging.CRITICAL)
from nucleo.audio import CanalSimulado
from nucleo.estacion import MODOS, Estacion, valida_config
print("modos:", [m.nombre for m in MODOS]); assert [m.clave for m in MODOS] == ["chat", "js8", "rattlegram", "pitido"]
async def main():
    c = CanalSimulado(10, 2); E = []
    for n in ("30XYZ101", "30XYZ102"):
        e = Estacion(tempfile.mkdtemp(), lambda d: None, c.punto()); e.cfg = valida_config(dict(indicativo=n, red="pitido")); E.append(e); await e.arranca()
    a, b = E; await asyncio.sleep(1); json.dumps(a.todo()); assert a.todo()["modos"][-1]["ajustes"][0]["clave"] == "tono"
    a.manda("TODOS", "hola"); t = time.time(); q = "select texto from mensajes where mio=0"
    while time.time() - t < 15 and not b.bd.execute(q).fetchone(): await asyncio.sleep(.1)
    r = b.bd.execute(q).fetchone(); print("recibido:", r and r[0]); assert r and r[0] == "¡Pitido!"
    # configuración de la versión anterior (JS8Chat)
    d = valida_config(dict(indicativo="30XYZ1", modo="robusto", js8_modo="js8rapido", js8_msg=0, js8_hz=1700, red="js8")); assert d["modos"]["chat"]["velocidad"] == "robusto" and d["modos"]["js8"]["velocidad"] == "js8rapido" and d["modos"]["js8"]["confirma"] == 0 and d["red"] == "js8"
    for e in E: await e.para()
    c.cierra(); print("TODO BIEN")
asyncio.run(main())
shutil.rmtree(T)
