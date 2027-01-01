#!/usr/bin/env python3
"""RadioChat: chat por radio con interfaz web y modos intercambiables."""
import argparse
import asyncio
import errno
import hmac
import json
import logging
import os
import shutil
import signal
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit
import nucleo                                     # el primero: limita los hilos de numpy, y tiene que ser antes de cargarlo
import numpy as np
from aiohttp import WSMsgType, web
from nucleo.audio import CanalSimulado
from nucleo.comun import VERSION
from nucleo.estacion import MODOS, Estacion, Parado, valida_config
from nucleo.idioma import IDIOMAS, TEXTOS, _, del_sistema, traduce
from nucleo import carpetas, copia, escritorio, procesos, viejas
from nucleo.meteo import SERVIDOR
from nucleo.relieve import Relieve
from nucleo.vigia import vigila
from nucleo.sistema import EMPAQUETADO, LINUX, MAC, RECURSOS, aviso_grave

AQUI = RECURSOS
PUERTO = 8073
WEB = ("mapa.js", "actividad.js", "agenda.js", "mando.js", "ordenes.js", "qr.js", "punto.js", "los.js", "vision.js", "partes.js", "buscador.js", "tema.js", "idioma.js", "icono.svg")
LOCALES = ("127.0.0.1", "localhost", "::1")
ZONAS = ("IN80DK", "IN80FL", "IN80HM", "IN80JN", "IN80LO", "IN80NP")


class Sala:
    """Clientes web conectados a una cosa (una estación o el laboratorio)."""
    def __init__(self):
        self.clientes = set()

    def avisa(self, d):
        for q in self.clientes:
            if q.qsize() < 200 or d["t"] != "cascada":
                q.put_nowait(d)


class SalaEstacion(Sala):
    def __init__(self, carpeta, audio=None, ajustes=None):
        super().__init__()
        self.est = Estacion(carpeta, self.avisa, audio, agil=audio is not None, ajustes=ajustes)

    def saludo(self):
        return [self.est.todo(), self.est.estado()]

    async def orden(self, d, q):
        o, e = d["o"], self.est
        if o == "manda":
            e.manda(d["otro"], d["texto"], str(d.get("via") or ""))
        elif o == "duracion":
            q.put_nowait(dict(t="duracion", texto=d["texto"], **e.duracion(d["otro"], d["texto"], str(d.get("via") or ""))))
        elif o == "vias":
            q.put_nowait(dict(t="vias", otro=d["otro"], v=e.elegido.vias(d["otro"])))
        elif o == "leido":
            e.leido(d["otro"])
        elif o == "nota":
            e.anota(d["indicativo"], d["nota"])
        elif o == "fondo":
            e.pon_fondo(d["fondo"])
        elif o == "olvida":
            e.olvida(d["indicativo"])
        elif o == "apunta":
            e.apunta(d["texto"])
        elif o == "borranota":
            e.borra_nota(int(d["n"]))
        elif o == "historial":                    # entero, para buscar en él
            q.put_nowait(dict(t="historial", otro=d["otro"], mensajes=e.historial(d["otro"])))
        elif o == "reintenta":
            e.reintenta(int(d["n"]))
        elif o == "cancela":
            e.cancela(int(d["n"]))
        elif o == "anuncio":
            e.elegido.est.anunciate()             # por la radio del modo en el que se escribe
        elif o == "llama":
            e.elegido.est.llama()
        elif o == "mando":                        # obedecer órdenes a distancia: si, no o con clave nueva
            e.mando.activa(bool(d["si"]), d.get("clave"))
        elif o == "llave":
            e.mando.llave(d["otro"], d["clave"], bool(d.get("crea")))
        elif o == "clave":                        # para enseñarla en un QR, solo a quien la pide
            q.put_nowait(dict(t="clave", otro=d["otro"], clave=e.mando.clave(d["otro"])))
        elif o == "ordena":
            e.mando.ordena(d["otro"], d["orden"])
        elif o == "reanuda":
            e.mando.reanuda()
        elif o == "puente":
            e.pon_puente(d["si"])
        elif o == "dispositivos":
            q.put_nowait(dict(t="dispositivos", **await e.dispositivos(bool(d.get("busca")))))
        elif o == "prueba":
            try:
                await e.radios[min(int(d.get("radio", 0)), len(e.radios) - 1)].prueba(d.get("que") != "ptt")
            except (RuntimeError, Parado) as x:
                raise ValueError(str(x)) from None
        elif o == "red":
            await e.cambia_red(d["red"])
            self.avisa(e.todo())
        elif o == "meteo":                        # lo que se contestaría por radio, sin transmitir
            async def mira(z=str(d.get("zona") or e.cfg["localizador"]).strip().upper()):
                q.put_nowait(dict(t="meteo", texto=await e.meteo.consulta(z)))
            e.tarea(mira())                       # puede tardar si hay que arrancar mcp-meteo
        elif o == "calla":
            e.calla()
        elif o == "config":
            await e.cambia_config(d["cfg"])
            self.avisa(e.todo())
            q.put_nowait(dict(t="guardado"))


