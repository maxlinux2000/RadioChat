"""Mensajes largos, notas, copia de seguridad, carpetas de datos, procesos colgados y versiones viejas. Unos 4 minutos. Los procesos, solo en Linux."""
import sys, pathlib, asyncio, io, json, os, shutil, signal, socket, sqlite3, subprocess, tempfile, time, zipfile
RAIZ = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(RAIZ))
import nucleo
from nucleo import carpetas, copia, partes, procesos, viejas
from nucleo.audio import CanalSimulado
from nucleo.comun import NOTAS, VERSION
from nucleo.estacion import Estacion, valida_config
MAL, K, K2 = [], "ABCDEFGH23456789", "ZZZZEFGH23456789"
def ok(que, bien, *x):
    print("OK  " if bien else "MAL ", que, *x, flush=True); MAL.append(que) if not bien else None
async def hasta(f, s):
    t = time.time()
    while time.time() - t < s:
        r = f()
        if r: return r
        await asyncio.sleep(.1)
def msj(e, q="1=1"): return [dict(f) for f in e.bd.execute(f"select * from mensajes where tipo='msg' and {q} order by n")]
def junta(v): return "".join((m[4] if i else "") + m[5] for i, m in enumerate(sorted((m for m in map(partes.RE_PARTE.match, v) if m), key=lambda m: m[1])))
async def nueva(punto, n, red, **k):
    e = Estacion(tempfile.mkdtemp(), lambda d: None, punto); e.cfg = valida_config(dict(indicativo=n, red=red, anuncio_min=0, localizador="IN80DK", simulado=1, previo_ms=600 if red == "rattlegram" else 100, **k)); await e.arranca(); return e
T = ("Aquí va un mensaje largo que no cabe en uno solo, con acentos, y tiene que llegar entero aunque vaya en partes. " * 3).strip()
async def largos():
    for x in (T, "https://ejemplo.org/" + "a1b2c3" * 50, "ñ" * 400, "uno\ndos " * 40):
        v = partes.trocea(x.strip()); ok("partir y juntar", junta([p.strip() for p in v]) == x.strip() and max(len(p.encode()) for p in v) <= 117, len(v))
    ok("demasiado largo", partes.trocea("x" * 2000) is None)
    if shutil.which("node"):
        js = "const P=require('vm').runInNewContext(require('fs').readFileSync('web/partes.js','utf8').replace('const Partes=','globalThis.Partes=')+';Partes',{TextEncoder,Date,Math});const d=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify([d.t.map(t=>P.cuenta(t)),P.junta(d.ms).map(m=>[m.texto,m.partes&&m.partes.faltan.length,m.estado])]))"
        v = partes.trocea(T, "K7"); h = time.time(); m = [dict(n=i, mio=0, autor="30A1", otro="TODOS", hora=h, estado="recibido", texto=p) for i, p in enumerate(v)]
        r = json.loads(subprocess.run(["node", "-e", js], cwd=RAIZ, capture_output=True, text=True, input=json.dumps(dict(t=[T, "corto", "x" * 2000, "ñ" * 400], ms=[m[2], m[0], m[0], *m[3:], *[{**x, "autor": "30B1", "hora": h + 9} for x in m]]))).stdout)
        ok("en la página: las mismas partes", r[0] == [len(v), 1, 0, len(partes.trocea("ñ" * 400))], r[0]); ok("junta, desordenadas y con un hueco", len(r[1]) == 2 and r[1][0][1] == 1 and "[…]" in r[1][0][0] and r[1][1][0] == T, r[1][0])
    for red in ("rattlegram", "chat", "js8"):
        c = CanalSimulado(20, **({"vox": 1.2} if red == "rattlegram" else {})); a = await nueva(c.punto(), "30A1", red); b = await nueva(c.punto(), "30B1", red); await asyncio.sleep(1)
        t = T if red != "js8" else ("ESTO ES UN MENSAJE LARGO EN PARTES POR JS8CALL PARA VER SI LLEGA ENTERO Y SE LEE " * 2)[:150].strip()
        if red == "js8": print("     js8:", a.duracion("30B1", t)); ok("js8: se puede escribir", all(a.modos["js8"].prepara("30B1", p) for p in partes.trocea(t))); [await x.para() for x in (a, b)]; c.cierra(); continue
        a.manda("30B1", t); ok(f"{red}: largo", await hasta(lambda: junta([m["texto"] for m in msj(b, "mio=0")]) == t, 200) and await hasta(lambda: all(m["estado"] == "entregado" for m in msj(a, "mio=1")), 60), [m["estado"] for m in msj(a, "mio=1")], a.duracion("30B1", t))
        await asyncio.sleep(4); a.manda("TODOS", t); v = lambda: [m for m in msj(b, "otro='TODOS'")]; await hasta(lambda: len(v()) >= 3, 120); await hasta(lambda: not msj(a, "estado in ('cola','enviando')"), 60); q = v()[1]; m = partes.RE_PARTE.match(q["texto"]); b.bd.execute("delete from mensajes where n=?", (q["n"],)); b.bd.execute("delete from vistos"); b.bd.commit(); await asyncio.sleep(35 if red == "rattlegram" else 4)
        b.manda("30A1", f"PARTE? {m[3]} {m[1]}"); ok(f"{red}: pedir la que falta", await hasta(lambda: junta([x["texto"] for x in v()]) == t, 90))
        n = len(msj(a)); a.apunta("una nota " * 300); await asyncio.sleep(3); f = msj(a, f"otro='{NOTAS}'"); ok("nota: guardada y sin transmitir", len(f) == 1 and f[0]["estado"] == "nota" and len(msj(a)) == n + 1); a.reintenta(f[0]["n"]); ok("ni a la fuerza", msj(a, f"otro='{NOTAS}'")[0]["estado"] == "nota")
        for x in (a, b): await x.para()
        c.cierra()
