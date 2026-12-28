"""Avisos de AEMET por radio, preguntando al servidor mcp-meteo de este mismo ordenador. Sin IA de por medio.

Lee la capa que mcp-meteo anuncia en su mcp.json, con las zonas oficiales, las horas y hasta dónde vigila.
Regla de la casa: «sin avisos» solo se dice con datos recientes y dentro de la zona vigilada. Si no, NO SE SABE.
"""
import asyncio
import json
import logging
import math
import os
import re
import signal
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import ProxyHandler, build_opener

from .comun import TODOS
from .escritorio import entorno
from .idioma import _
from .sistema import WINDOWS

log = logging.getLogger("radiochat")
RE_PIDE = re.compile(r"^METEO\?(?:\s+(\S+))?(?:\s+±\d+ M)?$")
RE_ZONA = re.compile(r"^[A-R]{2}[0-9]{2}[A-X]{2}(?:[0-9]{2}(?:[A-X]{2})?)?$")
HORAS = 24            # con cuánta antelación se cuenta un aviso
CERCA_COSTA = 5       # km. Las zonas costeras son de mar: quien está en la playa cae fuera por poco
CADA = 3600           # s entre recordatorios mientras dure el aviso
OCTETOS = 120         # lo que cabe seguro en un paquete de cualquier modo
RESTO = 13            # «+3 más.» en cualquier idioma
NIVELES = {"amarillo": 1, "naranja": 2, "rojo": 3}


class NoSeSabe(Exception):
    """No se puede afirmar nada. El texto dice por qué."""


def _nivel(n):
    return {"amarillo": _("AMARILLO"), "naranja": _("NARANJA"), "rojo": _("ROJO")}[n]


def _fenomeno(p):
    return {"PR": _("lluvias"), "NE": _("nevadas"), "VI": _("viento"), "TO": _("tormentas"), "AT": _("calor"), "BT": _("frío"),
            "CO": _("costeros"), "VS": _("polvo"), "AL": _("aludes"), "GA": _("galernas"), "RI": _("rissagues"),
            "NI": _("niebla"), "DH": _("deshielo")}.get(p.get("phenomenon"), str(p.get("phenomenon_name") or "?").lower())


# ------------------------------------------------------------ zonas
def caja(z):
    """Casilla de 6, 8 o 10 caracteres -> (sur, oeste, norte, este)."""
    if not RE_ZONA.match(z):
        raise ValueError(z)
    lon, lat, a, h = -180.0, -90.0, 20.0, 10.0
    for i in range(0, len(z), 2):
        base = 48 if z[i].isdigit() else 65
        if i:
            n = 10 if z[i].isdigit() else 24
            a, h = a / n, h / n
        lon, lat = lon + (ord(z[i]) - base) * a, lat + (ord(z[i + 1]) - base) * h
    return lat, lon, lat + h, lon + a


def _dentro(lon, lat, anillo):
    d, (xj, yj) = False, anillo[-1][:2]
    for xi, yi in (p[:2] for p in anillo):
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            d = not d
        xj, yj = xi, yi
    return d


def _km(lon, lat, anillo):
    """Distancia al borde, en plano: de sobra para unos pocos kilómetros."""
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.57
    p, menor = [((x[0] - lon) * kx, (x[1] - lat) * ky) for x in anillo], 1e9
    for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]):
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, -(ax * dx + ay * dy) / ((dx * dx + dy * dy) or 1)))
        menor = min(menor, math.hypot(ax + t * dx, ay + t * dy))
    return menor


def _toca(f, puntos):
    costa = f["properties"].get("coastal") or f["properties"].get("phenomenon") == "CO"
    anillos = [p[0] for p in f["geometry"]["coordinates"] if p and p[0]]
    return any(_dentro(x, y, a) or (costa and _km(x, y, a) <= CERCA_COSTA) for a in anillos for y, x in puntos)


def _hora(t):
    d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def busca(capa, zona, ahora=None):
    """(avisos que tocan esa casilla, el más grave primero, y hora del dato). Lanza NoSeSabe si no se puede asegurar que no haya."""
    ahora = ahora or datetime.now(timezone.utc)
    try:
        dato = _hora(capa["checked"])
    except (KeyError, ValueError):
        raise NoSeSabe(_("sin datos de AEMET")) from None
    viejo = ahora - dato > timedelta(minutes=float(capa.get("max_age_min") or 60))
    s, o, n, e = caja(zona)
    puntos = [((s + n) / 2, (o + e) / 2), (s, o), (s, e), (n, o), (n, e)]
    hay, raro = [], False
    for f in capa.get("features") or []:
        try:
            p = f["properties"]
            fin, ini = _hora(p["expires"]), _hora(p.get("onset") or p["expires"])
            if fin > ahora and ini <= ahora + timedelta(hours=HORAS) and _toca(f, puntos):
                NIVELES[p["level"]]
                hay.append(p)
        except (KeyError, TypeError, ValueError, IndexError):
            raro = True                           # un aviso que no se entiende: no se puede decir que no haya
    hay.sort(key=lambda p: (-NIVELES[p["level"]], _hora(p.get("onset") or p["expires"])))
    if not hay:
        if viejo:
            raise NoSeSabe(_("los datos son viejos, del {f}", f=dato.astimezone().strftime("%d/%m %H:%M")))
        if raro:
            raise NoSeSabe(_("hay avisos que no se entienden"))
        y, x = puntos[0]
        if not any(c[0] <= x <= c[2] and c[1] <= y <= c[3] for c in capa.get("coverage") or []):
            raise NoSeSabe(_("ese punto está fuera de la zona vigilada"))
    return hay, dato


