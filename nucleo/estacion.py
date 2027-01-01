"""Una estación: audio, PTT, base de datos, turnos de emisión y datos para la web.

No sabe nada de ningún protocolo: de eso se ocupan los módulos de modos/.
"""
import asyncio
import contextlib
import json
import logging
import sqlite3
import time
from pathlib import Path
import modos
from .audio import huella_tarjetas, lista_dispositivos
from .comun import MAX_APUNTE, MAX_NOTA, MAX_TEXTO, NOTAS, RE_LOCALIZADOR, TODOS, VERSION, VIGENCIA, distancia_km, grupo_valido, indicativo_valido
from .idioma import _
from . import copia, partes
from .carpetas import escribe
from .mando import Mando
from .meteo import Meteo
from .puente import Puente
from .radio import Parado, Radio  # noqa: F401  (Parado lo usa radiochat.py)

log = logging.getLogger("radiochat")
MODOS = modos.carga()
RADIO = dict(audio_e="", audio_s="", nivel=50, ptt="vox", ptt_puerto="", ptt_linea="rts", rigctld="127.0.0.1:4532",
             previo_ms=300)
# el VOX de un walkie tarda en abrir más que el de una emisora
RADIO2 = {**RADIO, "previo_ms": 600, "activa": 0, "red": "rattlegram"}
POR_DEFECTO = dict(**RADIO, indicativo="", localizador="", info="", grupos="", red1="", puente=0,
                   anuncio_min=15, reenvio=1, contesta=1, meteo=0, caduca_h=72, red=MODOS[0].clave,
                   fondo="radio", fondo_v=0,
                   mando="", mando_n=0, parado=0, llaves={})       # fondo de las conversaciones; fondo_v > 0: hay imagen propia


def completa_config(c):
    """Valores que falten, y ajustes de versiones anteriores a los modos por módulos."""
    d = {k: c.get(k, v) for k, v in POR_DEFECTO.items()}
    viejo = {"chat": {"velocidad": c.get("modo")},
             "js8": {"velocidad": c.get("js8_modo"), "confirma": c.get("js8_msg"), "hz": c.get("js8_hz")}}
    puestos = c.get("modos") or viejo
    d["modos"] = {}
    for m in MODOS:
        p = puestos.get(m.clave) or {}
        if m.clave == "js8" and p.get("hb") is None and c.get("anuncio_min") is not None:
            n = int(c["anuncio_min"] or 0)        # hasta la 0.19 mandaba el ajuste general: se respeta el que hubiera
            p = {**p, "hb": str(n) if str(n) in dict(next(a for a in m.ajustes if a.clave == "hb").opciones) else "n", "hb_n": n or 20}
        d["modos"][m.clave] = {a.clave: a.defecto if p.get(a.clave) is None else p[a.clave] for a in m.ajustes}
    claves = list(d["modos"])
    if d["red"] not in claves:
        d["red"] = claves[0]
    d["radio2"] = {k: (c.get("radio2") or {}).get(k, v) for k, v in RADIO2.items()}
    r2 = d["radio2"]
    if r2["red"] not in claves:
        r2["red"] = claves[-1]
    if len(claves) < 2:
        r2["activa"] = 0
    # red: en qué modo se escribe. red1: con cuál transmite la primera radio; la segunda tiene siempre el suyo
    if d["red"] != r2["red"] or not r2["activa"]:
        d["red1"] = d["red"]
    elif d["red1"] not in claves or d["red1"] == r2["red"]:
        d["red1"] = next(x for x in claves if x != r2["red"])
    return d


