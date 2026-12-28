"""Línea de visión: lectura del relieve, perfiles, altos, sombreado y descarga, con un relieve inventado y un servidor de mentira en este equipo."""
import gzip, http.server, pathlib, shutil, subprocess, sys, tempfile, threading, time
RAIZ = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(RAIZ))
import nucleo, numpy as np
from nucleo.relieve import N, PESO, Relieve, nombre
D = pathlib.Path(tempfile.mkdtemp()); MAL = []
def ok(q, b, *x): print("OK  " if b else "MAL ", q, *x, flush=True); MAL.append(q) if not b else None
def falso(la, lo): return 900 + 500 * np.sin(la * 21) * np.cos(lo * 17) + 900 * np.exp(-(((la - 40.5) / .02) ** 2 + ((lo + 3.6) / .03) ** 2)) - 1500 * (lo > -3.05)
def celda(la, lo):
    y, x = np.linspace(la + 1, la, N)[:, None], np.linspace(lo, lo + 1, N)[None, :]; h = np.round(falso(y, x)).astype(">i2"); h[100:103, 100:103] = -32768; return h.tobytes()
C = {nombre(40, -4): celda(40, -4), nombre(40, -5): celda(40, -5)}
class S(http.server.BaseHTTPRequestHandler):
    lento = False
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split("/"); c = p[-1][:7]; assert p[-2] == c[:3]
        if p[1] == "roto": return self.send_error(503)
        d = b"esto no es gzip" if c == "N41W004" else gzip.compress(C[c], 1) if c in C else None
        if d is None: return self.send_error(404)
        self.send_response(200); self.send_header("Content-Length", str(len(d))); self.end_headers()
        try:
            for i in range(0, len(d), 1 << 18):
                self.wfile.write(d[i:i + (1 << 18)])
                if S.lento: time.sleep(.2)
        except OSError: pass
s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), S); threading.Thread(target=s.serve_forever, daemon=True).start(); U = f"http://127.0.0.1:{s.server_port}/"
r = Relieve(D / "relieve", (U + "roto/", U + "bien/"))
def espera(): 
    t = time.time()
    while (r.estado()["cola"] or r.hilo) and time.time() - t < 60: time.sleep(.05)
    return r.estado()