class Laboratorio(Sala):
    """Modo desarrollador: varias estaciones que se oyen por un canal simulado."""
    def __init__(self, carpeta):
        super().__init__()
        self.carpeta, self.canal, self.pmr, self.salas, self.cerrojo = Path(carpeta), None, None, [], asyncio.Lock()

    def saludo(self):
        return [dict(t="lab", sesiones=[s.est.cfg["indicativo"] for s in self.salas],
                     enlaces=self.canal.enlaces if self.canal else [])]

    async def empieza(self, n):
        async with self.cerrojo:
            await self._para()
            self.canal = CanalSimulado(10, n)
            self.pmr = CanalSimulado(25, n, vox=1)        # los walkies: más señal, y VOX que tarda en soltar
            for i in range(n):
                s = SalaEstacion(self.carpeta / f"sesion{i + 1}", dict(cb=self.canal.punto(), pmr=self.pmr.punto()))
                if not s.est.cfg["indicativo"]:
                    s.est.cfg = valida_config(dict(indicativo=f"30XYZ{101 + i}", localizador=ZONAS[i],
                                                   info=f"RadioChat {i + 1}"))
                self.salas.append(s)
                await s.est.arranca()

    async def _para(self):
        for s in self.salas:
            await s.est.para()
            s.avisa(dict(t="fin"))
        self.salas = []
        for c in (self.canal, self.pmr):
            if c:
                c.cierra()
        self.canal = self.pmr = None

    async def orden(self, d, q):
        o = d["o"]
        if o == "empieza":
            n = int(d["n"])
            if not 2 <= n <= 6:
                raise ValueError(_("El laboratorio admite de 2 a 6 sesiones"))
            await self.empieza(n)
        elif o == "para":
            async with self.cerrojo:
                await self._para()
        elif o == "borra":
            async with self.cerrojo:
                n = len(self.salas)
                await self._para()
                for i in range(6):
                    shutil.rmtree(self.carpeta / f"sesion{i + 1}", ignore_errors=True)
            if n:
                await self.empieza(n)
        elif o == "enlace" and self.canal:
            i, j, v = int(d["i"]), int(d["j"]), d["v"]
            k = len(self.salas)
            if not (0 <= i < k and 0 <= j < k and i != j):
                raise ValueError(_("Enlace no válido"))
            v = None if v is None else max(-20.0, min(30.0, float(v)))
            self.canal.enlaces[i][j] = self.canal.enlaces[j][i] = v
        elif o in ("todas", "cadena") and self.canal:
            k = len(self.salas)
            self.canal.enlaces = [[10 if i != j and (o == "todas" or abs(i - j) == 1) else None
                                   for j in range(k)] for i in range(k)]
        elif o == "anuncia":
            for s in self.salas:
                for r in s.est.radios:
                    r.anunciate()
        for m in self.saludo():
            self.avisa(m)


