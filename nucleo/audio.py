"""Entrada y salida de audio: tarjeta de sonido real o canal simulado."""
import asyncio
import os
import re
import sys
import time
from pathlib import Path
import numpy as np
from .idioma import _
from .sistema import WINDOWS

BLOQUE = 480          # 40 ms a 12 kHz


def _sd():
    """sounddevice. En el AppImage, con la PortAudio que va dentro."""
    ruta = os.environ.get("RADIOCHAT_PORTAUDIO")
    if ruta and "sounddevice" not in sys.modules:
        import ctypes.util
        busca = ctypes.util.find_library
        ctypes.util.find_library = lambda n: ruta if n == "portaudio" else busca(n)
        try:
            import sounddevice
        finally:
            ctypes.util.find_library = busca
    import sounddevice
    return sounddevice


def _filtro():
    n = np.arange(-48, 49)
    h = np.sinc(n * 2 * 4800 / 48000) * np.hamming(97)
    return (h / h.sum()).astype(np.float32)


class Diezmador:
    """48 kHz -> 12 kHz con filtro antialias; conserva el estado entre bloques."""
    def __init__(self):
        self.h, self.resto = _filtro(), np.zeros(96, np.float32)

    def __call__(self, x):
        x = np.concatenate([self.resto, x])
        self.resto = x[-96:]
        return np.convolve(x, self.h, "valid")[::4]


class CanalSimulado:
    """Une varias estaciones en memoria, en tiempo real y con ruido.

    enlaces[i][j] = SNR en dB con que la estación i oye a la j, o None si no la oye.
    vox: segundos que cada radio sigue transmitiendo, y sorda, al acabar el audio. Como un walkie con VOX.
    """
    def __init__(self, snr=10.0, estaciones=0, vox=0.0):
        self.vox, self.suelta = int(vox * 12000), {}
        self.puntos, self.rng, self.tarea, self.snr = [], np.random.default_rng(), None, snr
        self.enlaces = [[None if i == j else snr for j in range(estaciones)] for i in range(estaciones)]
        self.corta = None                         # pruebas: función(muestra)->bool que silencia

    def punto(self):
        n = len(self.puntos)
        if n >= len(self.enlaces):
            for f in self.enlaces:
                f.append(self.snr)
            self.enlaces.append([self.snr] * n + [None])
        p = AudioSimulado(self)
        self.puntos.append(p)
        return p

    async def corre(self):
        t0, n = time.monotonic(), 0
        while True:
            tx = [p._saca() for p in self.puntos]
            for i, y in enumerate(tx):
                if y is not None:
                    self.suelta[i] = n + self.vox
            for i, p in enumerate(self.puntos):
                x = self.rng.normal(0, 0.02, BLOQUE)
                cuelga = [j for j, h in self.suelta.items() if self.vox and h > n and self.enlaces[i][j] is not None]
                for j, y in enumerate(tx):
                    snr = self.enlaces[i][j]
                    if self.vox and (self.suelta.get(i, 0) > n or any(k != j for k in cuelga)):
                        continue                  # está en transmisión, u otra portadora le tapa a esta
                    if y is not None and i != j and snr is not None and not (self.corta and self.corta(n)):
                        # y es un seno de amplitud 0,5; el ruido se mide en 2500 Hz
                        x += y * 2 * 0.02 * np.sqrt(2 * 2500 / 6000 * 10 ** (snr / 10))
                p.entrada(x.astype(np.float32))
            n += BLOQUE
            await asyncio.sleep(max(0, t0 + n / 12000 - time.monotonic()))

    def cierra(self):
        if self.tarea:
            self.tarea.cancel()


class AudioSimulado:
    fs = 12000

    def __init__(self, canal):
        self.canal, self.cola, self.fin, self.entrada = canal, None, None, lambda x: None

    async def abre(self, entrada):
        self.entrada = entrada
        if not self.canal.tarea:
            self.canal.tarea = asyncio.create_task(self.canal.corre())

    async def cierra(self):
        self.entrada = lambda x: None

    def _saca(self):
        if self.cola is None:
            return None
        x, self.cola = self.cola[:BLOQUE], self.cola[BLOQUE:]
        if not len(self.cola):
            self.cola = None
            self.fin.set()
        return np.pad(x, (0, BLOQUE - len(x)))

    async def emite(self, x):
        self.fin = asyncio.Event()
        self.cola = x
        try:
            await self.fin.wait()
        finally:
            self.cola = None


class AudioTarjeta:
    fs = 48000

    def __init__(self, entrada="", salida="", ajenas=()):
        """Nombres guardados de las tarjetas ('' = la del sistema). ajenas: las que tiene puestas la otra radio."""
        self.disp_e, self.disp_s, self.ajenas, self.flujo = entrada, salida, ajenas, None
        self.clave_e = self.clave_s = ""          # nombres completos de lo que se ha abierto

    @staticmethod
    def _abre(clase, dispositivo, **k):
        """Mono si se puede; algunas interfaces USB solo aceptan estéreo."""
        sd = _sd()
        if WINDOWS:                               # WASAPI solo abre a la frecuencia de la tarjeta si no se le pide esto
            tipo = "input" if clase is sd.InputStream else "output"
            api = sd.query_hostapis(sd.query_devices(dispositivo, tipo)["hostapi"])["name"]
            if "WASAPI" in api:
                k["extra_settings"] = sd.WasapiSettings(auto_convert=True)
        for canales in (1, 2):
            try:
                return clase(samplerate=48000, channels=canales, dtype="float32", device=dispositivo, **k)
            except sd.PortAudioError:
                if canales == 2:
                    raise

    async def abre(self, entrada):
        sd = _sd()
        bucle, diezma = asyncio.get_running_loop(), Diezmador()

        def llega(datos, *_):
            x = datos[:, 0].copy()
            bucle.call_soon_threadsafe(lambda: entrada(diezma(x)))
        t = tarjetas() if self.disp_e or self.disp_s else []
        num, self.clave_e = localiza(self.disp_e, "entrada", self.ajenas, t)
        self.salida, self.clave_s = localiza(self.disp_s, "salida", self.ajenas, t)
        self.flujo = self._abre(sd.InputStream, num, blocksize=1920, callback=llega)
        self.flujo.start()

    async def cierra(self):
        if self.flujo:
            self.flujo.close()
            self.flujo = None

    async def emite(self, x):
        sd = _sd()
        fin, bucle, k = asyncio.Event(), asyncio.get_running_loop(), 0

        def pide(salida, n, *_):
            nonlocal k
            y = x[k:k + n]
            k += n
            salida[:] = 0
            salida[:len(y)] = y[:, None]
            if k >= len(x):
                raise sd.CallbackStop

        def acaba():
            bucle.call_soon_threadsafe(fin.set)
        # finished_callback llega cuando ya ha sonado todo lo pendiente
        f = self._abre(sd.OutputStream, self.salida, callback=pide, finished_callback=acaba)
        try:
            f.start()
            await asyncio.wait_for(fin.wait(), len(x) / 48000 + 5)
        finally:
            f.close()