def valida_config(c):
    """Devuelve la configuración limpia o lanza ValueError con un texto para la persona."""
    if c.get("red") is not None and c["red"] not in [m.clave for m in MODOS]:
        raise ValueError(_("Ese modo no está instalado"))
    d = completa_config(c)
    d["indicativo"] = str(d["indicativo"]).strip().upper()
    d["localizador"] = str(d["localizador"]).strip().upper()
    d["info"] = str(d["info"]).strip()
    if not indicativo_valido(d["indicativo"]):
        raise ValueError(_("El nombre debe tener de 3 a 9 letras y cifras, por ejemplo 30XYZ123"))
    if d["localizador"] and not RE_LOCALIZADOR.match(d["localizador"]):
        raise ValueError(_("La zona debe tener 6 caracteres, por ejemplo IN80DK"))
    if len(d["info"]) > 100:
        raise ValueError(_("El texto de INFO admite 100 caracteres como máximo"))
    g = ["@" + x.lstrip("@") for x in str(d["grupos"]).upper().replace(",", " ").split()]
    mal = [x for x in g if not grupo_valido(x)]
    if mal:
        raise ValueError(_("Grupo no válido: {g}. Usa de 2 a 8 letras o cifras, por ejemplo @MADRID", g=mal[0]))
    d["grupos"] = " ".join(dict.fromkeys(g))
    if d["fondo"] not in ("radio", "propio", "liso"):
        d["fondo"] = "radio"
    r2 = d["radio2"]
    try:
        r2["activa"] = int(bool(int(r2["activa"] or 0)))
        for r in (d, r2) if r2["activa"] else (d,):
            if r["ptt"] not in ("vox", "serie", "rigctld") or r["ptt_linea"] not in ("rts", "dtr", "ambas"):
                raise ValueError(_("Hay una opción no válida"))
            if r["ptt"] == "serie" and not r["ptt_puerto"]:
                raise ValueError(_("Elige el puerto serie del PTT"))
        if r2["activa"] and r2["ptt"] == d["ptt"] == "serie" and r2["ptt_puerto"] == d["ptt_puerto"]:
            raise ValueError(_("Las dos radios no pueden usar el mismo puerto de PTT"))
        if r2["activa"] and not (r2["audio_e"] and r2["audio_s"]) and not c.get("simulado"):
            raise ValueError(_("Elige las dos tarjetas de audio de la segunda radio, la de entrada y la de salida"))
        if r2["activa"] and (d["audio_s"] == r2["audio_s"] or d["audio_e"] == r2["audio_e"]) and not c.get("simulado"):
            raise ValueError(_("Las dos radios no pueden usar la misma tarjeta de audio. Elige una para cada una"))
        for r in (d, r2):
            for k, a, b in (("nivel", 1, 100), ("previo_ms", 0, 2000)):
                r[k] = min(b, max(a, int(r[k])))
        for k, a, b in (("anuncio_min", 0, 240), ("reenvio", 0, 1), ("contesta", 0, 1), ("meteo", 0, 1), ("caduca_h", 1, 168), ("puente", 0, 1)):
            d[k] = min(b, max(a, int(d[k])))
        for m in MODOS:
            for x in m.ajustes:
                d["modos"][m.clave][x.clave] = x.limpia(d["modos"][m.clave][x.clave])
    except TypeError:
        raise ValueError(_("Hay un número no válido")) from None
    except ValueError as e:
        raise ValueError(_("Hay un número no válido") if "invalid literal" in str(e) else str(e)) from None
    if d["meteo"] and not d["localizador"]:
        raise ValueError(_("Para avisar del mal tiempo hace falta tu zona"))
    if 0 < d["anuncio_min"] < 5:
        d["anuncio_min"] = 5
    return d


