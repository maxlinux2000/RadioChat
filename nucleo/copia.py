"""Copia de seguridad: un .zip con todo, que se abre en RadioChat de ordenador y en el de Android.

copia.json     programa ("ordenador" o "android"), version, fecha y formato
mensajes.json  [{otro, mio, texto, hora (s), estado, snr, autor, via, leido, auto, red, modo}]
agenda.json    [{indicativo, localizador, oido (s), snr, nota, red}]
comun.json     {nombre, localizador, info, grupos, mando, mando_n, llaves: {estación: {clave, n}}}
ajustes.json   los ajustes propios del programa que la hizo; el otro no los lee
fondo.img      la imagen de fondo, si la hay

Al recuperarla, los mensajes y la agenda se suman a lo que haya. Si la hizo el otro programa, el nombre y la clave propia solo se
ponen si faltan: el móvil y el ordenador suelen ser dos estaciones distintas.
"""
import io
import json
import time
import zipfile
from .comun import MAX_NOTA, VERSION, indicativo_valido
from .idioma import _
from .mando import limpia_clave

FORMATO, TOPE = 1, 400 * 1024 ** 2
QUIETOS = {"recibido", "enviado", "guardado", "entregado", "fallo", "cancelado", "nota"}
COL_M = ("otro", "mio", "texto", "hora", "estado", "snr", "autor", "via", "leido", "auto", "red", "modo")
COL_A = ("indicativo", "localizador", "oido", "snr", "nota", "red")


def exporta(est):
    b, c = io.BytesIO(), est.cfg
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        def pon(n, d):
            z.writestr(n, json.dumps(d, ensure_ascii=False, indent=0))
        pon("copia.json", dict(programa="ordenador", version=VERSION, fecha=time.time(), formato=FORMATO))
        pon("mensajes.json", [{k: f[k] for k in COL_M} for f in est.bd.execute("select * from mensajes where tipo='msg' order by n")])
        pon("agenda.json", [{k: f[k] for k in COL_A} for f in est.bd.execute("select * from contactos")])
        pon("comun.json", dict(nombre=c["indicativo"], localizador=c["localizador"], info=c["info"], grupos=c["grupos"],
                               mando=c["mando"], mando_n=c["mando_n"], llaves=c["llaves"]))
        pon("ajustes.json", c)
        f = est.carpeta / "fondo.img"
        if c["fondo_v"] and f.exists():
            z.write(f, "fondo.img")
    return b.getvalue()


def lee(datos):
    """{nombre: contenido}, o ValueError si no es una copia de RadioChat."""
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            if sum(i.file_size for i in z.infolist()) > TOPE:
                raise ValueError
            d = {n: json.loads(z.read(n + ".json")) for n in ("copia", "mensajes", "agenda", "comun", "ajustes")}
            d["fondo"] = z.read("fondo.img") if "fondo.img" in z.namelist() else None
        if d["copia"]["formato"] > FORMATO:
            raise ValueError(_("Esa copia es de una versión más nueva de RadioChat. Actualiza este programa"))
        if d["copia"]["programa"] not in ("ordenador", "android") or not isinstance(d["mensajes"], list) or not isinstance(d["agenda"], list) \
                or not isinstance(d["comun"], dict) or not isinstance(d["ajustes"], dict):
            raise ValueError
        return d
    except (zipfile.BadZipFile, KeyError, TypeError, RuntimeError, ValueError) as e:
        if type(e) is ValueError and e.args:
            raise
        raise ValueError(_("Ese archivo no es una copia de RadioChat, o está dañado")) from None