ok("nombres", (nombre(40, -4), nombre(-1, 0), nombre(5, 170)) == ("N40W004", "S01E000", "N05E170"))
A, B = (40.3, -4.4), (40.7, -3.3); p = r.perfil(A, B); ok("dice qué falta", p["faltan"] == ["N40W004", "N40W005"], p["faltan"])
r.baja(p["faltan"] + ["../../x", "N40W004"]); e = espera(); ok("descarga por la segunda dirección si falla la primera", e["celdas"] == ["N40W004", "N40W005"] and not e["error"], e)
p = r.perfil(A, B); n = len(p["h"]); w = np.linspace(0, 1, n); ok("perfil", abs(p["d"] - 103_300) < 700 and n == int(np.ceil(p["d"] / 30)) + 1 and abs(p["h"][0] - falso(*A)) < 1.1 and abs(p["h"][-1] - falso(*B)) < 1.1, p["d"], n)
g = np.random.default_rng(1); la, lo = g.uniform(40.01, 40.99, 5000), g.uniform(-4.9, -3.1, 5000); dif = np.abs(r.alturas(la, lo) - falso(la, lo)); ok("alturas entre muestras", np.nanmax(dif) < 1.5, float(np.nanmax(dif)))
ok("el mar es 0", r.alturas(40.5, -3.01) == 0); ok("hueco del dato: sin altura, y el perfil lo salva", np.isnan(r.alturas(41 - 101 / 3600, -4 + 101 / 3600)) and "h" in r.perfil((41 - 101 / 3600, -3.99), (41 - 101 / 3600, -3.9)))
c = r.cima(40.5, -3.603, 500); k = np.linspace(-500, 500, 201); y, x = np.meshgrid(40.5 + k / 111195, -3.603 + k / 111195 / np.cos(np.radians(40.5)), indexing="ij"); q = np.hypot(*np.meshgrid(k, k)) <= 500; ok("alto más cercano", abs(c[2] - falso(y, x)[q].max()) < 1.5 and abs(c[0] - 40.5) < .0046, c, float(falso(y, x)[q].max()))
b = r.sombra(12, int((-3.6 + 180) / 360 * 4096), 1541); ok("sombreado", b and b.startswith(b"\x89PNG") and 5000 < len(b) < 140000, len(b or b"")); ok("sombreado sin datos", r.sombra(12, 0, 1541) is None)
for q, v in (("404", "N10E010"), ("archivo que no es relieve", "N41W004")): r.baja([v]); e = espera(); ok(q, e["error"] and v not in e["celdas"] and not list((D / "relieve").glob("*.tmp")), str(e["error"].en("es") if hasattr(e["error"], "en") else e["error"]))
S.lento = True; r.borra(); ok("borrar", not r.estado()["celdas"]); r.baja(["N40W004", "N40W005"]); time.sleep(.5); ok("se ve el avance", r.estado()["cola"] == 2 and r.estado()["hecho"] >= 0); r.cancela(); e = espera(); ok("cancelar", not e["celdas"] and not e["cola"] and not e["error"], e); S.lento = False
r.baja(["N40W004"]); ok("y volver a bajar", espera()["celdas"] == ["N40W004"])
if shutil.which("node"):
    import base64, json, math, zlib
    r.baja(["N40W005"]); espera(); a = (40.5, -4.0); d = r.cobertura([(*a, 10)], 1.5, 446, 20); ok("zonas: sin faltas", not d["faltan"] and "png" in d, d["faltan"])
    b = base64.b64decode(d["png"].split(",")[1]); L, H = int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big"); i = b.index(b"IDAT"); v = np.frombuffer(zlib.decompress(b[i + 4:i + 4 + int.from_bytes(b[i - 4:i], "big")]), np.uint8).reshape(H, L + 1)[:, 1:]
    m = lambda x: math.asinh(math.tan(math.radians(x))); g = np.random.default_rng(4); P, K = [], []
    while len(P) < 200:
        y, x = g.integers(0, H), g.integers(0, L); q = (math.degrees(math.atan(math.sinh(m(d["norte"]) + (m(d["sur"]) - m(d["norte"])) * (y + .5) / H))), d["oeste"] + (d["este"] - d["oeste"]) * (x + .5) / L)
        if v[y, x] and (p := r.perfil(a, q))["d"] > 400: P.append((p["h"], p["d"])); K.append(["", "clear", "marginal", "blocked"][v[y, x]])
    s = json.loads(subprocess.run(["node", "-e", "const L=require('./web/los.js');console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0)).map(([h,d])=>L.analyze(h,d,10,1.5,.446,4/3).status)))"], cwd=RAIZ, input=json.dumps(P), capture_output=True, text=True).stdout)
    n = sum(x == y for x, y in zip(s, K)); ok("zonas: igual que punto a punto", n >= 180, n, "de 200", {k: K.count(k) for k in set(K)}); r2 = r.cobertura([(40.5, -3.1, 10)], 1.5, 446, 25); ok("zonas junto a relieve que falta", r2["faltan"] == ["N40W003"] and "png" in r2, r2["faltan"]); ok("zonas sin relieve", "png" not in r.cobertura([(10.5, 10.5, 1)], 1, 446, 10))
    def ve(d, q):
        b = base64.b64decode(d["png"].split(",")[1]); L, H = int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big"); i = b.index(b"IDAT"); v = np.frombuffer(zlib.decompress(b[i + 4:i + 4 + int.from_bytes(b[i - 4:i], "big")]), np.uint8).reshape(H, L + 1)[:, 1:]
        return int(v[int((m(d["norte"]) - m(q[0])) / (m(d["norte"]) - m(d["sur"])) * H), int((q[1] - d["oeste"]) / (d["este"] - d["oeste"]) * L)]) if d["sur"] < q[0] < d["norte"] and d["oeste"] < q[1] < d["este"] else 0
    s1, s2 = (40.5, -4.0, 10), (40.35, -4.3, 20); A, B, AB = (r.cobertura(s, 1.5, 446, 15) for s in ([s1], [s2], [s1, s2])); g = np.random.default_rng(6); bien = n = 0
    for y, x in zip(g.uniform(40.2, 40.65, 400), g.uniform(-4.5, -3.8, 400)):
        a, b = ve(A, (y, x)), ve(B, (y, x)); t = min([c for c in (a, b) if c] or [0]); n += bool(t); bien += bool(t) and ve(AB, (y, x)) == t
    ok("varios repetidores: vale el que mejor llega", n > 150 and bien > .95 * n, bien, "de", n)
for q in ((40, -4), (42, 1)), : 
    try: r.perfil(*q); x = False
    except ValueError: x = True
    ok("más de 150 km no", x)
if shutil.which("node"):
    t = """const L=require('./web/los.js'),a=require('assert'),f=Array(2001).fill(100),l=2*L.horizon(30,4/3);a(Math.abs(l-45170)<200);a.equal(L.analyze(f,l*.99,30,30,0,4/3).status,'clear');a.equal(L.analyze(f,l*1.01,30,30,0,4/3).status,'blocked');
    const h=f.slice(0,1001);h[300]=160;const r=L.analyze(h,1e4,10,10,.446,4/3);a.equal(r.status,'blocked');a.equal(r.worst,300);for(const[x,y]of[[r.upA,0],[0,r.upB],[r.both,r.both]])a.equal(L.analyze(h,1e4,10+x+.01,10+y+.01,.446,4/3).status,'clear')"""
    ok("cálculo del enlace", subprocess.run(["node", "-e", t], cwd=RAIZ).returncode == 0)
shutil.rmtree(D, ignore_errors=True); print("FALLAN: " + ", ".join(MAL) if MAL else "TODO BIEN"); sys.exit(bool(MAL))
