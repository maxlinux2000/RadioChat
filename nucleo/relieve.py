"""Relieve del terreno para la línea de visión: celdas HGT de 1° × 1° (enteros de 16 bits, metros), que se descargan una vez.

Adaptado de la app «Línea de visión» de max (Terrain.java y Store.java). Datos: Terrain Tiles, de Mapzen, en AWS.
Es lo único de RadioChat que sale a Internet, y solo cuando la persona pulsa Descargar.
"""
import base64
import gzip
import logging
import math
import re
import shutil
import ssl
import struct
import threading
import urllib.request
import zlib
from pathlib import Path
import numpy as np
from .comun import VERSION
from .idioma import _

ORIGEN = ("https://elevation-tiles-prod.s3.amazonaws.com/skadi/", "https://elevation-tiles-prod-eu.s3.eu-central-1.amazonaws.com/skadi/")
N, SIN = 3601, -32768                             # muestras por lado, unos 30 m; y el valor de «sin dato»
PESO = N * N * 2
R = 6371000.0
RE_CELDA = re.compile(r"[NS]\d\d[EW]\d{3}")


def nombre(lat, lon):
    return f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}"


def _circulo(a, b):
    """(distancia en m, latitudes, longitudes) sobre el círculo máximo, un punto cada 30 m."""
    p1, l1, p2, l2 = map(math.radians, (*a, *b))
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin((l2 - l1) / 2) ** 2
    w = 2 * math.asin(min(1, math.sqrt(h)))
    f = np.linspace(0, 1, int(max(2, min(5001, math.ceil(w * R / 30) + 1))))
    if w < 1e-9:
        return 0.0, np.full(len(f), a[0]), np.full(len(f), a[1])
    q, s = np.sin((1 - f) * w) / math.sin(w), np.sin(f * w) / math.sin(w)
    x = q * math.cos(p1) * math.cos(l1) + s * math.cos(p2) * math.cos(l2)
    y = q * math.cos(p1) * math.sin(l1) + s * math.cos(p2) * math.sin(l2)
    z = q * math.sin(p1) + s * math.sin(p2)
    return w * R, np.degrees(np.arctan2(z, np.hypot(x, y))), np.degrees(np.arctan2(y, x))


def _trozos(an, al, tipo, datos, *mas):
    def trozo(t, x):
        return struct.pack(">I", len(x)) + t + x + struct.pack(">I", zlib.crc32(t + x))
    return b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", an, al, 8, tipo, 0, 0, 0)) + b"".join(trozo(*m) for m in mas) + \
        trozo(b"IDAT", zlib.compress(datos.tobytes(), 1)) + trozo(b"IEND", b"")


def _png(alfa, gris):
    """PNG de grises con transparencia."""
    al, an = gris.shape
    d = np.zeros((al, 1 + 2 * an), np.uint8)
    d[:, 1::2], d[:, 2::2] = gris, alfa
    return _trozos(an, al, 4, d)


def _png_zonas(v):
    """PNG de cuatro colores: nada, verde, amarillo y rojo."""
    al, an = v.shape
    return _trozos(an, al, 3, np.hstack([np.zeros((al, 1), np.uint8), v]), (b"PLTE", bytes((0, 0, 0, 20, 150, 60, 250, 190, 0, 205, 35, 25))), (b"tRNS", bytes((0, 125, 125, 62))))