async def copias():
    c = CanalSimulado(20); a = await nueva(c.punto(), "30A1", "chat", mando=K, mando_n=500, llaves={"30R1": dict(clave=K2, n=900)}, info="yo"); b = await nueva(c.punto(), "30B1", "chat", llaves={"30R1": dict(clave=K, n=2000)})
    a.pon_fondo("propio", b"\xff\xd8\xff123"); a.apunta("nota"); a.anota("30Z1", "el vecino"); h = time.time()
    for i, s in enumerate(("entregado", "espera", "recibido")): a.guarda(otro="30Z1", mio=int(s != "recibido"), texto=f"m{i} «ñ»", hora=h - 999 + i, estado=s, autor="30A1", red="chat")
    b.guarda(otro="30Z1", mio=0, texto="mía", hora=h - 5000, estado="recibido", autor="30Z1", red="chat"); z = copia.exporta(a)
    n = await b.importa(z); f = [m["texto"] for m in msj(b)]; ok("recuperar", n == 4 and f == ["mía", "m0 «ñ»", "m1 «ñ»", "m2 «ñ»", "nota"], n, f); ok("lo pendiente, cancelado", msj(b, "texto like 'm1%'")[0]["estado"] == "cancelado")
    ok("ajustes, fondo, agenda y claves", b.yo == "30A1" and b.cfg["info"] == "yo" and b.cfg["mando"] == K and b.cfg["llaves"]["30R1"] == dict(clave=K2, n=2000) and (b.carpeta / "fondo.img").exists() and any(x["indicativo"] == "30Z1" and x["nota"] == "el vecino" for x in b.contactos()), b.cfg["llaves"])
    ok("dos veces no duplica", await b.importa(z) == 0 and len(msj(b)) == 5); mal = 0
    s = io.BytesIO(); zipfile.ZipFile(s, "w").close()
    for x in (b"nada", s.getvalue(), z[:-40]):
        try: await b.importa(x)
        except ValueError: mal += 1
    ok("otros archivos, no", mal == 3 and len(msj(b)) == 5)
    if os.name == "posix": ok("ajustes solo para su dueño", (b.ajustes / "config.json").stat().st_mode & 0o777 == 0o600)
    for x in (a, b): await x.para()
    c.cierra()
def mudanza():
    d = pathlib.Path(tempfile.mkdtemp()); c = carpetas.Carpetas(d / "share/radiochat", d / "config/radiochat", d / "state/radiochat"); c.datos.mkdir(parents=True); sqlite3.connect(c.datos / "radiochat.db").close(); (c.datos / "radiochat.db").write_bytes(b"") ; (c.datos / "config.json").write_text('{"a":1}'); (c.datos / "cuelgue.txt").write_text("x"); carpetas.muda(c)
    ok("Linux: ajustes y registro a su sitio", (c.ajustes / "config.json").read_text() == '{"a":1}' and not (c.datos / "config.json").exists() and (c.registro / "cuelgue.txt").exists() and (c.datos / "radiochat.db").exists()); (c.datos / "config.json").write_text('{"a":2}'); carpetas.muda(c); ok("no pisa los de ahora", (c.ajustes / "config.json").read_text() == '{"a":1}')
    # Windows portable, de mentira
    v = d / "RadioChat-0.17.0-windows-x64-portable/RadioChat/datos"; (v / "relieve").mkdir(parents=True); b = sqlite3.connect(v / "radiochat.db"); b.execute("create table t(x)"); b.execute("insert into t values(7)"); b.commit(); b.close(); (v / "config.json").write_text("{}"); (v / "relieve/N40W004.hgt").write_text("r")
    w = carpetas.Carpetas(d / "Local/RadioChat", d / "Roaming/RadioChat"); g = (carpetas.WINDOWS, carpetas._anteriores); carpetas._anteriores = lambda c: [v] if carpetas._base(v) else []
    r = carpetas._copia; carpetas._copia = lambda a, b: (r(a, b.with_name("x")), (_ for _ in ()).throw(OSError("corte")))[1]
    x = carpetas.muda(w); ok("mudanza cortada: lo viejo sigue", x is None and (v / "radiochat.db").exists()); shutil.rmtree(w.datos, ignore_errors=True); carpetas._copia = r; x = carpetas.muda(w)
    ok("mudanza desde «datos»", x == v and sqlite3.connect(w.datos / "radiochat.db").execute("select x from t").fetchone() == (7,) and (w.datos / "relieve/N40W004.hgt").exists() and (w.ajustes / "config.json").exists() and not v.exists() and (v.parent / "datos-trasladados/radiochat.db").exists()); carpetas._anteriores = g[1]