def une(est, d):
    """Suma mensajes y agenda. Lo que estaba sin salir queda cancelado: recuperar una copia no puede ponerse a transmitir."""
    bd, nuevos = est.bd, 0
    hay = {(f["otro"], f["mio"], f["texto"], round(f["hora"])) for f in bd.execute("select otro,mio,texto,hora from mensajes where tipo='msg'")}
    try:
        for m in d["mensajes"]:
            v = {k: m.get(k) for k in COL_M}
            v["otro"], v["texto"], v["hora"], v["mio"] = str(v["otro"])[:20], str(v["texto"])[:20000], float(v["hora"]), int(bool(v["mio"]))
            k = (v["otro"], v["mio"], v["texto"], round(v["hora"]))
            if k in hay:
                continue
            hay.add(k)
            v["leido"], v["auto"], v["snr"] = int(bool(v["leido"])), int(bool(v["auto"])), None if v["snr"] is None else float(v["snr"])
            v["autor"], v["red"] = str(v["autor"] or "")[:20], v["red"] if v["red"] in est.modos else est.cfg["red"]
            v["via"], v["modo"] = v["via"] and str(v["via"])[:20], v["modo"] and str(v["modo"])[:20]
            if v["estado"] not in QUIETOS:
                v["estado"] = "cancelado" if v["mio"] else "recibido"
            bd.execute(f"insert into mensajes({','.join(v)}) values({','.join('?' * len(v))})", tuple(v.values()))
            nuevos += 1
        for a in d["agenda"]:
            i = str(a.get("indicativo") or "").upper()
            if not indicativo_valido(i):
                continue
            red = a.get("red") if a.get("red") in est.modos else est.cfg["red"]
            z = str(a.get("localizador") or "").upper()[:10] or None
            bd.execute("insert or ignore into contactos(indicativo,localizador,oido,snr,nota,red) values(?,?,?,?,?,?)",
                       (i, z, float(a["oido"]) if a.get("oido") else None, None if a.get("snr") is None else float(a["snr"]), "", red))
            nota = str(a.get("nota") or "")[:MAX_NOTA]
            if nota:
                bd.execute("update contactos set nota=? where indicativo=? and (nota is null or nota='')", (nota, i))
        # los mensajes se ordenan por su número: los antiguos tienen que ir delante
        filas = bd.execute("select n from mensajes order by hora, n").fetchall()
        if nuevos and [f["n"] for f in filas] != sorted(f["n"] for f in filas):
            tope = max(f["n"] for f in filas)
            for k, f in enumerate(filas, 1):
                for t in ("mensajes", "puente"):
                    bd.execute(f"update {t} set n=? where n=?", (-(tope + k), f["n"]))
            for t in ("mensajes", "puente"):
                bd.execute(f"update {t} set n=-n where n<0")
        bd.commit()
    except (TypeError, ValueError, KeyError, AttributeError):
        bd.rollback()
        raise ValueError(_("Ese archivo no es una copia de RadioChat, o está dañado")) from None
    return nuevos


def ajustes(est, d):
    """La configuración que queda. Los números del mando nunca van hacia atrás: si no, una orden vieja volvería a valer."""
    c, x, propia = dict(est.cfg), d["comun"], d["copia"]["programa"] == "ordenador"
    if propia:
        c.update({k: v for k, v in d["ajustes"].items() if k in c})
    elif not c["indicativo"]:
        for a, b in (("indicativo", "nombre"), ("localizador", "localizador"), ("info", "info"), ("grupos", "grupos")):
            c[a] = str(x.get(b) or "")
    if limpia_clave(str(x.get("mando") or "")) and (propia or not est.cfg["mando"]):
        c["mando"] = limpia_clave(str(x["mando"]))
    c["mando_n"] = max(est.cfg["mando_n"], int(x.get("mando_n") or 0) if c["mando"] else 0)
    ll = {k: dict(v) for k, v in est.cfg["llaves"].items()}
    for i, v in (x.get("llaves") or {}).items():
        k = limpia_clave(str(v.get("clave") or ""))
        if k and indicativo_valido(i):
            ll[i] = {**v, "clave": k, "n": max(int(v.get("n") or 0), int(ll.get(i, {}).get("n") or 0))}
    c["llaves"] = ll
    c["parado"] = est.cfg["parado"]
    return c
