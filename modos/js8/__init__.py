"""Modo JS8Call: habla con el programa original. Turnos fijos, texto en mayúsculas.

Hace también de buzón: guarda mensajes para terceros (MSG TO:) y los entrega a
quien pregunta (QUERY MSGS) o cuando su dueño se anuncia.
"""
import asyncio
import random
import re
import time
from collections import deque
from statistics import median
from types import SimpleNamespace
from nucleo.comun import TODOS, VIGENCIA, indicativo_valido
from nucleo.idioma import _
from nucleo.puente import autor_real
from nucleo.modem import CENTRO, FS, a_bits, a_entero, modula
from ..base import Ajuste, Modo
from . import mensajes as js
from .senal import VELOCIDAD, VELOCIDADES, ReceptorJS8

RE_NOMBRE = r"[A-Z0-9/]{3,11}"
RE_AVISO = re.compile(r"\bMSG ID (\d+)")
# lo que la persona escriba empezando así sale tal cual, sin envolverlo en MSG
CRUDAS = ("QUERY ", "MSG TO:", ">")
# lo que va a la barra de actividad; lo escrito a mano va a las conversaciones
PIDEN = ("SNR?", "?", "INFO?", "STATUS?", "GRID?", "HEARING?", "AGN?", "QUERY", "QUERY MSGS", "QUERY CALL", "MSG TO:")
RESPONDEN = ("SNR", "INFO", "STATUS", "GRID", "HEARING", "ACK", "NACK", "YES", "NO")
REPITE = (10, 15, 30, 60)                         # los mismos intervalos que ofrece JS8Call