class Servidor:
    def __init__(self, a):
        self.host, self.puerto, self.clave = a.host, a.puerto, a.clave
        self.sitio = c = a.carpetas
        self.pid = c.registro / "radiochat.pid"
        self.radio = None if a.dev else SalaEstacion(c.datos, ajustes=c.ajustes)
        self.relieve, self.calculo = Relieve(c.datos / "relieve"), asyncio.Lock()
        self.lab = Laboratorio(c.datos / "laboratorio")
        self.bucle, self.fin, self.url, self.sin_empezar = None, None, "", False
        self.saliendo = False

    def permitido(self, req):
        """Solo la propia página puede dar órdenes: evita que otra web abierta transmita por ti."""
        nombre = urlsplit("//" + req.host).hostname
        if not self.clave and nombre not in LOCALES:
            return False
        origen = req.headers.get("Origin")
        return origen is None or urlsplit(origen).netloc == req.host

    def _html(nombre):
        async def pagina(self, req):
            if nombre == "index.html" and "s" not in req.match_info and not self.radio:
                raise web.HTTPFound("/dev/")
            return web.FileResponse(AQUI / "web" / nombre, headers={"Cache-Control": "no-cache"})
        return pagina

    async def recurso(self, req):
        """Código y datos del mapa: van con el programa, no se pide nada a Internet."""
        nombre = req.match_info["f"]
        if nombre == "textos.js":
            return web.Response(text="const TEXTOS=" + json.dumps(TEXTOS, ensure_ascii=False), content_type="text/javascript",
                                headers={"Cache-Control": "no-cache"})
        if nombre in (*WEB, "claro.webp", "oscuro.webp"):
            return web.FileResponse(AQUI / "web" / ("fondos" if nombre.endswith("webp") else "") / nombre, headers={"Cache-Control": "no-cache"})
        if nombre not in ("mundo.bin", "lugares.txt"):
            raise web.HTTPNotFound()
        f = AQUI / "web" / "mapa" / (nombre + ".gz")
        tipo = "text/plain; charset=utf-8" if nombre.endswith("txt") else "application/octet-stream"
        return web.Response(body=await asyncio.to_thread(f.read_bytes),
                            headers={"Content-Encoding": "gzip", "Content-Type": tipo, "Cache-Control": "max-age=86400"})

    async def terreno(self, req):
        """Línea de visión: perfiles, altos y descarga del relieve."""
        if not self.permitido(req) or self.clave_mala(req):
            raise web.HTTPForbidden()
        r, q, i = self.relieve, req.match_info["q"], self.idioma(req)

        def punto(n):
            la, lo = map(float, req.query[n].split(","))
            if not (-85 <= la <= 85 and -180 <= lo <= 180):
                raise ValueError(_("Coordenadas no válidas"))
            return la, lo
        try:
            if req.method == "POST":
                if q == "baja":
                    await asyncio.to_thread(r.baja, [str(c) for c in await req.json()])
                elif q == "cancela":
                    r.cancela()
                elif q == "borra":
                    await asyncio.to_thread(r.borra)
                else:
                    raise web.HTTPNotFound()
                return web.json_response(traduce(r.estado(), i))
            if q == "estado":
                d = r.estado()
            elif q == "perfil":
                d = await asyncio.to_thread(r.perfil, punto("a"), punto("b"))
            elif q == "cobertura":
                hb, f, km = (float(req.query[k]) for k in ("hb", "f", "km"))
                v = [tuple(map(float, x.split(","))) for x in req.query["p"].split(";")]       # lat,lon,altura;lat,lon,altura…
                if not (1 <= len(v) <= 8 and all(-85 <= a <= 85 and -180 <= b <= 180 and 0 <= h <= 500 for a, b, h in v) and 0 <= hb <= 500 and 1 <= f <= 10000 and 1 <= km <= 100):
                    raise ValueError(_("Hay una opción no válida"))
                async with self.calculo:          # de una en una: ocupa un núcleo un par de segundos
                    d = await asyncio.to_thread(r.cobertura, v, hb, f, km)
            elif q == "cima":
                d = await asyncio.to_thread(r.cima, *punto("p"))
            else:
                raise web.HTTPNotFound()
            return web.json_response(traduce(d, i))
        except (ValueError, KeyError, OSError) as e:
            t = e.args[0] if type(e) is ValueError and e.args else str(e)
            return web.json_response(traduce(dict(error=t), i), status=400)

    async def sombra(self, req):
        if not self.permitido(req) or self.clave_mala(req):
            raise web.HTTPForbidden()
        z, x, y = (int(req.match_info[k]) for k in "zxy")
        if not 7 <= z <= 15 or max(x, y) >= 2 ** z:
            raise web.HTTPNotFound()
        b = await asyncio.to_thread(self.relieve.sombra, z, x, y)
        return web.Response(body=b, content_type="image/png", headers={"Cache-Control": "no-store"}) if b else web.Response(status=204)

    @staticmethod
    def idioma(req):
        i = req.query.get("idioma", "es")
        return i if i in IDIOMAS else "es"

    async def quien(self, req):
        """Para que una segunda apertura del programa sepa que ya hay uno."""
        return web.json_response(dict(programa="RadioChat", version=VERSION, dev=not self.radio))

    async def cierra(self, r):
        """Lo pide una versión distinta al abrirse. La cabecera impide que lo haga una página web cualquiera."""
        if r.headers.get("X-RadioChat") != "cierra" or r.remote not in ("127.0.0.1", "::1"):
            raise web.HTTPForbidden()
        self.fin.set()
        return web.Response(text="ok")

    # -------------------------------------------------------- abrir y cerrar
    def abre_pagina(self):
        if LINUX:                                 # en otro hilo: puede tardar, y aquí se atiende la radio
            threading.Thread(target=escritorio.abre, args=(self.url,), daemon=not self.saliendo).start()
        else:
            webbrowser.open(self.url)

    def despide(self):
        """Botón Salir: avisa a las páginas abiertas y acaba."""
        for s in [self.lab, *self.lab.salas, *([self.radio] if self.radio else [])]:
            s.avisa(dict(t="adios"))
        self.bucle.call_later(0.4, self.fin.set)

    def sal(self):
        """Lo mismo, desde otro hilo (el Dock de macOS)."""
        if self.bucle:
            self.bucle.call_soon_threadsafe(self.despide)
        else:
            self.sin_empezar = True

    def clave_mala(self, req):
        return self.clave and not hmac.compare_digest(req.query.get("clave", "").encode(), self.clave.encode())

    async def fondo(self, req):
        """La imagen de fondo de la persona: se guarda con sus datos, no sale de este equipo."""
        sala = self.sala(req)
        if not self.permitido(req) or self.clave_mala(req):
            raise web.HTTPForbidden()
        if sala is None:
            raise web.HTTPNotFound()
        f = sala.est.carpeta / "fondo.img"
        if req.method == "POST":
            try:
                sala.est.pon_fondo("propio", await req.read())
            except ValueError as e:
                raise web.HTTPBadRequest(text=traduce(str(e), self.idioma(req)))
            return web.Response(text="ok")
        if not f.exists():
            raise web.HTTPNotFound()
        b = await asyncio.to_thread(f.read_bytes)
        tipo = "image/jpeg" if b[:2] == b"\xff\xd8" else "image/png" if b[:4] == b"\x89PNG" else "image/webp"
        return web.Response(body=b, content_type=tipo,
                            headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})

    async def copia(self, req):
        """Copia de seguridad: GET la hace y POST la recupera."""
        sala = self.sala(req)
        if not self.permitido(req) or self.clave_mala(req):
            raise web.HTTPForbidden()
        if sala is None:
            raise web.HTTPNotFound()
        if req.method == "GET":
            return web.Response(body=copia.exporta(sala.est), content_type="application/zip", headers={
                "Content-Disposition": f'attachment; filename="RadioChat-copia-{time.strftime("%Y-%m-%d")}.zip"', "Cache-Control": "no-store"})
        try:
            n = await sala.est.importa(await req.read())
        except ValueError as e:
            raise web.HTTPBadRequest(text=traduce(str(e) if not e.args else e.args[0], self.idioma(req)))
        sala.avisa(sala.est.todo())
        return web.json_response(dict(n=n))

    # -------------------------------------------------------- el programa: dónde están los datos y qué versiones viejas quedan
    async def programa(self, d, q):
        if d["o"] == "carpeta":
            if not await asyncio.to_thread(escritorio.abre_carpeta, self.sitio.ajustes if d.get("cual") == "ajustes" else self.sitio.datos):
                raise ValueError(_("No se ha podido abrir la carpeta"))
        elif d["o"] == "viejas":
            q.put_nowait(await self._viejas())
        elif d["o"] == "quitaviejas":
            n, mal = await asyncio.to_thread(viejas.quita, [str(r) for r in d["rutas"]])
            q.put_nowait({**await self._viejas(), "quitadas": n, "mal": mal})
        elif d["o"] == "dejaviejas":              # que no lo vuelva a ofrecer con estas
            self._visto().write_text(json.dumps([x["ruta"] for x in await asyncio.to_thread(viejas.busca)]), "utf8")

    def _visto(self):
        return self.sitio.datos / "versiones-vistas.json"

    async def _viejas(self):
        try:
            vistas = set(json.loads(self._visto().read_text("utf8")))
        except (OSError, ValueError, TypeError):
            vistas = set()
        v = await asyncio.to_thread(viejas.busca)
        return dict(t="viejas", v=v, ofrece=any(x["ruta"] not in vistas for x in v),
                    sitio=dict(datos=str(self.sitio.datos), ajustes=str(self.sitio.ajustes), registro=str(self.sitio.registro)))

    chat, taller = _html("index.html"), _html("laboratorio.html")

    def sala(self, req):
        if req.path.startswith("/dev/ws"):
            return self.lab
        if "s" in req.match_info:
            i = int(req.match_info["s"]) - 1
            return self.lab.salas[i] if 0 <= i < len(self.lab.salas) else None
        return self.radio

    async def ws(self, req):
        if not self.permitido(req):
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=200000)
        await ws.prepare(req)
        if self.clave_mala(req):
            await asyncio.sleep(1)
            await ws.close(code=4001)
            return ws
        sala, q, idioma = self.sala(req), asyncio.Queue(), self.idioma(req)
        if sala is None:
            await ws.close(code=4004)
            return ws
        sala.clientes.add(q)
        for m in sala.saludo():
            q.put_nowait(m)

        async def saca():
            while True:
                m = await q.get()
                if m["t"] == "fin":
                    await ws.close(code=4004)
                    return
                await ws.send_json(m if m["t"] == "cascada" else traduce(m, idioma))
        envio = asyncio.create_task(saca())
        try:
            async for m in ws:
                if m.type != WSMsgType.TEXT:
                    continue
                try:
                    d = m.json()
                    if d["o"] == "salir":
                        self.despide()
                    elif d["o"] in ("carpeta", "viejas", "quitaviejas", "dejaviejas"):
                        if sala is self.radio:
                            await self.programa(d, q)
                    else:
                        await sala.orden(d, q)
                except (ValueError, KeyError, TypeError, AttributeError) as e:
                    q.put_nowait(dict(t="error", texto=str(e) if type(e) is ValueError else _("Orden no válida")))
        finally:
            sala.clientes.discard(q)
            envio.cancel()
        return ws

    async def corre(self, a):
        app = web.Application(client_max_size=300 * 1024 ** 2)
        app.add_routes([web.get("/", self.chat), web.get("/ws", self.ws), web.get("/version", self.quien),
                        web.post("/cierra", self.cierra),
                        web.get("/web/{f}", self.recurso), web.get("/mapa/{f}", self.recurso), web.get("/relieve/{q}", self.terreno), web.post("/relieve/{q}", self.terreno),
                        web.get(r"/relieve/{z:\d+}/{x:\d+}/{y:\d+}.png", self.sombra), web.get("/fondo", self.fondo),
                        web.post("/fondo", self.fondo), web.get(r"/dev/{s:\d}/fondo", self.fondo),
                        web.post(r"/dev/{s:\d}/fondo", self.fondo),
                        web.get("/copia", self.copia), web.post("/copia", self.copia), web.get(r"/dev/{s:\d}/copia", self.copia),
                        web.post(r"/dev/{s:\d}/copia", self.copia), web.get("/dev/", self.taller), web.get("/dev/ws", self.ws),
                        web.get(r"/dev/{s:\d}/", self.chat), web.get(r"/dev/{s:\d}/ws", self.ws)])
        runner = web.AppRunner(app, shutdown_timeout=1)
        await runner.setup()
        self.bucle, self.fin = asyncio.get_running_loop(), asyncio.Event()
        vigila(self.bucle, self.sitio.registro / "cuelgue.txt")
        procesos.sigue_al_appimage(lambda: self.bucle.call_soon_threadsafe(self.fin.set))
        try:
            abierto = await self._ocupa_puerto(runner, a)
            if abierto or self.sin_empezar:
                return
            if self.radio:
                await self.radio.est.arranca()
            else:
                await self.lab.empieza(a.dev)
            procesos.apunta(self.pid, urlsplit(self.url).port)
            print("RadioChat:", self.url, "(Ctrl+C)", flush=True)
            if not a.sin_navegador:
                self.abre_pagina()
            for s in (signal.SIGINT, signal.SIGTERM):
                try:
                    self.bucle.add_signal_handler(s, self.fin.set)
                except (NotImplementedError, RuntimeError, ValueError):      # Windows, o fuera del hilo principal
                    pass
            await self.fin.wait()
            # si algo no se deja cerrar (el sistema de audio, por ejemplo), se acaba igual: apagado es apagado
            fuerza = threading.Timer(8, os._exit, (0,))
            fuerza.daemon = True
            fuerza.start()
        finally:                                  # deja siempre la emisora en recepción
            async with self.lab.cerrojo:
                await self.lab._para()
            if self.radio:
                await self.radio.est.para()
            await asyncio.to_thread(SERVIDOR.para)
            await runner.cleanup()
            procesos.borra(self.pid)

    async def _ocupa_puerto(self, runner, a):
        """Coge el puerto, o uno de los siguientes si lo usa otro programa. True si RadioChat ya estaba abierto."""
        casa = "127.0.0.1" if self.host == "0.0.0.0" else f"[{self.host}]" if ":" in self.host else self.host
        for p in (self.puerto,) if self.puerto else range(PUERTO, PUERTO + 10):
            self.url = f"http://{casa}:{p}/" + ("dev/" if a.dev else "")
            try:
                await web.TCPSite(runner, self.host, p).start()
                return False
            except OSError:
                q = await asyncio.to_thread(_quien_hay, f"http://{casa}:{p}/version")
                q = q if isinstance(q, dict) else None
                if q and q.get("version") != VERSION:
                    # sigue abierta otra versión: cerrar la pestaña no la cierra. Se le pide que se quite; las viejas no saben
                    if await asyncio.to_thread(_pide_que_cierre, f"http://{casa}:{p}/cierra"):
                        for __ in range(40):
                            await asyncio.sleep(0.25)
                            try:
                                await web.TCPSite(runner, self.host, p).start()
                                return False
                            except OSError:
                                pass
                    print(_("Sigue abierto RadioChat {v}, y este es el {n}. Ciérralo y vuelve a abrir este.", v=q.get("version", "?"), n=VERSION)
                          .en(del_sistema()), file=sys.stderr, flush=True)
                if q and bool(q.get("dev")) == bool(a.dev):
                    print("RadioChat:", self.url, flush=True)
                    if not a.sin_navegador:
                        self.saliendo = True      # este proceso acaba ya: que espere a que se abra
                        self.abre_pagina()
                    return True
        raise SystemExit(_("No se puede usar el puerto {p}: lo ocupa otro programa. Prueba con --puerto 8090",
                           p=self.puerto or PUERTO).en(del_sistema()))


