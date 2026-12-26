import sys, pathlib, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from nucleo.comun import *
from modos.chat.protocolo import *
random.seed(2)
for c in ["30XYZ123", "30RC1234", "161DX1023", "EA4ABC/P", "K1A", TODOS]:
    assert descifra_indicativo(codifica_indicativo(c)) == c, c
for c in ["HOLA", "12345", "AB", "30XYZ12345", "30XYZ123/P", "30 XYZ", "ÑU123"]: assert not indicativo_valido(c), c
for g in ["IN80DK", "JN11BJ", "RR99XX", "AA00AA"]: assert descifra_localizador(codifica_localizador(g)) == g
def ida(T):
    m = Montador(); random.shuffle(T); r = None
    for b in T: r = m.completa(m.mete(lee_trama(b), 0)) or r
    return r
A, B, C = "30XYZ123", "30ABC45", "30QWE999"
for t in ["Hola", "Buenas tardes, ¿qué tal se escucha por ahí? Aquí en Móstoles llega fuerte y claro.",
          "Mañana quedamos a las 10:30 en el repetidor, lleva el walkie y la antena pequeña que hicimos el sábado. ¡Un abrazo a todos, José!!"[:128],
          "OK 👍", ("BUENOS DIAS A TODOS LOS COLEGAS DE LA ZONA, HOY SALIMOS CON DIEZ VATIOS Y UNA VERTICAL EN LA TERRAZA. RECIBO MUY BIEN 73 " * 2)[:128]]:
    D, R = tramas_directo(A, C, 777, t), tramas_ruta(B, C, C, A, 777, 1, t)
    print(f"{len(t):3d} car. directo {len(D):2d} tramas, reenviado {len(R):2d}")
    r = ida(D); assert (r["destino"], r["texto"], r["id"], r["autor"]) == (C, t, 777, A)
    r = ida(R); assert (r["origen"], r["autor"], r["destino"], r["texto"], r["saltos"]) == (B, A, C, t, 1)
r = ida(tramas_recibo(C, B, A, C, 777, 0)); assert (r["clase"], r["destino"], r["autor"], r["id"]) == (RECIBO, A, C, 777)
L = [(A, 1, "IN80DK"), (C, 2, None), ("30AAA1", 3, "JN11BJ")]; T = tramas_estaciones(B, 5, L); print("lista de 3 estaciones:", len(T), "tramas"); assert ida(T)["lista"] == L
for z in ("IN80DK", None):
    L7 = [(f"30AAA{i}", 1, z) for i in range(7)]
    for k in (True, False): r = ida(tramas_estaciones(B, 5, L7, k)); assert r["lista"] == L7 and r["completa"] == k
a = lee_trama(trama_confirmacion(A, C, 9, 0b1010)); assert a["faltan"] == 10 and a["resumen"] == resumen(C, 4)
assert lee_trama(trama_anuncio(A, "IN80DK"))["localizador"] == "IN80DK" and lee_trama(trama_anuncio(A, ""))["localizador"] is None
try: tramas_directo(A, C, 1, "👍" * 128); assert 0
except ValueError as e: print("rechaza:", e)
print("protocolo correcto")
