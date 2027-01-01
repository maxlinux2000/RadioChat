"""Lo que todo modo debe ofrecer. Ver modos/LEEME.md para hacer uno nuevo."""
from dataclasses import asdict, dataclass, field
from nucleo.comun import MAX_TEXTO
from nucleo.idioma import _


@dataclass
class Ajuste:
    """Una opción del modo. El panel de control la dibuja sola."""
    clave: str
    etiqueta: str
    defecto: object
    tipo: str = "texto"                           # texto | numero | si | lista
    ayuda: str = ""
    opciones: list = field(default_factory=list)  # lista: [(valor, etiqueta)]
    minimo: int = 0
    maximo: int = 100                             # numero: tope; texto: largo máximo
    si: tuple = ()                                # (otro ajuste, valor): solo sale en el panel con ese valor puesto
    oculto: bool = False                          # se guarda pero no sale en el panel

    def limpia(self, v):
        if self.tipo == "si":
            return int(bool(int(v or 0)))
        if self.tipo == "numero":
            return min(self.maximo, max(self.minimo, int(v)))
        v = str(v).strip()
        if self.tipo == "lista" and v not in [o[0] for o in self.opciones]:
            raise ValueError(_("{e}: opción no válida", e=self.etiqueta))
        if self.tipo == "texto" and len(v) > self.maximo:
            raise ValueError(_("{e}: {n} caracteres como máximo", e=self.etiqueta, n=self.maximo))
        return v


class Modo:
    clave = ""                                    # corta y fija: queda en la base de datos
    nombre = ""                                   # lo que se lee en el interruptor
    programa = ""                                 # interruptor de arriba: con quién se habla. Si no se pone, el nombre
    protocolo = ""                                # interruptor de abajo: cómo se transmite
    descripcion = ""
    orden = 100                                   # posición en el interruptor
    velocidades = []                              # objetos con .clave y .nombre
    ajustes = []
    preguntas = []                                # [(texto, ayuda)]: botones de la conversación
    actividad = False                             # lleva un registro de respuestas y consultas, que sale en la barra derecha
    llamada = False                               # tiene CQ, aparte del anuncio
    anuncio_al_empezar = False                    # anunciarse nada más arrancar

    def __init__(self, est):
        self.est = est

    # --- comodidades
    def opcion(self, clave):
        return self.est.cfg["modos"][self.clave][clave]

    @property
    def activo(self):
        """True si su radio transmite en este modo. Si no, escucha pero no transmite."""
        return self.est.red == self.clave

    # --- recepción
    def escucha(self, x):
        """Audio a 12 kHz (float32). Corre en otro hilo: no toques aquí la estación. Devuelve una lista."""
        return []

    def atiende(self, cosa, fin):
        """Cada elemento devuelto por escucha(). `fin` = hora del reloj de la última muestra oída."""

    def tic(self):
        """Se llama varias veces por segundo."""

    def reinicia(self):
        """El equipo no daba abasto y se ha tirado audio: olvida lo que estuviera a medias."""

    # --- envío
    def prepara(self, otro, texto, via=""):
        """Valida lo que escribe la persona. Devuelve dict(texto=, modo=, ident=, via=) o lanza ValueError."""
        raise NotImplementedError

    def duracion(self, otro, texto, via=""):
        """dict(s=segundos en antena, sale=texto tal como saldrá)."""
        return dict(s=0)

    async def despacha(self, f):
        """Transmite el mensaje f (fila de la base de datos) y le pone estado con est.pon_estado()."""
        raise NotImplementedError

    async def anuncia(self):
        """Dice quién es la estación y dónde está."""

    async def llama(self):
        """Llamada general (CQ). Solo en los modos con llamada = True, que además tienen anuncio con botón propio."""

    def lista(self, f):
        """¿Toca ya volver a intentar un mensaje que estaba en espera?"""
        return False

    def repasa(self, f):
        """¿Toca preguntar por un mensaje «en camino» del que no se sabe nada? Se le vuelve a pasar a despacha()."""
        return False

    def repetible(self, m):
        """¿Se ofrece «Repetir» en un mensaje ya transmitido?"""
        return False

    def vias(self, otro):
        """Otras formas de llegar a esa estación: [(valor, etiqueta)]. El valor vuelve en prepara()."""
        return []

    def admite(self, otro):
        """¿Vale como destinatario un nombre que no tiene forma de indicativo?"""
        return False

    # --- puente con la otra radio (ver nucleo/puente.py)
    def distancia(self, ind):
        """Intermediarios hasta esa estación en este modo: 0 si se la oye, 99 si no se sabe llegar."""
        v = {c["indicativo"] for c in self.est.vecinos(self.clave)}
        return 0 if ind in v else min((l[ind] for x, l in self.est.enlaces(self.clave).items() if x in v and ind in l), default=99)

    def puentea(self, autor, destino, texto):
        """Un mensaje que viene de la otra radio. Devuelve lo mismo que prepara(), o None si no se puede."""
        t = f"{autor}> {texto}"
        return self.prepara(destino, t if len(t) <= MAX_TEXTO else t[:MAX_TEXTO - 1] + "…")

    def puente_entregado(self, autor, ref, destino):
        """Lo que `autor` mandó por aquí ha llegado a `destino` por la otra radio. `ref` es la que se dio a cruza()."""

    # --- información para la web
    def contacto(self, c):
        """Añade datos a la ficha de una estación oída."""

    def periodo_anuncio(self):
        """Segundos entre anuncios, o 0 si no se repiten. Un modo puede espaciarlos si el canal se llena."""
        return self.est.cfg["anuncio_min"] * 60

    def lejanas(self):
        """Estaciones que solo se alcanzan a través de otra: {nombre: (intermediarios, primera)}."""
        return {}

    def aviso(self):
        """Una frase para la persona, o ''."""
        return ""

    def ficha(self):
        return dict(clave=self.clave, nombre=self.nombre, descripcion=self.descripcion,
                    programa=self.programa or self.nombre, protocolo=self.protocolo,
                    llamada=self.llamada, actividad=self.actividad, velocidades=[dict(clave=v.clave, nombre=v.nombre) for v in self.velocidades],
                    ajustes=[asdict(a) for a in self.ajustes if not a.oculto], preguntas=self.preguntas)