def hace_sitio(a, archivo):
    """Antes de tocar los datos: que no haya otro RadioChat usándolos. A otra versión se le pide que se cierre; a uno colgado se le cierra.
    Devuelve la dirección del que ya está abierto y sirve, o None."""
    casa = "127.0.0.1" if a.host == "0.0.0.0" else f"[{a.host}]" if ":" in a.host else a.host
    for p in (a.puerto,) if a.puerto else range(PUERTO, PUERTO + 10):
        def libre():
            with socket.socket(socket.AF_INET6 if ":" in a.host else socket.AF_INET) as s:
                s.settimeout(1)
                return s.connect_ex((casa.strip("[]"), p)) not in (0, errno.EAGAIN, errno.ETIMEDOUT)
        if libre():
            return None
        q = _quien_hay(f"http://{casa}:{p}/version")
        if q is COLGADO:                          # una segunda oportunidad: puede estar muy ocupado
            q = _quien_hay(f"http://{casa}:{p}/version", 6)
        if q is COLGADO and procesos.mata(p, archivo):
            return None
        if not isinstance(q, dict):
            continue
        if q.get("version") == VERSION:
            if bool(q.get("dev")) == bool(a.dev):
                return f"http://{casa}:{p}/" + ("dev/" if a.dev else "")
            continue
        if _pide_que_cierre(f"http://{casa}:{p}/cierra"):
            for __ in range(48):
                time.sleep(0.25)
                if libre():
                    return None
            if procesos.mata(p, archivo):         # dijo que sí, pero no acaba de cerrarse
                return None
    return None