# ------------------------------------------------------------ textos: cortos, para que quepan en un paquete
def _cuando(p, ahora):
    ini, fin = _hora(p.get("onset") or p["expires"]), _hora(p["expires"])
    ini, hoy = ini.astimezone(fin.tzinfo), ahora.astimezone(fin.tzinfo).date()

    def h(d, ref):
        return d.strftime("%H:%M" if d.date() == ref else "%d/%m %H:%M")
    if ini <= ahora:
        return _("hasta {h}", h=h(fin, hoy))
    return h(ini, hoy) + "-" + h(fin, ini.date())


def corta(hay, dato, ahora=None):
    """Lo mínimo: por JS8Call cada trama son 15 segundos."""
    ahora, pie = ahora or datetime.now(timezone.utc), " AEMET " + dato.astimezone().strftime("%H:%M")
    if not hay:
        return "METEO: " + _("sin avisos oficiales aquí") + pie
    p = hay[0]
    return f"METEO: {_nivel(p['level'])} {_fenomeno(p)} {_cuando(p, ahora)}" + (f" +{len(hay) - 1}" if len(hay) > 1 else "") + pie


def _corta(t, octetos):
    b = t.encode()
    return t if len(b) <= octetos else b[:max(0, octetos - 3)].decode("utf8", "ignore").rstrip(" ,.-") + "…"


def frase(hay, dato, ahora=None):
    """El aviso más grave entero; de los demás, los que quepan."""
    ahora, pie = ahora or datetime.now(timezone.utc), " AEMET " + dato.astimezone().strftime("%d/%m %H:%M")
    if not hay:
        return "METEO: " + _("sin avisos oficiales aquí en {n} h. Si ves tormenta, ponte a cubierto.", n=HORAS) + pie
    p = hay[0]
    a, z = f"METEO: {_nivel(p['level'])} {_fenomeno(p)}", _cuando(p, ahora)
    zona = " ".join(str(p.get("area") or "").split()).replace(" - ", "-")
    resto = [f"{_nivel(q['level'])} {_fenomeno(q)} {_cuando(q, ahora)}" for q in hay[1:]]
    resto = [r for r in dict.fromkeys(resto) if r != f"{_nivel(p['level'])} {_fenomeno(p)} {z}"]
    reserva = len(pie.encode()) + (RESTO if resto else 0)
    t = a + (", " + _corta(zona, OCTETOS - reserva - len((a + z).encode()) - 5) if zona else "") + ", " + z + "."
    for i, r in enumerate(resto):
        quedan = len(resto) - i - 1
        if len((t + " " + r + "." + pie).encode()) + (RESTO if quedan else 0) > OCTETOS:
            t += " " + _("+{n} más.", n=quedan + 1)
            break
        t += " " + r + "."
    return t + pie


def no_se_sabe(x):
    return _corta("METEO: " + _("NO SE SABE si hay avisos:") + f" {x}", OCTETOS)