class Relieve:
    def __init__(self, carpeta, origen=ORIGEN):
        self.carpeta, self.origen = Path(carpeta), origen
        self.celdas, self.clases, self.cerrojo = {}, {}, threading.Lock()
        self.cola, self.actual, self.hecho, self.error, self.hilo = [], "", 0, "", None

    # -------------------------------------------------------- lectura
    def _celda(self, la, lo):
        n = nombre(la, lo)
        with self.cerrojo:
            if n not in self.celdas:
                f = self.carpeta / f"{n}.hgt"
                try:
                    c = np.memmap(f, ">i2", "r").reshape(N, N) if f.stat().st_size == PESO else None
                except OSError:
                    c = None
                self.celdas[n] = c
            return self.celdas[n]

    def alturas(self, lat, lon):
        """Metros sobre el mar de cada punto; nan donde no hay relieve. Bajo el mar hay fondo marino: cuenta como 0."""
        lat, lon = np.asarray(lat, float), (np.asarray(lon, float) + 180) % 360 - 180
        s, a, o = np.full(lat.shape, np.nan), np.floor(lat).astype(int), np.floor(lon).astype(int)
        for la, lo in {*zip(a.ravel().tolist(), o.ravel().tolist())}:
            c = self._celda(la, lo) if -90 <= la < 90 else None
            if c is None:
                continue
            q = (a == la) & (o == lo)
            y, x = (la + 1 - lat[q]) * (N - 1), (lon[q] - lo) * (N - 1)
            r, k = np.minimum(y.astype(int), N - 2), np.minimum(x.astype(int), N - 2)
            fy, fx = y - r, x - k
            v = np.stack([c[r, k], c[r, k + 1], c[r + 1, k], c[r + 1, k + 1]]).astype(float)
            w = np.stack([(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy]) * (v != SIN)
            t = w.sum(0)
            with np.errstate(all="ignore"):
                s[q] = np.where(t < 1e-9, np.nan, np.maximum(0, (v * w).sum(0) / t))
        return s

    def perfil(self, a, b):
        """dict(d, h) para LOS.analyze, o dict(d, faltan) con las celdas que hay que descargar."""
        d, lat, lon = _circulo(a, b)
        if d > 150_000:
            raise ValueError(_("El trayecto es demasiado largo: el máximo es 150 km"))
        h = self.alturas(lat, lon)
        q = np.isnan(h)
        if q.any():
            c = {nombre(int(x), int(y)) for x, y in zip(np.floor(lat[q]), np.floor(lon[q]))}
            faltan = sorted(x for x in c if not self.tiene(x))
            if faltan:
                return dict(d=d, faltan=faltan)
            h = np.interp(np.arange(len(h)), np.flatnonzero(~q), h[~q]) if not q.all() else np.zeros(len(h))      # huecos del propio dato
        return dict(d=round(d, 1), h=np.round(h, 1).tolist())

    def cima(self, lat, lon, radio=500):
        """El punto más alto a menos de radio metros: [lat, lon, altura]."""
        dy = np.arange(-radio, radio + 1, 15.0)
        la, lo = np.meshgrid(lat + dy / 111_195, lon + dy / (111_195 * max(.05, math.cos(math.radians(lat)))), indexing="ij")
        h = self.alturas(la, lo)
        h[np.hypot(*np.meshgrid(dy, dy, indexing="ij")) > radio] = np.nan
        if np.isnan(h).all():
            raise ValueError(_("Falta el relieve de esa zona"))
        i = np.unravel_index(np.nanargmax(h), h.shape)
        return [float(la[i]), float(lo[i]), round(float(h[i]))]

    def sombra(self, z, x, y):
        """Tesela de 256 × 256 con el relieve sombreado, luz del noroeste. None si no hay datos."""
        s = 256
        lon = (x + (np.arange(-1, s + 1) + .5) / s) / 2 ** z * 360 - 180
        lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + (np.arange(-1, s + 1) + .5) / s) / 2 ** z))))
        h = self.alturas(*np.meshgrid(lat, lon, indexing="ij"))
        nada = np.isnan(h[1:-1, 1:-1])
        if nada.all():
            return None
        h = np.nan_to_num(h)
        m = 40_075_017 / 2 ** z / s * max(.05, math.cos(math.radians(float(lat[s // 2]))))      # metros por punto
        e = max(1, 2 ** ((13 - z) / 3))           # de lejos las pendientes se suavizan: se exageran un poco
        gx, gy = (h[1:-1, 2:] - h[1:-1, :-2]) / (2 * m) * e, (h[2:, 1:-1] - h[:-2, 1:-1]) / (2 * m) * e
        luz = (.707 + .5 * gx + .5 * gy) / np.sqrt(1 + gx * gx + gy * gy) - .707
        alfa = np.clip(np.abs(luz) * np.where(luz < 0, 300, 420), 0, 170).astype(np.uint8)
        alfa[nada] = 0
        return _png(alfa, np.where(luz < 0, 0, 255).astype(np.uint8))

    def cobertura(self, sitios, hb, mhz, km):
        """Qué se ve desde uno o varios sitios [(lat, lon, altura de su antena)], con la misma regla que LOS.analyze, para una antena de
        hb metros en cada punto de alrededor. Con varios, en cada punto cuenta el que mejor llega: así se ven los huecos que quedan.

        dict(png, norte, sur, este, oeste, faltan). Verde: libre el 60 % de la zona de Fresnel. Amarillo: se ve, pero menos libre. Rojo: tapado.
        """
        faltan, hechos, g = set(), [], math.degrees(km * 1000 / R)
        for la, lo, ha in sitios:
            k = (la, lo, ha, hb, mhz, km)
            c, f = self.clases.pop(k, None) or self._clases((la, lo), ha, hb, mhz, km)
            faltan.update(f)
            if c is not None:
                if not f:
                    self.clases[k] = c, f         # añadir otro repetidor no obliga a calcular los de antes
                    while len(self.clases) > 12:
                        self.clases.pop(next(iter(self.clases)))
                hechos.append((la, lo, c))
        faltan = sorted(faltan)
        if not hechos:
            return dict(faltan=faltan)
        # de rumbo y distancia a un cuadro en la proyección del mapa
        def merc(f):
            return math.asinh(math.tan(math.radians(f)))
        cajas = [(min(84.0, la + g), max(-84.0, la - g), lo - an, lo + an) for la, lo, __ in hechos
                 for an in [g / max(.05, math.cos(math.radians(min(84, abs(la) + g))))]]
        ne, su, oe, es = max(c[0] for c in cajas), min(c[1] for c in cajas), min(c[2] for c in cajas), max(c[3] for c in cajas)
        ancho, alto = math.radians(es - oe), merc(ne) - merc(su)
        t = 2200 / max(ancho, alto)
        L, A = max(2, round(ancho * t)), max(2, round(alto * t))
        filas = np.arctan(np.sinh(merc(ne) - (np.arange(A) + .5) / A * alto))
        cols = np.radians(oe) + (np.arange(L) + .5) / L * ancho
        sale = np.zeros((A, L), np.uint8)
        for (la, lo, clase), (n1, s1, o1, e1) in zip(hechos, cajas):
            f = slice(*np.searchsorted(-filas, [-math.radians(n1), -math.radians(s1)]))
            c = slice(*np.searchsorted(cols, [math.radians(o1), math.radians(e1)]))
            v = self._en_plano(clase, math.radians(la), filas[f, None], cols[None, c] - math.radians(lo), km)
            antes = sale[f, c]
            sale[f, c] = np.where((v > 0) & ((antes == 0) | (v < antes)), v, antes)
        return dict(faltan=faltan, png="data:image/png;base64," + base64.b64encode(_png_zonas(sale)).decode(), norte=ne, sur=su, oeste=oe, este=es)

    @staticmethod
    def _en_plano(clase, la, p, q, km):
        rayos, n = clase.shape[0], clase.shape[1] - 1
        dist = 2 * R * np.arcsin(np.sqrt(np.sin((p - la) / 2) ** 2 + math.cos(la) * np.cos(p) * np.sin(q / 2) ** 2))
        rumbo = np.arctan2(np.sin(q) * np.cos(p), math.cos(la) * np.sin(p) - math.sin(la) * np.cos(p) * np.cos(q))
        v = clase[np.round(rumbo / (2 * np.pi) * rayos).astype(int) % rayos, np.minimum(np.round(dist / (km * 1000 / n)).astype(int), n)]
        v[dist > km * 1000] = 0
        return v

    def _clases(self, a, ha, hb, mhz, km):
        """(tabla de rumbo y distancia: 1 bien, 2 justo, 3 tapado y 0 no se sabe; celdas que faltan). Tabla None si falta el propio sitio."""
        n, rayos, k2r = 800, 1440, 2 * 4 / 3 * R
        paso = km * 1000 / n
        d = np.arange(n + 1) * paso
        la, lo = math.radians(a[0]), math.radians(a[1])
        sub = max(1, math.ceil(paso / 30))        # entre muestra y muestra cuenta lo más alto
        dd = np.arange(-(sub // 2), n * sub + sub - sub // 2) * paso / sub / R
        az = np.arange(rayos)[:, None] * 2 * np.pi / rayos
        y = np.arcsin(np.clip(math.sin(la) * np.cos(dd) + math.cos(la) * np.sin(dd) * np.cos(az), -1, 1))
        x = lo + np.arctan2(np.sin(az) * np.sin(dd) * math.cos(la), np.cos(dd) - math.sin(la) * np.sin(y))
        y, x = np.degrees(y), np.degrees(x)
        h = self.alturas(y, x).reshape(rayos, n + 1, sub)
        sin = np.isnan(h[:, :, sub // 2])
        faltan = sorted(c for c in {nombre(int(p), int((q + 180) % 360 - 180)) for p, q in {*zip(np.floor(y).ravel().astype(int).tolist(), np.floor(x).ravel().astype(int).tolist())}}
                        if not self.tiene(c))
        if sin[0, 0]:
            return None, faltan
        h = np.nan_to_num(h)
        suelo, alto = h[:, :, sub // 2].astype(np.float32), h.max(2).astype(np.float32)
        alto[:, 0] = suelo[:, 0]
        d = d.astype(np.float32)
        curva, za = d * d / k2r, float(suelo[0, 0]) + ha
        lam = 299.792458 / mhz
        clase = np.zeros((rayos, n + 1), np.uint8)
        clase[:, :2] = 1
        for r in range(0, rayos, 120):            # por trozos: caben en la memoria rápida del procesador
            # alturas con la curvatura ya restada: la visual sigue siendo una recta y basta con comparar pendientes
            t = (alto[r:r + 120, 1:] - curva[1:] - za) / d[1:]
            zb = (suelo[r:r + 120] + hb - curva - za) / np.maximum(d, 1)
            for j in range(2, n + 1, 2):
                i = d[1:j]
                c = (zb[:, j:j + 1] - t[:, :j - 1]) * i        # margen en cada punto del trayecto
                tapa = c.min(1) < 0
                justo = (c < .6 * np.sqrt(lam * i * (1 - i / d[j]))).any(1)
                clase[r:r + 120, j] = np.where(tapa, 3, np.where(justo, 2, 1))
        clase[:, 3::2] = clase[:, 2:-1:2]
        clase[sin] = 0
        clase[np.maximum.accumulate(sin, 1)] = 0  # más allá de un hueco no se sabe
        return clase, faltan

    # -------------------------------------------------------- descarga
    def tiene(self, c):
        return (self.carpeta / f"{c}.hgt").exists()

    def estado(self):
        v = sorted(f.stem for f in self.carpeta.glob("*.hgt")) if self.carpeta.exists() else []
        return dict(celdas=v, mb=round(len(v) * PESO / 1e6), cola=len(self.cola) + bool(self.actual), actual=self.actual,
                    hecho=round(self.hecho * 100), error=self.error)

    def baja(self, celdas):
        v = [c for c in dict.fromkeys(celdas) if RE_CELDA.fullmatch(c) and not self.tiene(c)]
        if len(v) > 12:
            raise ValueError(_("Son demasiadas zonas de una vez: acércate más en el mapa"))
        self.carpeta.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.carpeta).free < len(v) * PESO * 1.6 + 5e7:
            raise ValueError(_("No hay espacio suficiente en el disco: hacen falta {n} MB", n=round(len(v) * PESO * 1.6 / 1e6 + 50)))
        self.error = ""
        with self.cerrojo:
            self.cola += [c for c in v if c not in self.cola and c != self.actual]
            if self.cola and not self.hilo:
                self.hilo = threading.Thread(target=self._corre, name="relieve", daemon=True)
                self.hilo.start()

    def cancela(self):
        with self.cerrojo:
            self.cola.clear()
            self.actual = ""

    def borra(self):
        self.cancela()
        with self.cerrojo:
            self.celdas.clear()
            self.clases.clear()
        for f in self.carpeta.glob("*.hgt"):
            try:
                f.unlink()
            except OSError:                       # en Windows, si aún la usa alguien
                pass

    def _corre(self):
        while True:
            with self.cerrojo:
                if not self.cola:
                    self.actual, self.hilo = "", None
                    return
                c, self.hecho = self.cola.pop(0), 0
                self.actual = c
            try:
                self._baja_una(c)
            except Exception as e:
                logging.warning("relieve %s: %s", c, e)
                self.error = _("No se pudo descargar el relieve {c}: {e}", c=c, e=str(getattr(e, "reason", "") or e))
                self.cancela()

    def _baja_una(self, c):
        for i, o in enumerate(self.origen):
            try:
                return self._de(o, c)
            except (OSError, EOFError, zlib.error, ValueError):
                if i == len(self.origen) - 1:
                    raise

    def _de(self, origen, c):
        q = urllib.request.Request(f"{origen}{c[:3]}/{c}.hgt.gz", headers={"User-Agent": f"RadioChat/{VERSION}"})
        gz, tmp = self.carpeta / f"{c}.gz.tmp", self.carpeta / f"{c}.tmp"
        try:
            with urllib.request.urlopen(q, timeout=30, context=_certificados()) as r, open(gz, "wb") as f:
                total, n = int(r.headers.get("Content-Length") or 11e6), 0
                while b := r.read(65536):
                    if self.actual != c:          # cancelada
                        return
                    f.write(b)
                    n += len(b)
                    self.hecho = min(.99, n / total)
            with gzip.open(gz) as e, open(tmp, "wb") as f:
                shutil.copyfileobj(e, f, 1 << 20)
            if tmp.stat().st_size != PESO:
                raise ValueError(_("el archivo no es válido"))
            with self.cerrojo:
                tmp.replace(self.carpeta / f"{c}.hgt")
                self.celdas.pop(c, None)
        finally:
            for f in (gz, tmp):
                f.unlink(missing_ok=True)


def _certificados():
    """Los del sistema más los de certifi: el Python empaquetado no siempre encuentra los primeros."""
    c = ssl.create_default_context()
    try:
        import certifi
        c.load_verify_locations(certifi.where())
    except (ImportError, OSError):
        pass
    return c