def procesillos():
    if not sys.platform.startswith("linux"): return
    d = pathlib.Path(tempfile.mkdtemp()); P = 8791; ent = {**os.environ, "HOME": str(d), "XDG_DATA_HOME": "", "XDG_CONFIG_HOME": "", "XDG_STATE_HOME": "", "RADIOCHAT_SIN_VENTANAS": "1"}
    lanza = lambda *x: subprocess.Popen([sys.executable, "radiochat.py", "--dev", "2", "--sin-navegador", "--puerto", str(P), *x], cwd=RAIZ, env=ent, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    import radiochat as R; U = f"http://127.0.0.1:{P}/version"
    def espera(pid=None, s=40):
        t = time.time()
        while time.time() - t < s:
            q = R._quien_hay(U, 1); f = d / ".local/state/radiochat/radiochat.pid"
            if isinstance(q, dict) and f.exists() and (pid is None or json.loads(f.read_text())["pid"] == pid): return True
            time.sleep(.3)
    a = lanza(); ok("arranca con las carpetas nuevas", espera(a.pid) and (d / ".local/share/radiochat").is_dir() and (d / ".config/radiochat").is_dir()); ok("se llama radiochat", pathlib.Path(f"/proc/{a.pid}/comm").read_text().strip() == "radiochat")
    b = lanza(); ok("la misma versión no abre dos veces", b.wait(30) == 0 and a.poll() is None and "RadioChat:" in b.stdout.read())
    os.kill(a.pid, signal.SIGSTOP); t = time.time(); b = lanza(); r = espera(b.pid); ok("a uno colgado lo cierra y ocupa su sitio", r and a.wait(5) is not None, f"{time.time() - t:.0f} s")
    b.terminate(); b.wait(15); ok("al salir borra su apunte", not (d / ".local/state/radiochat/radiochat.pid").exists())
    s = socket.create_server(("127.0.0.1", P)); ok("a otro programa que no contesta no lo toca", R._quien_hay(U, 1) is R.COLGADO and not procesos.mata(P, d / "nada")); s.close()
def antiguas():
    if not sys.platform.startswith("linux"): return
    d = pathlib.Path(tempfile.mkdtemp()); os.environ["XDG_DATA_HOME"] = str(d / "share"); os.environ["PATH"], camino = str(d), os.environ["PATH"]; (d / "sh").symlink_to("/bin/sh")
    def imagen(n, nombre="RadioChat"): (d / n).write_bytes(b"\x7fELF\2\1\1\0AI\x02" + b"\0" * 50 + b"hsqs"); (d / n).chmod(0o755)
    for n in (f"RadioChat-{VERSION}-linux-x86_64.AppImage", "RadioChat-0.10.2-linux-x86_64.AppImage", "RadioChat-0.9.0-linux-x86_64.AppImage", "RadioChat-99.0.0-linux-x86_64.AppImage", "Otro-0.1.0-linux-x86_64.AppImage"): imagen(n)
    (d / "RadioChat-0.1.0-linux-x86_64.AppImage").write_text("no soy un programa"); os.environ["APPIMAGE"] = str(d / f"RadioChat-{VERSION}-linux-x86_64.AppImage")
    v = viejas.busca(); ok("encuentra solo las anteriores", [x["version"] for x in v] == ["0.9.0", "0.10.2"], [x["nombre"] for x in v]); es = viejas._es_radiochat; viejas._es_radiochat = lambda p: "0.9.0" in p.name
    n, mal = viejas.quita([x["ruta"] for x in v] + [str(d / "Otro-0.1.0-linux-x86_64.AppImage"), str(d / "RadioChat-99.0.0-linux-x86_64.AppImage")]); viejas._es_radiochat = es
    ok("a la papelera solo la que lo es", n == 1 and mal == ["RadioChat-0.10.2-linux-x86_64.AppImage"] and (d / "share/Trash/files/RadioChat-0.9.0-linux-x86_64.AppImage").exists() and "Path=" in (d / "share/Trash/info/RadioChat-0.9.0-linux-x86_64.AppImage.trashinfo").read_text() and (d / "Otro-0.1.0-linux-x86_64.AppImage").exists(), n, mal); os.environ["PATH"] = camino; del os.environ["APPIMAGE"]
antiguas(); mudanza(); procesillos(); asyncio.run(copias()); asyncio.run(largos())
print("FALLAN: " + ", ".join(MAL) if MAL else "TODO BIEN"); sys.exit(bool(MAL))
