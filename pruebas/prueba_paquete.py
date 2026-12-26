"""Prueba un RadioChat ya empaquetado (o el código): python pruebas/prueba_paquete.py ORDEN...

Arranca dos estaciones simuladas, pide la página en cada idioma, manda un mensaje de una a otra y lo cierra
con el botón Salir. Solo usa la biblioteca estándar y aiohttp.
"""
import asyncio, json, os, subprocess, sys, tempfile, time
import aiohttp
ORDEN = sys.argv[1:] or [sys.executable, "radiochat.py"]
sys.stdout.reconfigure(encoding="utf8")
P = 8765; U = f"http://127.0.0.1:{P}"
ENT = {**os.environ, "RADIOCHAT_SIN_VENTANAS": "1"}
def di(n, ok, x=""):
    print("OK  " if ok else "MAL ", n, x, flush=True); assert ok, n
async def main():
    r = subprocess.run([*ORDEN, "--comprueba"], env=ENT, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=120)
    di("piezas completas, con PortAudio", r.returncode == 0, (r.stdout + r.stderr).strip()[-300:])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        t = time.time(); arranque = [*ORDEN, "--dev", "2", "--sin-navegador", "--puerto", str(P), "--datos", d]
        p = subprocess.Popen(arranque, env=ENT)
        try:
            async with aiohttp.ClientSession() as s:
                while True:
                    try:
                        async with s.get(U + "/version") as q: v = await q.json(); break
                    except aiohttp.ClientError:
                        assert time.time() - t < 90 and p.poll() is None, "no arranca"; await asyncio.sleep(.3)
                di("arranca", v["programa"] == "RadioChat", f"{v['version']} en {time.time() - t:.1f} s")
                for f in ("/dev/1/", "/web/textos.js", "/web/idioma.js", "/web/mapa.js", "/web/oscuro.webp", "/web/icono.svg", "/mapa/mundo.bin", "/mapa/lugares.txt"):
                    async with s.get(U + f) as q: assert q.status == 200 and len(await q.read()) > 500, f
                di("página, mapa y fondos", True)
                r = await asyncio.to_thread(subprocess.run, arranque, env=ENT, timeout=90); di("abrirlo otra vez no estorba", r.returncode == 0 and p.poll() is None)
                async def lee(w, f, s=60):
                    visto, t0 = [], time.time()
                    try:
                        async with asyncio.timeout(s):
                            async for m in w:
                                m = json.loads(m.data)
                                if f(m): return m
                                if m["t"] == "mensaje": visto.append((round(time.time() - t0, 1), m["m"]["estado"], m["m"]["modo"]))
                                elif m["t"] == "estado": visto.append((round(time.time() - t0, 1), *[x["canal"] for x in m["radios"]], m["error"]))
                                elif m["t"] == "error": visto.append((round(time.time() - t0, 1), m["texto"]))
                    except TimeoutError:
                        print("MAL  no llega lo esperado. Lo visto:", *visto, sep="\n     ", flush=True); raise
                for i, x in dict(es="Rápido", en="Fast", fr="Rapide", it="Veloce", de="Schnell").items():
                    async with s.ws_connect(f"{U}/dev/1/ws?idioma={i}") as w:
                        m = await lee(w, lambda m: m["t"] == "inicio"); assert m["modos"][0]["velocidades"][0]["nombre"] == x, m["modos"][0]
                        await w.send_json(dict(o="manda", otro="30XYZ102", texto="")); assert (await lee(w, lambda m: m["t"] == "error"))["texto"]
                di("los cinco idiomas", True)
                async with s.ws_connect(U + "/dev/1/ws") as a, s.ws_connect(U + "/dev/2/ws") as b:
                    t = time.time(); await a.send_json(dict(o="manda", otro="30XYZ102", texto="¿Me copias? ✓"))
                    m = await lee(b, lambda m: m["t"] == "mensaje" and not m["m"]["mio"], 90); di("mensaje de una estación a otra", m["m"]["texto"] == "¿Me copias? ✓", f"{time.time() - t:.1f} s")
                    m = await lee(a, lambda m: m["t"] == "mensaje" and m["m"]["estado"] == "entregado", 180); di("con confirmación", bool(m))
                    await a.send_json(dict(o="salir")); await lee(b, lambda m: m["t"] == "adios", 10)
                di("Salir cierra el programa", await asyncio.to_thread(p.wait, 20) == 0)
        finally:
            if p.poll() is None: p.kill()
    print("TODO BIEN")
asyncio.run(main())