def _pide_que_cierre(url):
    try:
        p = urllib.request.Request(url, data=b"", headers={"X-RadioChat": "cierra"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(p, timeout=3) as r:
            return r.status == 200
    except (OSError, ValueError):
        return False


COLGADO = object()


def _quien_hay(url, espera=3):
    """Sus datos, COLGADO si acepta la conexión y no contesta, o None si es otro programa."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=espera) as r:
            d = json.load(r)
        return d if d.get("programa") == "RadioChat" else None
    except TimeoutError:
        return COLGADO
    except (OSError, ValueError, AttributeError) as e:
        return COLGADO if isinstance(getattr(e, "reason", None), TimeoutError) else None


def comprueba():
    """--comprueba: ¿están todas las piezas? Lo usan los paquetes para probarse."""
    from nucleo.audio import _sd
    import serial
    faltan = [f for f in ("web/index.html", "web/mapa/mundo.bin.gz", "web/fondos/claro.webp") if not (AQUI / f).exists()]
    if [m.clave for m in MODOS][:3] != ["chat", "js8", "rattlegram"]:
        faltan.append("modos")
    else:
        from modos.rattlegram.modem import Receptor, modula
        if [r.texto for r in Receptor().alimenta(np.pad(modula(b"hola", "PRUEBA", 12000), 6000))][-1:] != ["hola"]:
            faltan.append("rattlegram")
    print("RadioChat", VERSION, "| Python", sys.version.split()[0], "|", sys.platform, "|", _sd().get_portaudio_version()[1],
          "| pyserial", serial.__version__, "|", *[m.nombre for m in MODOS], flush=True)
    if faltan:
        raise SystemExit("faltan: " + ", ".join(faltan))


def main():
    idioma = del_sistema()

    def t(x):
        return _(x).en(idioma)
    p = argparse.ArgumentParser(prog="radiochat", description=t("Chat por radio con interfaz web"))
    p.add_argument("--dev", type=int, nargs="?", const=4, metavar="N",
                   help=t("modo desarrollador: N sesiones simuladas (2 a 6, por defecto 4), sin radio"))
    p.add_argument("--puerto", "--port", type=int, help=t("puerto de la página (por defecto 8073, o el siguiente libre)"))
    p.add_argument("--host", default="127.0.0.1", help=t("0.0.0.0 para abrirlo desde el móvil (exige --clave)"))
    p.add_argument("--clave", "--password", default="", help=t("contraseña de acceso"))
    p.add_argument("--datos", "--data", help=t("carpeta de mensajes y ajustes"))
    p.add_argument("--sin-navegador", "--no-browser", action="store_true", help=t("no abre la página"))
    p.add_argument("--comprueba", "--check", action="store_true", help=t("comprueba la instalación y acaba"))
    p.add_argument("--version", action="version", version=VERSION)
    a = p.parse_args([x for x in sys.argv[1:] if not x.startswith("-psn")])      # -psn: lo añadía el Finder antiguo
    if a.comprueba:
        return comprueba()
    if a.dev is not None and not 2 <= a.dev <= 6:
        p.error(t("--dev admite de 2 a 6 sesiones"))
    if a.host not in LOCALES and not a.clave:
        p.error(t("para abrirlo a la red hay que poner --clave: quien entre podrá transmitir con tu radio"))
    a.carpetas = carpetas.Carpetas(a.datos) if a.datos else carpetas.del_sistema()
    procesos.ponte_nombre()
    abierto = hace_sitio(a, a.carpetas.registro / "radiochat.pid")
    if abierto:
        print("RadioChat:", abierto, flush=True)
        if not a.sin_navegador:
            (escritorio.abre if LINUX else webbrowser.open)(abierto)
        return None
    if a.datos:
        a.carpetas.crea()
    else:
        carpetas.muda(a.carpetas)
    if LINUX and not a.sin_navegador:
        escritorio.registra()
    s = Servidor(a)

    def trabajo():
        try:
            asyncio.run(s.corre(a))
        except KeyboardInterrupt:
            pass
        except SystemExit as e:
            aviso_grave(e.code)
            if not (MAC and EMPAQUETADO):
                raise SystemExit(1) from None
        except Exception as e:
            logging.exception("fallo al arrancar")
            aviso_grave(f"{type(e).__name__}: {e}")
            if not (MAC and EMPAQUETADO):
                raise SystemExit(1) from None
    if MAC and EMPAQUETADO:
        from nucleo import mac
        mac.corre(trabajo, s)
    else:
        trabajo()


def prepara_salida():
    """Sin terminal (Windows y macOS) no hay dónde escribir: lo que se diga va a un archivo."""
    if EMPAQUETADO and (sys.stdout is None or sys.stderr is None):
        try:
            d = carpetas.del_sistema().registro
            d.mkdir(parents=True, exist_ok=True)
            f = open(d / "radiochat.log", "w", encoding="utf8", buffering=1)
        except OSError:
            f = open(os.devnull, "w")
        sys.stdout, sys.stderr = sys.stdout or f, sys.stderr or f
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")


if __name__ == "__main__":
    prepara_salida()
    main()