class ModoJS8(Modo):
    llamada = actividad = True
    clave, nombre, orden = "js8", "JS8Call", 20
    programa, protocolo = "JS8Call", "JS8"
    descripcion = _("Compatible con el programa JS8Call original. Lento, en mayúsculas")
    velocidades = VELOCIDADES
    ajustes = [
        Ajuste("velocidad", _("Velocidad al enviar"), "js8normal", "lista", _("Al recibir se reconocen las cuatro."),
               [(v.clave, _("{nombre}: turnos de {s} s, {hz} Hz", nombre=v.nombre, s=v.periodo, hz=round(v.ancho))) for v in VELOCIDADES]),
        Ajuste("confirma", _("Pedir confirmación"), 1, "si",
               _("Usa la orden MSG: el mensaje va al buzón del otro y su programa responde ACK. Sale sin acentos.")),
        Ajuste("hb", "Heartbeat", "15", "lista",
               _("Dice a los demás que estás a la escucha y dónde, y ellos contestan con qué señal te reciben. Transmite solo."),
               [("0", _("A petición, sin repetir")), *((str(n), _("Repetir cada {n} minutos", n=n)) for n in REPITE),
                ("n", _("Repetir cada N minutos (intervalo propio)"))]),
        Ajuste("hb_n", _("Intervalo propio, en minutos"), 20, "numero", minimo=5, maximo=1440, si=("hb", "n")),
        Ajuste("latidos", _("Contestar a los heartbeat"), 1, "si",
               _("Dice a cada estación con qué señal llega, y si hay mensajes guardados para ella.")),
        Ajuste("buzon", _("Hacer de buzón"), 1, "si", _("Guarda mensajes que otros dejen para terceros y se los entrega.")),
        Ajuste("estado", _("Texto de STATUS"), "", "texto", _("Es lo que se contesta a quien pregunte STATUS?"), maximo=60),
        Ajuste("hz", _("Frecuencia de audio"), 1500, "numero", minimo=500, maximo=2500, oculto=True)]
    preguntas = [("METEO?", _("Pide los avisos de AEMET en tu zona")), ("INFO?", _("Pide su texto de información")), ("SNR?", _("Con qué señal te recibe")),
                 ("HEARING?", _("A quién oye")), ("QUERY MSGS", _("Pregunta si guarda mensajes para ti"))]

    def __init__(self, est):
        super().__init__(est)
        self.receptor, self.montador = ReceptorJS8(), js.Montador()
        self.reloj = deque(maxlen=15)             # desfase de los turnos de los demás, en s
        self.me_oye = {}                          # estación -> (hora, SNR con que nos recibe)
        self.ultimo = None                        # para AGN?
        self.saludadas = {}                       # estación -> cuándo se contestó a su latido
        self.pedidos = {}                         # (estación, nº) -> cuándo le pedimos ese mensaje
        self.entregas = {}                        # estación -> (nº del buzón, hora), a la espera de su ACK
        est.bd.execute("create table if not exists js8_buzon(id integer primary key autoincrement, de text, para text,"
                       " texto text, hora real, estado text default 'guardado', intentos int default 0,"
                       " entregados text default ' ')")
        est.bd.commit()

    # -------------------------------------------------------- recepción
    def escucha(self, x):
        return self.receptor.alimenta(x)

    def reinicia(self):
        self.receptor.reinicia(self.receptor.total)

    def tic(self):
        for m in self.montador.caduca(time.time()):
            self._mensaje(m)

    def atiende(self, t, fin):
        b, tipo = t.bits[:72], a_entero(t.bits[72:])
        if js.lee_trama(b, tipo) is None:
            return
        hora = fin - (self.receptor.total - t.inicio) / FS      # cuándo empezó, según nuestro reloj
        p = t.modo.periodo
        d = (hora - t.modo.retardo) % p
        self.reloj.append(d - p if d > p / 2 else d)
        for m in self.montador.mete(b, tipo, CENTRO + t.desvio, hora, p, t=t):
            self._mensaje(m)

    def _mensaje(self, m):
        est, yo, de, t = self.est, self.est.yo, m["de"], m["t"]
        if de == yo or not indicativo_valido(de):
            return
        est.oido(de, self, t.snr, t.modo.clave, m["zona"])
        orden, a = (m["orden"] or " ").strip(), m["a"]
        self._deduce(de, a, orden, f"{orden} {m['texto']}".strip() if m["entero"] else "")
        if m["latido"] and not m["cq"]:
            est.anota(self.clave, "latido", de, m["zona"] or "", snr=t.snr)
            self._saluda(de, t)
            return
        if m["cq"]:
            self._recibe(TODOS, de, f"{m['cq']} {m['zona']} {m['texto']}".strip(), m)
        elif a is None or a == js.TODOS:
            if orden == "QUERY MSGS":
                self._hay_mensajes(de, [de], t, callado=True)
            elif self._visible(orden, m["num"], m["texto"]):
                self._recibe(TODOS, de, self._visible(orden, m["num"], m["texto"]), m)
        elif a == yo:
            self._orden(orden, m["num"], m["texto"], m, [de])
        elif a in est.grupos:
            self._orden(orden, m["num"], m["texto"], m, [de], grupo=a)
        elif orden in ("", "MSG") and m["entero"]:
            est.puente.cruza(self, de, a, m["texto"])      # para otro, a quien quizá se llegue por la otra radio

    def _deduce(self, de, a, orden, linea):
        """Quién oye a quién, solo escuchando: quien da un SNR o un ACK a otra estación es que la oye."""
        oye = []
        if a and indicativo_valido(a) and orden in ("SNR", "HEARTBEAT SNR", "ACK"):
            oye = [a]
        elif linea.startswith("HEARING "):
            oye = [i for i in linea.split()[1:5] if indicativo_valido(i)]
        elif re.match(r"^GRID [A-R]{2}\d\d([A-X]{2})?$", linea):
            self.est.pon_zona(de, linea[5:])
        if oye:
            self.est.enlaza(de, [(i, 1, None) for i in oye], self)

    @staticmethod
    def _visible(orden, num, texto):
        if orden in ("", "MSG", ">"):
            return texto
        n = f"{num:+03d}" if num is not None and "SNR" in orden else ""
        return " ".join(x for x in (orden, n, texto) if x)

    def _orden(self, orden, num, texto, m, camino, grupo=None):
        """camino: [quien nos lo ha transmitido, ..., autor]. Más de uno si ha venido por relevo."""
        est, t, autor = self.est, m["t"], camino[-1]
        contesta = self.activo and est.cfg["contesta"]
        if orden == ">":
            self._relevo(texto, m)
            return
        if orden in ("SNR", "HEARTBEAT SNR") and num is not None and not grupo:
            self.me_oye[autor] = (time.time(), num)
            est.avisa_contactos()
        linea = self._visible(orden, num, texto) + ("" if m["entero"] else " […]")
        if orden == "HEARTBEAT SNR" and num is not None and not grupo:
            est.anota(self.clave, "teoye", autor, num=num, snr=t.snr)
        elif orden in PIDEN:
            est.anota(self.clave, "pide", autor, linea, snr=t.snr)
        elif orden in RESPONDEN and not grupo:
            est.anota(self.clave, "responde", autor, linea, num=num, snr=t.snr)
        q = RE_AVISO.search(texto) if orden in ("HEARTBEAT SNR", "YES") else None
        if q and contesta and not grupo:          # guarda algo para nosotros: se lo pedimos
            self._recoge(autor, int(q[1]), camino, t)
            return
        if orden == "HEARTBEAT SNR":
            return
        if orden == "ACK" and not grupo and self._confirmado(camino):
            return
        if orden == "MSG TO:":
            self._guarda_para(texto, m, camino)
            return
        if orden == "MSG" and not grupo and any(k[0] == autor and time.time() - h < 1800 for k, h in self.pedidos.items()):
            r = re.match(rf"^(.+) FROM (@?{RE_NOMBRE})$", texto, re.S)
            if r and m["entero"] and indicativo_valido(r[2]):      # sale del buzón de otra estación
                self.pedidos = {k: h for k, h in self.pedidos.items() if k[0] != autor}
                self._recibe(r[2], r[2], r[1], m, via=autor)
                if contesta:
                    self._responde(camino, "ACK", t)
                return
        if orden != "QUERY" and self._visible(orden, num, texto):
            self._recibe(grupo or autor, autor, self._visible(orden, num, texto), m,
                         via=camino[0] if len(camino) > 1 else None)
        if not contesta:
            return
        if orden == "MSG" and m["entero"] and not grupo:
            self._responde(camino, "ACK", t)
        if orden in ("", "MSG") and m["entero"] and not grupo and est.consulta(autor, texto, self.clave):
            return
        if orden in ("SNR?", "?"):
            self._responde(camino, f"SNR {self._snr(t)}", t)
        elif orden == "INFO?" and est.cfg["info"]:
            self._responde(camino, "INFO " + js.limpia(est.cfg["info"]), t)
        elif orden == "STATUS?" and self.opcion("estado"):
            self._responde(camino, "STATUS " + js.limpia(self.opcion("estado")), t)
        elif orden == "GRID?" and est.cfg["localizador"]:
            self._responde(camino, "GRID " + est.cfg["localizador"], t)
        elif orden == "HEARING?":
            v = sorted((c for c in est.vecinos(self.clave) if c["indicativo"] != autor), key=lambda c: -c["oido"])
            v = [c["indicativo"] for c in v] + [i for i in est.puente.vecinas(self) if indicativo_valido(i)]
            self._responde(camino, " ".join(["HEARING"] + v[:4]), t)
        elif orden == "AGN?" and self.ultimo and not grupo:
            self._responde([self.ultimo[0]], self.ultimo[1], t)
        elif orden == "QUERY MSGS":
            self._hay_mensajes(autor, camino, t, grupo)
        elif orden == "QUERY":
            r = re.match(r"^MSG (\d+)$", texto.strip())
            if r and m["entero"]:
                self._entrega(int(r[1]), autor, camino, t)
        elif orden == "QUERY CALL" and m["entero"]:
            quien = texto.strip().rstrip("?").strip()
            c = next((c for c in est.vecinos(self.clave) if c["indicativo"] == quien), None)
            if c:
                hace = int((time.time() - c["oido"]) / 60)
                self._responde(camino, f"YES {c['snr']:+03.0f} ({f'{hace}M' if hace else 'NOW'})", t)

    @staticmethod
    def _snr(t):
        return f"{max(-30, min(31, round(t.snr))):+03d}"

    def _confirmado(self, camino):
        """Un ACK: de algo que entregamos del buzón, o de un mensaje nuestro."""
        est, autor, ahora = self.est, camino[-1], time.time()
        f = est.bd.execute(
            "select * from mensajes where red=? and mio=1 and ident=1 and estado='enviado' and ultimo>? and "
            "((otro=? and coalesce(previo,'')<>'buzon') or (via=? and previo='buzon')) order by ultimo desc",
            (self.clave, ahora - 3600, autor, autor)).fetchone()
        e = self.entregas.get(autor)
        if e and ahora - e[1] < 1800 and (not f or e[1] > f["ultimo"]):
            est.bd.execute("update js8_buzon set estado='entregado' where id=?", (e[0],))
            est.bd.commit()
            del self.entregas[autor]
            return True
        if f:
            est.pon_estado(f["n"], "guardado" if f["previo"] == "buzon" else "entregado")
        return bool(f)

    def _relevo(self, texto, m):
        """'B>C texto' llega a B, que emite 'C>texto *DE* A'. Lo que es para nosotros se atiende con su camino."""
        if not m["entero"]:
            return
        q = re.match(rf"^({RE_NOMBRE})[> ](.+)$", texto, re.S)
        if q and self.est.puente.alcanza(self, q[1]):
            if self.est.puente.cruza(self, m["de"], q[1], q[2].removeprefix("MSG "), "relevo"):
                return
        if q and indicativo_valido(q[1]) and q[1] != self.est.yo:
            if self.activo and self.est.reenvia:
                self._responde([q[1]], f">{q[2]} *DE* {m['de']}", m["t"], oculto=True)
            return
        # cada relevo añade el suyo al final: el autor es el primero
        camino = [m["de"]] + re.findall(rf"\*DE\* ({RE_NOMBRE})", texto)[::-1]
        limpio = re.sub(rf"\s*\*DE\* {RE_NOMBRE}", "", texto).strip()
        orden, num, resto = js.parte_orden(limpio)
        orden = orden.strip()
        if orden in ("", ">", "?"):               # texto corriente: por relevo también se confirma
            orden, resto = "MSG", limpio
        self._orden(orden, num, resto.strip(), m, camino)

    def _recibe(self, otro, autor, texto, m, via=None):
        para_todos = otro == TODOS or otro.startswith("@")
        if not m["entero"]:
            texto += " […]"
        elif not via and autor_real(texto):       # ha cruzado el puente de otra estación
            via, (autor, texto) = autor, autor_real(texto)
            if para_todos:
                self.est.puente.ya_cruzado(autor, texto)
            else:
                otro = autor
        elif para_todos and not m["cq"]:
            self.est.puente.cruza(self, autor, otro, texto)
        self.est.guarda(otro=otro, mio=0, texto=texto, hora=time.time(), estado="recibido", modo=m["t"].modo.clave,
                        snr=round(m["t"].snr), autor=autor, via=via, red=self.clave)

    # -------------------------------------------------------- buzón para terceros
    def _guarda_para(self, texto, m, camino):
        para, _, resto = texto.strip().partition(" ")
        if not m["entero"] or not resto or not self.activo:
            return
        if para == self.est.yo:
            self._recibe(camino[-1], camino[-1], resto, m)
        elif not self.opcion("buzon") or not (indicativo_valido(para) or para.startswith("@")):
            return
        elif self.est.nuevo("buzon", camino[-1], para, resto, int(time.time() // 3600)):
            self.est.bd.execute("insert into js8_buzon(de,para,texto,hora) values(?,?,?,?)",
                                (camino[-1], para, resto, time.time()))
            self.est.bd.commit()
        if self.est.cfg["contesta"]:
            self._responde(camino, "ACK", m["t"])

    def _pendiente(self, quien, grupo=None):
        """Nº del primer mensaje guardado para una estación (o para un grupo, si aún no lo ha recogido)."""
        self.est.bd.execute("update js8_buzon set estado='caducado' where estado='guardado' and hora<?",
                            (time.time() - self.est.cfg["caduca_h"] * 3600,))
        self.est.bd.commit()
        f = self.est.bd.execute(
            "select id from js8_buzon where estado='guardado' and (para=? or (para=? and de<>? and "
            "instr(entregados, ?)=0)) order by para like '@%', id",
            (quien, grupo or "", quien, f" {quien} ")).fetchone()
        return f and f["id"]

    def _hay_mensajes(self, quien, camino, t, grupo=None, callado=False):
        if not (self.activo and self.est.cfg["contesta"]):
            return
        n = self._pendiente(quien, grupo)
        if n:
            self._responde(camino, f"YES MSG ID {n}", t)
        elif not callado:
            self._responde(camino, "NO", t)

    def _entrega(self, n, quien, camino, t):
        f = self.est.bd.execute("select * from js8_buzon where id=? and estado<>'caducado'", (n,)).fetchone()
        if not f or not (f["para"] == quien or f["para"].startswith("@")):
            return
        if not self._responde(camino, f"MSG {f['texto']} FROM {f['de']}", t, oculto=True):
            return
        if f["para"].startswith("@"):
            self.est.bd.execute("update js8_buzon set entregados=entregados||? where id=?", (quien + " ", n))
        else:                                     # se da por entregado con su ACK, o al tercer envío
            self.entregas[quien] = (n, time.time())
            self.est.bd.execute("update js8_buzon set intentos=intentos+1, estado=case when intentos>=2 then 'entregado' "
                                "else estado end where id=?", (n,))
        self.est.bd.commit()

    def _recoge(self, de, n, camino, t):
        if time.time() - self.pedidos.get((de, n), 0) > 600 and self._responde(camino, f"QUERY MSG {n}", t, oculto=True):
            self.pedidos[(de, n)] = time.time()

    def _saluda(self, de, t):
        """Contesta a un latido: señal recibida y, si lo hay, aviso de mensaje guardado."""
        if not (self.activo and self.est.cfg["contesta"] and self.opcion("latidos")):
            return
        if any(m["de"] != de for m in self.montador.abiertos):
            return                                # se está recibiendo un mensaje: no lo tapa
        n = self._pendiente(de)
        if n or time.time() - self.saludadas.get(de, 0) > 600:
            self.saludadas[de] = time.time()
            self._responde([de], f"HEARTBEAT SNR {self._snr(t)}" + (f" MSG ID {n}" if n else ""), t, oculto=True)

    # -------------------------------------------------------- envío
    def _responde(self, camino, texto, t, oculto=False):
        """Respuesta automática, por donde vino y a la velocidad con que nos han hablado."""
        if not self.est.puede_contestar(camino[-1]):
            return False
        if len(camino) > 1:
            texto = ">" + ">".join(camino[1:]) + " " + texto
        self.est.guarda(tipo="auto" if oculto else "msg", otro=camino[0], mio=1, texto=texto, hora=time.time(),
                        estado="cola", modo=t.modo.clave, autor=self.est.yo, auto=1, red=self.clave)
        return True

    def _salida(self, otro, texto, via=""):
        """(a quién se transmite, línea JS8, texto que verá la persona, si se espera ACK)"""
        if otro == TODOS or otro.startswith("@"):
            t = js.limpia(texto)
            return js.TODOS if otro == TODOS else otro, t, t, False
        forma, _, por = via.partition(":")
        t = js.limpia(texto)
        if forma == "buzon":
            t = js.limpia(texto, ascii_solo=True)
            return por, f"MSG TO:{otro} {t}", t, True
        pregunta = t in js.PREGUNTAS or t.startswith(CRUDAS)
        confirma = bool(self.opcion("confirma")) and not pregunta
        if confirma or via or t.startswith(CRUDAS):
            # con suma de control, sin acentos: Windows y Linux no la calculan igual
            t = js.limpia(texto, ascii_solo=True)
        linea = "MSG " + t if confirma else t
        if forma == "relevo":
            return por, f">{otro} {linea}", t, not pregunta
        return otro, linea, t, confirma

    def _tramas(self, a, linea, v):
        zona = self.est.cfg["localizador"][:4]
        return js.tramas_mensaje(self.est.yo or "30AAA000", zona, a, linea, v.clave != "js8normal")

    def prepara(self, otro, texto, via=""):
        forma, __, por = via.partition(":")
        if via and (forma not in ("buzon", "relevo") or not indicativo_valido(por)):
            raise ValueError(_("Elige una estación intermedia válida"))
        a, linea, visto, confirma = self._salida(otro, texto, via)
        self._tramas(a, linea, VELOCIDAD[self.opcion("velocidad")])
        return dict(texto=visto, ident=int(confirma), modo=self.opcion("velocidad"), via=por or None, previo=forma or None)

    def duracion(self, otro, texto, via=""):
        v = VELOCIDAD[self.opcion("velocidad")]
        a, linea, visto, _ = self._salida(otro, texto, via)
        return dict(s=len(self._tramas(a, linea, v)) * v.periodo, sale=visto)

    def vias(self, otro):
        if otro == TODOS or otro.startswith("@"):
            return []
        e = self.est.enlaces(self.clave)
        v = [(c["indicativo"], otro in e.get(c["indicativo"], ())) for c in self.est.vecinos(self.clave)
             if c["indicativo"] != otro]
        v = sorted(v, key=lambda x: not x[1])[:6]
        return [(f"buzon:{i}", _("Dejarlo en el buzón de {i}, que la oye", i=i) if oye else _("Dejarlo en el buzón de {i}", i=i))
                for i, oye in v] + \
               [(f"relevo:{i}", _("Que lo reenvíe {i}, que la oye", i=i) if oye else _("Que lo reenvíe {i}", i=i)) for i, oye in v]

    def repetible(self, m):
        return m["ident"] == 1

    def puentea(self, autor, destino, texto):
        directo = destino != TODOS and not destino.startswith("@")
        t = ""
        for ch in texto:                          # lo que JS8Call no tiene se quita: mejor que no pasar nada
            try:
                t += js.limpia(ch, ascii_solo=directo) if not ch.isspace() else " "
            except ValueError:
                pass
        t = " ".join(t.split())
        if not t:
            return None
        return dict(texto=f"{'MSG ' if directo else ''}{t} *DE* {autor}", ident=int(directo), modo=self.opcion("velocidad"))

    def puente_entregado(self, autor, ref, destino):
        self._responde([autor], f">ACK *DE* {destino}", SimpleNamespace(modo=VELOCIDAD[self.opcion("velocidad")]), oculto=True)

    async def despacha(self, f):
        if f["auto"]:
            a, linea = (js.TODOS if f["otro"] == TODOS else f["otro"]), f["texto"]
            v = VELOCIDAD.get(f["modo"]) or VELOCIDAD[self.opcion("velocidad")]
        else:
            v = VELOCIDAD[self.opcion("velocidad")]
            a, linea, _, _ = self._salida(f["otro"], f["texto"], f"{f['previo']}:{f['via']}" if f["previo"] else "")
        self.est.pon_estado(f["n"], "enviando", v.clave)
        tramas = self._tramas(a, linea, v)
        self.est.bd.execute("update mensajes set ultimo=? where n=?", (time.time() + len(tramas) * v.periodo, f["n"]))
        await self._emite(tramas, v, latido=linea.startswith("HEARTBEAT"))
        if f["auto"] and a != js.TODOS:
            self.est.anota(self.clave, "contestas", a, linea)
        if not linea.startswith(("HEARTBEAT", "QUERY")):
            self.ultimo = (a, linea)
        if a in self.entregas and linea.startswith("MSG "):
            self.entregas[a] = (self.entregas[a][0], time.time())
        self.est.pon_estado(f["n"], "enviado" if f["tipo"] == "msg" else "hecho")

    async def anuncia(self):
        await self._emite(js.tramas_latido(self.est.yo, self.est.cfg["localizador"]),
                          VELOCIDAD[self.opcion("velocidad")], latido=True)
        self.est.anota(self.clave, "heartbeat")

    async def llama(self):
        await self._emite(js.tramas_latido(self.est.yo, self.est.cfg["localizador"], cq=True), VELOCIDAD[self.opcion("velocidad")])
        self.est.anota(self.clave, "cq")

    def periodo_anuncio(self):
        """El heartbeat tiene su propio intervalo, como en JS8Call. El ajuste general es para los otros modos."""
        v = self.opcion("hb")
        return 60 * int(self.opcion("hb_n") if v == "n" else v)

    async def _emite(self, tramas, v, latido=False):
        """Una trama por turno, sin perder el compás."""
        est, tope = self.est, time.time() + 180
        # no pisa a quien nos está hablando
        while time.time() < tope and any(x["a"] in (est.yo, None, *est.grupos) and time.time() - x["fin"] < 2.2 * x["periodo"]
                                         for x in self.montador.abiertos):
            await asyncio.sleep(0.3)
        if latido:                                # JS8Call reserva de 500 a 1000 Hz para esto
            hz = self.receptor.hueco(v.ancho, random.randrange(550, 950, 10), 550, 950)
        else:
            hz = est.cfg["modos"][self.clave]["hz"] = self.receptor.hueco(v.ancho, self.opcion("hz"))
        async with est.antena:
            audios = [await asyncio.to_thread(modula, [b + a_bits(tipo, 3)], v, est.audio.fs, est.amplitud, est.previo, hz)
                      for b, tipo in tramas]
            turno = None
            for x in audios:
                ahora = time.time()
                k = int((ahora - v.retardo + est.previo) // v.periodo) + 1
                turno = k if turno is None else max(k, turno + 1)
                await asyncio.sleep(max(0, turno * v.periodo + v.retardo - est.previo - ahora))
                await est.suena(x)

    # -------------------------------------------------------- información para la web
    def contacto(self, c):
        o = self.me_oye.get(c["indicativo"])
        if o and time.time() - o[0] < VIGENCIA:
            c["me_oye"] = o[1]

    def aviso(self):
        if len(self.reloj) >= 3:
            d = round(median(self.reloj), 1)
            if abs(d) >= 1:
                return _("Tu reloj va {s} s adelantado respecto a los demás. JS8Call necesita la hora exacta.", s=d) if d > 0 else \
                    _("Tu reloj va {s} s atrasado respecto a los demás. JS8Call necesita la hora exacta.", s=-d)
        n = self.est.bd.execute("select count(*) c from js8_buzon where estado='guardado'").fetchone()["c"]
        return "" if not n else _("Tu buzón guarda 1 mensaje para otras estaciones.") if n == 1 else \
            _("Tu buzón guarda {n} mensajes para otras estaciones.", n=n)


MODO = ModoJS8