# ------------------------------------------------------------ el servidor
class Servidor:
    """mcp-meteo en su carpeta de KASAII. Si no está en marcha lo arranca, y al salir para solo el que arrancó."""

    def __init__(self, carpeta=None):
        self.fija, self.proceso, self.cerrojo = carpeta, None, None

    @property
    def carpeta(self):
        return Path(self.fija or Path(os.environ.get("IA_DIR") or Path.home() / "IA") / "MCP" / "meteo")

    def _pide(self, url):
        u = urlparse(url)
        if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("solo este ordenador: " + url)
        with build_opener(ProxyHandler({})).open(url, timeout=5) as r:
            return json.loads(r.read(40 * 1024 ** 2))

    def _ficha(self):
        try:
            d = json.loads((self.carpeta / "mcp.json").read_text("utf8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _capa(self):
        """La capa, o None si no contesta. El puerto cambia de un arranque a otro: se mira siempre en mcp.json."""
        f = self._ficha()
        try:
            url = next(c["url"] for c in f.get("layers") or [] if c.get("id") == "meteo-alerts")
            u = urlparse(url)
            if self._pide(f"{u.scheme}://{u.netloc}/health").get("server") != "mcp-meteo":
                return None                       # ese puerto lo tiene ahora otro programa
            return self._pide(url)
        except (StopIteration, OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    def _arranca(self):
        guion = self.carpeta / ("start-mcp-meteo.bat" if WINDOWS else "start-mcp-meteo.sh")
        if not guion.is_file():
            raise NoSeSabe(_("mcp-meteo no está instalado"))
        if self._ficha().get("enabled") is False:
            raise NoSeSabe(_("mcp-meteo está desactivado en KASAII"))
        if self.proceso and self.proceso.poll() is None:
            return
        log.info("arranca mcp-meteo")
        extra = dict(creationflags=subprocess.CREATE_NO_WINDOW) if WINDOWS else dict(start_new_session=True)
        self.proceso = subprocess.Popen(["cmd", "/c", str(guion)] if WINDOWS else ["sh", str(guion)], cwd=self.carpeta, env=entorno(),
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **extra)

    @staticmethod
    def _reciente(c):
        try:
            return datetime.now(timezone.utc) - _hora(c["checked"]) <= timedelta(minutes=float(c.get("max_age_min") or 60))
        except (KeyError, ValueError, TypeError):
            return False

    async def capa(self, espera=45):
        """Con datos frescos si se puede: recién arrancado tarda unos segundos en descargarlos."""
        self.cerrojo = self.cerrojo or asyncio.Lock()
        async with self.cerrojo:
            c = await asyncio.to_thread(self._capa)
            if c is not None and self._reciente(c):
                return c
            if c is None:
                try:
                    await asyncio.to_thread(self._arranca)
                except OSError as x:
                    log.warning("mcp-meteo no arranca: %s", x)
                    raise NoSeSabe(_("mcp-meteo no contesta")) from None
            fin = time.monotonic() + espera
            while time.monotonic() < fin:
                await asyncio.sleep(1)
                n = await asyncio.to_thread(self._capa)
                c = n if n is not None else c
                if c is not None and self._reciente(c):
                    return c
            if c is None:
                raise NoSeSabe(_("mcp-meteo no contesta"))
            return c                              # viejos: sirven para avisar, nunca para decir que no hay

    def para(self):
        p, self.proceso = self.proceso, None
        if not p or p.poll() is not None:
            return
        try:
            if WINDOWS:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, timeout=10,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                os.killpg(p.pid, signal.SIGTERM)
            p.wait(5)
        except (OSError, subprocess.SubprocessError) as x:
            log.warning("mcp-meteo no se para: %s", x)


SERVIDOR = Servidor()


# ------------------------------------------------------------ la estación
class Meteo:
    def __init__(self, est, servidor=None):
        self.est, self.servidor = est, servidor or SERVIDOR
        self.dicho, self.cuando = None, 0         # lo último que se avisó a todos, y a qué hora

    async def _mira(self, zona):
        hay, dato = await asyncio.to_thread(busca, await self.servidor.capa(), zona)
        return hay, frase(hay, dato), corta(hay, dato)

    async def consulta(self, zona, breve=False):
        if not RE_ZONA.match(zona):
            return "METEO: " + _("falta tu posición. Mándala así: METEO? IN80DK")
        try:
            return (await self._mira(zona))[2 if breve else 1]
        except NoSeSabe as x:
            return no_se_sabe(x)
        except Exception:                         # nunca callarse: quien pregunta entendería que no pasa nada
            log.exception("consulta del tiempo")
            return no_se_sabe(_("fallo del programa"))

    def pide(self, de, texto, red):
        """¿Es una consulta del tiempo? Entonces la contesta en cuanto sepa algo."""
        m = RE_PIDE.match(texto.strip().upper())
        if not m:
            return False
        if self.est.cfg["contesta"] and self.est.puede_contestar(de):
            z = m[1] or next((f["localizador"] for f in self.est.bd.execute(
                "select localizador from contactos where indicativo=?", (de,))), None) or ""
            self.est.tarea(self._contesta(de, z, red))
        return True

    async def _contesta(self, de, zona, red):
        self.est.manda(de, await self.consulta(zona, red == "js8"), auto=1, red=red)

    async def vigila(self):
        """Avisa a todos cuando hay mal tiempo en la zona propia: al aparecer, al cambiar y cada hora mientras dure."""
        while True:
            try:
                await self.repasa()
            except NoSeSabe as x:
                log.info("tiempo: %s", x)         # no se transmite: ni alarma ni tranquiliza
            except Exception:
                log.exception("vigilancia del tiempo")
            await asyncio.sleep(60)

    async def repasa(self, ahora=None):
        c, ahora = self.est.cfg, ahora or time.monotonic()
        if not (c["meteo"] and c["localizador"] and self.est.yo) or self.est.mando.parado:
            self.dicho = None
            return
        hay, texto, breve = await self._mira(c["localizador"])
        firma = sorted((p["level"], str(p.get("phenomenon")), str(p.get("zone")), p["expires"]) for p in hay)
        if firma == (self.dicho or []) and not (firma and ahora - self.cuando >= CADA):
            return
        if not firma:
            texto = "METEO: " + _("FIN DEL AVISO. Ya no hay avisos oficiales aquí.") + texto[texto.rindex(" AEMET "):]
            breve = "METEO: " + _("FIN DEL AVISO.") + breve[breve.rindex(" AEMET "):]
        self.dicho, self.cuando = firma, ahora
        for m in self.est.modos.values():
            if m.activo and any(q[0] == "METEO?" for q in m.preguntas):
                self.est.manda(TODOS, breve if m.clave == "js8" else texto, auto=1, red=m.clave)