def _usb(tarjeta):
    """Conector USB en el que está una tarjeta de Linux, como 1-2.4. No cambia aunque cambie su número."""
    try:
        r = os.path.realpath(f"/sys/class/sound/card{tarjeta}/device")
    except OSError:
        return ""
    m = re.findall(r"/(\d+-[\d.]+)(?=[/:]|$)", r)
    return m[-1] if m else ""


def huella_tarjetas():
    """Qué tarjetas hay enchufadas, sin molestar al audio (solo en Linux; en los demás, siempre igual)."""
    try:
        return Path("/proc/asound/cards").read_text("utf8", "replace")
    except OSError:
        return ""


def tarjetas():
    """[dict(num, clave, entrada, salida)]. La clave es el nombre real de la tarjeta más, en Linux, su conector USB:
    así se distinguen dos iguales y da igual que el sistema las numere de otra forma al reiniciar."""
    sd = _sd()
    apis, salida, veces = sd.query_hostapis(), [], {}
    for i, x in enumerate(sd.query_devices()):
        api = apis[x["hostapi"]]["name"]
        if "WDM-KS" in api:                       # acapara la tarjeta y repite las que ya salen por las otras vías
            continue
        nombre, m = x["name"], re.search(r"\s*\(hw:(\d+),(\d+)\)$", x["name"])
        if m:                                     # «USB Audio Device: - (hw:2,0)»: el 2 es lo que cambia
            puerto = _usb(m[1])
            nombre = nombre[:m.start()].rstrip(" :-") + (f" [USB {puerto}]" if puerto else "") + (f" #{m[2]}" if m[2] != "0" else "")
        clave = f"{nombre}, {api}"
        veces[clave] = veces.get(clave, 0) + 1
        if veces[clave] > 1:                      # iguales y sin nada que las distinga: por orden
            clave = f"{nombre} ({veces[clave]}), {api}"
        salida.append(dict(num=i, clave=clave, viejo=f"{x['name']}, {api}", entrada=x["max_input_channels"],
                           salida=x["max_output_channels"]))
    return salida


def _sin_puerto(clave):
    c = re.sub(r" \[USB [\d.-]+\]", "", clave)
    return re.sub(r"[ :-]*\(hw:\d+,(\d+)\)", lambda m: "" if m[1] == "0" else f" #{m[1]}", c)


def localiza(clave, tipo, ajenas=(), lista=None):
    """(número actual, nombre completo) de una tarjeta guardada. Si no está, lo dice: nunca abre otra en su lugar."""
    if not clave:
        return None, ""
    v = [t for t in (tarjetas() if lista is None else lista) if t[tipo]]
    t = next((t for t in v if t["clave"] == clave), None)
    if not t:
        # cambiada de conector, o guardada por una versión anterior: vale si no hay duda de cuál es
        parecidas = [t for t in v if _sin_puerto(t["clave"]) == _sin_puerto(clave) and t["clave"] not in ajenas]
        if len(parecidas) > 1:
            parecidas = [t for t in parecidas if t["viejo"] == clave]
        t = parecidas[0] if len(parecidas) == 1 else None
    if not t:
        raise RuntimeError(_("no está conectada la tarjeta {t}", t=clave.rpartition(", ")[0]))
    return t["num"], t["clave"]


def lista_dispositivos(reinicia=False):
    """Tarjetas y puertos serie, por el nombre con que se guardan."""
    d = dict(entrada=[], salida=[], serie=[])
    try:
        sd = _sd()
        if reinicia:                              # con el audio cerrado: vuelve a buscar tarjetas
            sd._terminate()
            sd._initialize()
        for t in tarjetas():
            for tipo in ("entrada", "salida"):
                if t[tipo]:
                    d[tipo].append(t["clave"])
    except Exception as e:
        d["error"] = _("No se pueden listar las tarjetas de sonido: {e}", e=str(e))
    try:
        from serial.tools import list_ports
        # by-id no cambia al enchufar en otro orden; ttyUSB0 sí. Dos adaptadores iguales comparten by-id: by-path los separa
        fijos = {str(x.resolve()): str(x) for c in ("by-path", "by-id") for x in Path("/dev/serial", c).glob("*")}
        d["serie"] = [dict(puerto=fijos.get(p.device, p.device), nombre=f"{p.device} ({p.description})")
                      for p in list_ports.comports() if p.vid or WINDOWS or "USB" in p.device or "ACM" in p.device]
    except ImportError:
        pass
    return d