class Estacion:
    def __init__(self, carpeta, avisa, audio=None, agil=False, ajustes=None):
        self.carpeta = Path(carpeta)
        self.carpeta.mkdir(parents=True, exist_ok=True)
        # audio simulado: uno para todo, o {"cb": ..., "pmr": ...}. None: las tarjetas de verdad
        self.avisa, self.simulado = avisa, audio
        # en el laboratorio los cambios se difunden enseguida; en el aire, cada 5 min como mucho
        self.pausa_anuncio, self.retraso_anuncio = (12, (2, 8)) if agil else (300, (15, 60))
        self.ajustes = Path(ajustes or carpeta)  # va aparte porque lleva claves
        f = self.ajustes / "config.json"
        self.cfg = completa_config(json.loads(f.read_text("utf8")) if f.exists() else {})
        self.bd = sqlite3.connect(self.carpeta / "radiochat.db", check_same_thread=False)
        self.bd.row_factory = sqlite3.Row
        self.bd.executescript("""
            create table if not exists mensajes(n integer primary key, tipo text default 'msg', otro text, mio int,
                texto text, hora real, estado text, modo text, snr real, ident int, autor text, leido int default 0,
                via text, saltos int default 0, previo text, ultimo real default 0, intentos int default 0,
                auto int default 0, red text default 'chat');
            create table if not exists contactos(indicativo text primary key, localizador text, oido real, snr real,
                modo text, desvio real, red text default 'chat');
            create table if not exists enlaces(vecino text, estacion text, saltos int, hora real, red text,
                primary key(vecino, estacion, red));
            create table if not exists puente(n integer primary key, red text, autor text, ref text);
            create table if not exists actividad(n integer primary key autoincrement, hora real, red text, tipo text, de text, texto text, num int, snr real);
            create table if not exists vistos(clave text primary key, hora real);
            update mensajes set estado='cola' where estado='enviando';""")
        for tabla in ("mensajes", "contactos"):   # bases de datos de versiones anteriores
            if "red" not in [c["name"] for c in self.bd.execute(f"pragma table_info({tabla})")]:
                self.bd.execute(f"alter table {tabla} add column red text default 'chat'")
        # la agenda son los contactos: nota propia, y cuándo y por quién se supo de las que no oímos
        hay = [c["name"] for c in self.bd.execute("pragma table_info(contactos)")]
        for col, tipo in (("nota", "text default ''"), ("sabida", "real"), ("por", "text")):
            if col not in hay:
                self.bd.execute(f"alter table contactos add column {col} {tipo}")
        self.bd.commit()
        self.ult_contactos = None
        self.ajena = {}                           # estación -> (hora, modo) si no es del modo elegido
        self.contestadas = {}                     # estación -> horas de respuestas automáticas
        self.tareas = set()
        self.radios = [Radio(self, 0)]
        self.modos = {m.clave: m(self.radios[0]) for m in MODOS}
        self.puente, self.mando, self.meteo = Puente(self), Mando(self), Meteo(self)
        self._reparte()

    def __getattr__(self, nombre):
        """Lo propio de una radio, pedido a la estación, es de la principal."""
        r = self.__dict__.get("radios")
        if r and not nombre.startswith("__") and (nombre in r[0].__dict__ or hasattr(Radio, nombre)):
            return getattr(r[0], nombre)
        raise AttributeError(nombre)

    def red_de(self, n):
        """Modo con el que transmite cada radio."""
        if n:
            return self.cfg["radio2"]["red"]
        return self.cfg["red1"] if self.cfg["radio2"]["activa"] else self.cfg["red"]

    def _reparte(self):
        """Pone cada modo en su radio y crea la segunda si hace falta. Devuelve la que sobre, para pararla."""
        r2, sobra = self.cfg["radio2"], None
        if r2["activa"] and len(self.radios) < 2:
            self.radios.append(Radio(self, 1))
        elif not r2["activa"] and len(self.radios) > 1:
            sobra = self.radios.pop()
        for m in self.modos.values():
            r = self.radios[-1] if m.clave == r2["red"] else self.radios[0]
            if m.est is not r:
                m.est = r
                m.reinicia()
        return sobra

    @property
    def yo(self):
        return self.cfg["indicativo"]

    @property
    def grupos(self):
        return self.cfg["grupos"].split()

    @property
    def reenvia(self):
        """Lleva mensajes de otros, y no se le ha dicho desde el mando a distancia que pare."""
        return self.cfg["reenvio"] and not self.mando.parado

    @property
    def elegido(self):
        """El modo en el que escribe la persona."""
        return self.modos[self.cfg["red"]]

    # -------------------------------------------------------- arranque
    async def arranca(self):
        self._reparte()                           # la configuración puede haber cambiado desde que se creó
        self.tarea(self._estado())
        for r in self.radios:
            await r.arranca()
        if not self.simulado:
            self.tarea(self._vigila_tarjetas())
            self.tarea(self.meteo.vigila())

    def tarea(self, c):
        t = asyncio.create_task(c)
        self.tareas.add(t)

        def fin(t):
            self.tareas.discard(t)
            if not t.cancelled() and t.exception():
                log.error("fallo interno: %s", t.exception())
        t.add_done_callback(fin)
        return t

    async def dispositivos(self, busca):
        if not busca or self.simulado:
            return await asyncio.to_thread(lista_dispositivos)
        async with contextlib.AsyncExitStack() as pila:
            for r in self.radios:                 # PortAudio es una para todas: hay que cerrarlas a la vez
                await pila.enter_async_context(r.antena)
            for r in self.radios:
                if r.audio:
                    await r.audio.cierra()
            d = await asyncio.to_thread(lista_dispositivos, True)
            for r in self.radios:
                await r.abre_audio()
        return d

    async def _vigila_tarjetas(self):
        """Si una radio se queda sin audio y las tarjetas enchufadas cambian, las vuelve a buscar."""
        vistas, cambio = huella_tarjetas(), False
        while True:
            await asyncio.sleep(3)
            h = huella_tarjetas()
            if h != vistas:
                vistas, cambio = h, True
                continue                          # que el sistema termine de prepararla
            if cambio and any(r.sorda() for r in self.radios):
                cambio = False
                await self.dispositivos(True)

    def recuerda_tarjetas(self, radio):
        """Guarda el nombre completo de la tarjeta abierta: vale aunque el sistema le cambie el número."""
        a, c = radio.audio, radio.c
        nuevo = {k: v for k, v in (("audio_e", getattr(a, "clave_e", "")), ("audio_s", getattr(a, "clave_s", "")))
                 if v and v != c[k]}
        if nuevo:
            c.update(nuevo)
            self._graba_config()

    async def para(self):
        for t in list(self.tareas):
            t.cancel()
        await asyncio.gather(*self.tareas, return_exceptions=True)
        for r in self.radios:
            await r.para()
        self.bd.close()

    def _graba_config(self):
        escribe(self.ajustes / "config.json", json.dumps(self.cfg, ensure_ascii=False, indent=1).encode())

    def pon_fondo(self, cual, imagen=None):
        """Fondo de las conversaciones: radio, propio o liso. No toca el audio ni corta lo que se transmita."""
        v = self.cfg["fondo_v"]
        if imagen is not None:
            if not (imagen[:3] == b"\xff\xd8\xff" or imagen[:8] == b"\x89PNG\r\n\x1a\n"
                    or (imagen[:4] == b"RIFF" and imagen[8:12] == b"WEBP")):
                raise ValueError(_("La imagen debe ser JPEG, PNG o WebP"))
            (self.carpeta / "fondo.img").write_bytes(imagen)
            v = int(time.time() * 1000)
        if cual not in ("radio", "propio", "liso") or (cual == "propio" and not v):
            raise ValueError(_("Primero elige una imagen"))
        self.cfg = {**self.cfg, "fondo": cual, "fondo_v": v}
        self._graba_config()
        self.avisa(dict(t="fondo", fondo=cual, v=v))

    async def cambia_red(self, red):
        """El interruptor: cambia al momento, sin tocar el audio."""
        if red not in self.modos:
            raise ValueError(_("Ese modo no está instalado"))
        r2 = self.cfg["radio2"]
        if r2["activa"] and (red == r2["red"] or red == self.cfg["red1"]):
            self.cfg = {**self.cfg, "red": red}   # cambia dónde se escribe; las dos radios siguen como estaban
            self._graba_config()
            return
        r = self.radios[0]
        r.calla()
        self.cfg = {**self.cfg, "red": red, "red1": red}
        self.ajena.clear()
        r.eco = False
        r.anuncio_en = None                       # cada modo lleva su propio ritmo de anuncios
        self._graba_config()
        if isinstance(self.simulado, dict):
            async with r.antena:
                await r.abre_audio()              # en el laboratorio cada modo está en su canal
        r.mira.set()

    def pon_puente(self, si):
        self.cfg = {**self.cfg, "puente": int(bool(si))}
        self._graba_config()

    def calla(self):
        for r in self.radios:
            r.calla()

    async def cambia_config(self, nueva):
        """`nueva` trae opciones generales, y las de cada modo como 'clave.opcion'."""
        c = {**self.cfg, **{k: v for k, v in nueva.items() if "." not in k and k not in ("modos", "radio2", "mando", "mando_n", "parado", "llaves")},
             "modos": {k: dict(v) for k, v in self.cfg["modos"].items()}, "radio2": dict(self.cfg["radio2"]),
             "simulado": bool(self.simulado)}
        for k, v in nueva.items():
            m, __, a = k.partition(".")
            if m == "radio2" and a in RADIO2:
                c["radio2"][a] = v
            elif a and m in c["modos"] and a in c["modos"][m]:
                c["modos"][m][a] = v
        await self._estrena(valida_config(c))

    async def _estrena(self, d):
        """Pone en marcha una configuración ya comprobada."""
        self.calla()
        antes = list(self.radios)
        async with contextlib.AsyncExitStack() as pila:
            for r in antes:
                await pila.enter_async_context(r.antena)
            cada = [(r, r.red, r.elegido.periodo_anuncio()) for r in antes]
            self.cfg = d
            self._graba_config()
            sobra = self._reparte()
            for r in antes:                       # primero se sueltan todas: pueden haberse cambiado las tarjetas
                if r.audio:
                    await r.audio.cierra()
            if sobra:
                await sobra.para()
            for r, red, s in cada:                # otro intervalo: se cuenta desde ahora
                if r in self.radios and (r.red, r.elegido.periodo_anuncio()) != (red, s):
                    r.anuncio_en = None
            for r in self.radios:
                if r in antes:
                    await r.cambia()
                else:
                    await r.arranca()

    # -------------------------------------------------------- servicios para los modos
    def nuevo(self, *clave):
        """True la primera vez que se ve algo; aguanta reinicios."""
        self.bd.execute("delete from vistos where hora<?", (time.time() - 8 * 86400,))
        c = self.bd.execute("insert or ignore into vistos values(?,?)", ("|".join(map(str, clave)), time.time()))
        self.bd.commit()
        return c.rowcount == 1

    def puede_contestar(self, a, tope=4):
        """Límite de respuestas automáticas por minuto: nadie puede tener la emisora saturada."""
        ahora = time.monotonic()
        horas = [h for h in self.contestadas.get(a, []) if ahora - h < 60]
        if len(horas) >= tope:
            return False
        self.contestadas[a] = horas + [ahora]
        return True

    def oido(self, ind, modo, snr, velocidad="", zona=None, desvio=0):
        """Apunta una estación oída. Una zona de 4 caracteres no pisa a una de 6 más precisa."""
        if not modo.activo:
            self.ajena[ind] = (time.time(), modo.clave)
        self.bd.execute("""insert into contactos(indicativo,localizador,oido,snr,modo,desvio,red) values(?,?,?,?,?,?,?)
            on conflict(indicativo) do update set localizador=case when excluded.localizador is null
            or (length(excluded.localizador)=4 and substr(localizador,1,4)=excluded.localizador) then localizador
            else excluded.localizador end, oido=excluded.oido, snr=excluded.snr, modo=excluded.modo,
            desvio=excluded.desvio, red=excluded.red""",
                        (ind, zona or None, time.time(), round(snr), velocidad, round(desvio), modo.clave))
        self.bd.commit()
        self.avisa_contactos()

    def vecinos(self, red):
        """Estaciones oídas directamente hace poco en ese modo, de mejor a peor."""
        return [dict(f) for f in self.bd.execute(
            "select * from contactos where oido>? and indicativo<>? and red=? order by snr desc",
            (time.time() - VIGENCIA, self.yo, red))]

    def enlaza(self, vecino, lista, modo, completa=False):
        """`vecino` alcanza a esas estaciones: [(nombre, intermediarios hasta ella, zona o None)].
        Con completa=True se olvida lo que hubiera dicho antes y ya no diga."""
        ahora = time.time()
        if completa:
            self.bd.execute("delete from enlaces where vecino=? and red=?", (vecino, modo.clave))
        for i, saltos, zona in lista:
            if i in (self.yo, vecino):
                continue
            self.bd.execute("insert or replace into enlaces values(?,?,?,?,?)", (vecino, i, saltos, ahora, modo.clave))
            self.bd.execute("""insert into contactos(indicativo,sabida,por,red) values(?,?,?,?) on conflict(indicativo)
                do update set sabida=excluded.sabida, por=excluded.por""", (i, ahora, vecino, modo.clave))
            if zona:
                # manda lo que dice la propia estación; después, quien la oye; lo de más lejos solo si no hay otra cosa
                f = self.bd.execute("select localizador z, oido from contactos where indicativo=?", (i,)).fetchone()
                propia = f["oido"] and ahora - f["oido"] < VIGENCIA
                cerca = saltos > 1 and self.bd.execute("select 1 from enlaces where estacion=? and saltos=1 and hora>?",
                                                       (i, ahora - VIGENCIA)).fetchone()
                if not f["z"] or (not propia and not cerca) or (len(f["z"]) == 4 and zona.startswith(f["z"])):
                    self.bd.execute("update contactos set localizador=? where indicativo=?", (zona, i))
        self.bd.commit()
        self.avisa_contactos()

    def enlaces(self, red=None):
        """{vecino: {estación: intermediarios}} de lo que se ha sabido en la última hora."""
        r = {}
        for f in self.bd.execute("select * from enlaces where hora>? and (red=? or ? is null) order by saltos desc",
                                 (time.time() - VIGENCIA, red, red)):
            if f["estacion"] != self.yo:
                r.setdefault(f["vecino"], {})[f["estacion"]] = f["saltos"]
        return r

    def zonas(self):
        return {f["indicativo"]: f["localizador"] for f in self.bd.execute("select indicativo, localizador from contactos")}

    def pon_zona(self, ind, zona):
        self.bd.execute("update contactos set localizador=? where indicativo=? and (localizador is null "
                        "or substr(localizador,1,length(?))<>?)", (zona, ind, zona, zona))
        self.bd.commit()

    # -------------------------------------------------------- agenda
    def anota(self, ind, nota):
        """Nota propia de una estación. No se transmite. Si no estaba en la agenda, la añade."""
        ind, nota = ind.strip().upper(), " ".join(str(nota).split())
        if not indicativo_valido(ind) or ind == self.yo:
            raise ValueError(_("Nombre de estación no válido, por ejemplo 30XYZ123"))
        if len(nota) > MAX_NOTA:
            raise ValueError(_("La nota admite {n} caracteres como máximo", n=MAX_NOTA))
        self.bd.execute("insert into contactos(indicativo,nota,red) values(?,?,?) on conflict(indicativo) "
                        "do update set nota=excluded.nota", (ind, nota, self.cfg["red"]))
        self.bd.commit()
        self.avisa_contactos()

    def olvida(self, ind):
        """La quita de la agenda. Los mensajes se conservan, y si se la vuelve a oír, vuelve."""
        self.bd.execute("delete from contactos where indicativo=?", (ind,))
        self.bd.execute("delete from enlaces where estacion=? or vecino=?", (ind, ind))
        self.bd.commit()
        self.avisa_contactos()

    def manda(self, otro, texto, via="", auto=0, red=None):
        """red: el modo por el que sale; si no se dice, el que tiene elegido la persona."""
        if not self.yo:
            raise ValueError(_("Primero ponle nombre a tu estación"))
        otro, texto = otro.strip().upper(), texto.strip()
        if otro == self.yo:
            raise ValueError(_("Ese es el nombre de tu propia estación"))
        m = self.modos[red or self.cfg["red"]]
        if not (otro == TODOS or indicativo_valido(otro) or grupo_valido(otro) or m.admite(otro)):
            raise ValueError(_("Nombre de estación o de grupo no válido"))
        for p in self._trozos(m, otro, texto, via):
            self.guarda(**{**dict(otro=otro, mio=1, hora=time.time(), estado="cola", autor=self.yo, auto=auto, red=m.clave), **p})

    def _trozos(self, m, otro, texto, via):
        """Lo que hay que mandar: un mensaje o, si no cabe en uno, sus partes."""
        if not texto:
            raise ValueError(_("Escribe algo"))
        try:
            if len(texto) <= MAX_TEXTO:
                return [m.prepara(otro, texto, via)]
        except ValueError:                        # con acentos y símbolos puede no caber aunque sea corto
            if len(texto) < 60:
                raise
        v = partes.trocea(texto)
        if not v:
            raise ValueError(_("El mensaje es demasiado largo: caben unas 900 letras. Mándalo en dos veces"))
        return [m.prepara(otro, t, via) for t in v]

    def consulta(self, de, texto, red):
        """Lo que contesta la estación, no el modo: el tiempo y las partes que a alguien le faltan. True si era eso."""
        p = partes.RE_PIDE.match(texto.strip().upper())
        if not p:
            return self.meteo.pide(de, texto, red)
        if self.puede_contestar(de):
            for f in self.bd.execute("select n, texto from mensajes where mio=1 and tipo='msg' and red=? and hora>? and estado in "
                                     "('enviado','fallo','espera','cancelado') and (otro=? or otro=? or otro like '@%') and texto like ? order by n",
                                     (red, time.time() - self.cfg["caduca_h"] * 3600, de, TODOS, f"(_/_ {p[1]})%")).fetchall():
                if partes.RE_PARTE.match(f["texto"])[1] in p[2].split(","):
                    self._cambia(f["n"], "cola", ("enviado", "fallo", "espera", "cancelado"))
        return True

    # -------------------------------------------------------- notas: una conversación con uno mismo. Nunca se transmite
    def apunta(self, texto):
        texto = texto.strip()
        if not texto or len(texto) > MAX_APUNTE:
            raise ValueError(_("La nota debe tener entre 1 y {n} caracteres", n=MAX_APUNTE))
        self.guarda(otro=NOTAS, mio=1, texto=texto, hora=time.time(), estado="nota", autor=self.yo, red=self.cfg["red"], leido=1)

    def borra_nota(self, n):
        self.bd.execute("delete from mensajes where n=? and otro=?", (n, NOTAS))
        self.bd.commit()
        self.avisa(dict(t="borrado", n=n))

    def historial(self, otro):
        """La conversación entera, para buscar en ella: al abrir la página solo se cargan los últimos mensajes."""
        return [self._para_web(m) for m in self.bd.execute("select * from (select * from mensajes where tipo='msg' and otro=? order by n desc "
                                                           "limit 20000) order by n", (otro,))]

    async def importa(self, datos):
        """Recupera una copia de seguridad. Devuelve cuántos mensajes ha añadido."""
        d = await asyncio.to_thread(copia.lee, datos)
        try:
            cfg = copia.ajustes(self, d)
            nueva = valida_config({**cfg, "simulado": 1}) if cfg["indicativo"] else completa_config(cfg)
        except (TypeError, AttributeError, KeyError):
            raise ValueError(_("Ese archivo no es una copia de RadioChat, o está dañado")) from None
        n = copia.une(self, d)
        if d["fondo"] and d["copia"]["programa"] == "ordenador":
            (self.carpeta / "fondo.img").write_bytes(d["fondo"])
        elif not (self.carpeta / "fondo.img").exists():
            nueva.update(fondo="radio" if nueva["fondo"] == "propio" else nueva["fondo"], fondo_v=0)
        await self._estrena(nueva)
        return n

    def reintenta(self, n):
        f = self.bd.execute("select * from mensajes where n=?", (n,)).fetchone()
        rep = f and f["red"] in self.modos and self.modos[f["red"]].repetible(f)
        self._cambia(n, "cola", ("espera", "fallo", "cancelado") + (("enviado",) if rep else ()))

    def cancela(self, n):
        self._cambia(n, "cancelado", ("cola", "espera"))

    def _cambia(self, n, estado, desde):
        c = self.bd.execute(f"update mensajes set estado=?, ultimo=0, hora=case when ?='cola' then ? else hora end where n=?"
                            f" and mio=1 and estado in ({','.join('?' * len(desde))})", (estado, estado, time.time(), n, *desde))
        self.bd.commit()
        if c.rowcount:
            self.avisa_mensaje(n)
            self._despierta()

    def _despierta(self):
        for r in self.radios:
            r.mira.set()

    # -------------------------------------------------------- datos para la web
    async def _estado(self):
        antes, repaso = None, time.monotonic()
        while True:
            if time.monotonic() - repaso > 30:    # las que caducan sin que llegue nada nuevo
                repaso = time.monotonic()
                self.avisa_contactos(solo_cambios=True)
            self.mando.tic()
            e = self.estado()
            if e != antes:
                self.avisa(e)
                antes = e
            await asyncio.sleep(0.25)

    def estado(self):
        ahora, aj = time.time(), {}
        for i, (h, red) in sorted(self.ajena.items(), key=lambda x: -x[1][0]):
            if ahora - h < 600 and not self.modos[red].activo:
                aj.setdefault(red, []).append(i)
        rs = [dict(red=r.red, canal="tx" if r.transmite else "ocupado" if r.ocupado() else "libre",
                   emitiendo=bool(r.trabajos), error=r.error) for r in self.radios]
        error = next((x["error"] for x in rs if x["error"]), "")
        if len(rs) > 1 and error:
            x = next(x for x in rs if x["error"])
            error = _("{radio}: {e}", radio=self.modos[x["red"]].nombre, e=x["error"])
        r = self.elegido.est
        hb = max(1, round((r.anuncio_en - time.monotonic()) / 60)) if self.elegido.llamada and r.anuncio_en else 0
        return dict(t="estado", hb=hb, red=self.cfg["red"], ajena={k: v[:3] for k, v in aj.items()}, aviso=self.elegido.aviso(),
                    radios=rs, escribe=self.radios.index(self.elegido.est), puente=self.cfg["puente"], error=error)

    def _manda_estado(self):
        self.avisa(self.estado())

    def guarda(self, puente=None, **c):
        """Añade un mensaje. Con estado='cola' y red=<modo> saldrá cuando le toque."""
        n = self.bd.execute(f"insert into mensajes({','.join(c)}) values({','.join('?' * len(c))})",
                            tuple(c.values())).lastrowid
        if puente:                                # viene de la otra radio
            self.bd.execute("insert into puente values(?,?,?,?)", (n, *puente))
        self.bd.commit()
        self.avisa_mensaje(n)
        if c.get("estado") == "cola":
            self._despierta()
        return n

    def _para_web(self, f):
        m = dict(f)
        modo = self.modos.get(m["red"])
        m["puente"] = m["auto"] and self.bd.execute("select 1 from puente where n=?", (m["n"],)).fetchone() is not None
        m["repite"] = bool(modo and m["mio"] and m["estado"] == "enviado" and modo.repetible(m))
        return m

    def anota(self, red, tipo, de="", texto="", num=None, snr=None):
        """Para la barra de actividad: lo que un modo recibe o contesta solo y no es un mensaje. Se conservan los 300 últimos."""
        m = dict(hora=time.time(), red=red, tipo=tipo, de=de, texto=texto, num=num, snr=snr)
        m["n"] = self.bd.execute("insert into actividad(hora,red,tipo,de,texto,num,snr) values(?,?,?,?,?,?,?)", tuple(m.values())).lastrowid
        self.bd.execute("delete from actividad where n<=?", (m["n"] - 300,))
        self.bd.commit()
        self.avisa(dict(t="actividad", m=m))

    def avisa_mensaje(self, n):
        f = self.bd.execute("select * from mensajes where n=?", (n,)).fetchone()
        if f["tipo"] == "msg":
            self.avisa(dict(t="mensaje", m=self._para_web(f)))

    def pon_estado(self, n, estado, velocidad=None):
        """cola, enviando, enviado, camino, guardado, entregado, espera, fallo, cancelado o hecho."""
        self.bd.execute("update mensajes set estado=?, modo=coalesce(?,modo) where n=?", (estado, velocidad, n))
        self.bd.commit()
        self.avisa_mensaje(n)
        if estado == "entregado":
            self.puente.entregado(n)

    def leido(self, otro):
        self.bd.execute("update mensajes set leido=1 where otro=? and mio=0", (otro,))
        self.bd.commit()

    def contactos(self):
        """La agenda: las que se oyen (directa=True), las que se alcanzan por otras (vias) y las que se conocen."""
        salida, lejos, ahora = [], {}, time.time()
        directas = {f["indicativo"] for f in self.bd.execute(
            "select indicativo from contactos where oido>? and indicativo<>?", (ahora - VIGENCIA, self.yo))}
        vias = {}
        for v, lista in self.enlaces().items():
            for i, s in lista.items() if v in directas else ():
                vias.setdefault(i, []).append((v, s))
        for i, x in vias.items():
            # un camino largo hacia quien ya tiene otro más corto suele dar la vuelta por nosotros mismos
            corto = 1 if i in directas else min(s for _, s in x)
            vias[i] = sorted((p for p in x if p[1] in (1, corto)), key=lambda p: (p[1], p[0]))
        for m in self.modos.values():
            for i, (s, v) in m.lejanas().items():
                lejos[i] = dict(indicativo=i, saltos=s, via=v, red=m.clave)
        for f in self.bd.execute("select * from contactos where indicativo<>?", (self.yo,)):
            c = dict(f)
            c.update(directa=c["indicativo"] in directas, vias=vias.get(c["indicativo"], []))
            if c["localizador"] and self.cfg["localizador"]:
                c["km"] = round(distancia_km(self.cfg["localizador"], (c["localizador"] + "LL")[:6]))
            for m in self.modos.values():
                m.contacto(c)
            otra = lejos.pop(c["indicativo"], {})  # camino indirecto; no hace falta si se la oye en un modo en marcha
            if not (c["directa"] and c["red"] in self.modos and self.modos[c["red"]].activo):
                c.update(otra)
            salida.append(c)
        return salida

    def avisa_contactos(self, solo_cambios=False):
        v = self.contactos()
        if not solo_cambios or v != self.ult_contactos:
            self.avisa(dict(t="contactos", v=v))
        self.ult_contactos = v

    def todo(self):
        ms = self.bd.execute("select * from (select * from mensajes where tipo='msg' order by n desc limit 3000) order by n")
        cfg = {k: v for k, v in self.cfg.items() if k not in ("mando", "mando_n", "parado", "llaves")}
        return dict(t="inicio", version=VERSION, cfg=cfg, mando=self.mando.ficha(), mensajes=[self._para_web(m) for m in ms],
                    contactos=self.contactos(), modos=[m.ficha() for m in self.modos.values()],
                    actividad=[dict(a) for a in self.bd.execute("select * from actividad order by n")],
                    simulado=self.simulado is not None)

    def duracion(self, otro, texto, via=""):
        """Segundos en antena, o el motivo por el que no se puede."""
        try:
            m, v = self.elegido, None
            try:
                if len(texto) <= MAX_TEXTO:
                    return m.duracion(otro, texto.strip(), via)
            except ValueError:
                if len(texto) < 60:
                    raise
            v = partes.trocea(texto.strip())
            if not v:
                raise ValueError(_("El mensaje es demasiado largo: caben unas 900 letras. Mándalo en dos veces"))
            return dict(s=round(sum(m.duracion(otro, t, via)["s"] for t in v), 1), partes=len(v))
        except ValueError as e:
            return dict(error=str(e))
