# Cómo añadir un modo

Cada carpeta de `modos/` es un modo. Para añadir uno, crea la tuya con un `__init__.py` que defina `MODO`
y reinicia RadioChat: aparece solo en el interruptor, y sus ajustes en el panel de control. No hay que tocar nada más.
Si falla al cargarse, el programa lo dice en la terminal y sigue con los demás.

El núcleo ya se ocupa del audio, el PTT, la base de datos, la cola de mensajes, el botón Parar y la web.
Un modo solo tiene que saber **convertir audio en mensajes y mensajes en audio**.

## Ejemplo completo
Emite un pitido y reconoce los de otros:

```python
import asyncio
import time
import numpy as np
from modos.base import Ajuste, Modo


class Pitido(Modo):
    clave = "pitido"            # corta y para siempre: se guarda en la base de datos
    nombre = "Pitido"           # lo que se lee en el interruptor
    # programa, protocolo = "RadioChat", "Pitido"     para que salga como un protocolo más de RadioChat, en el interruptor de abajo
    descripcion = "Ejemplo: manda un tono de un segundo"
    ajustes = [Ajuste("tono", "Tono (Hz)", 1000, "numero", minimo=500, maximo=2500)]

    def __init__(self, est):
        super().__init__(est)
        self.seguidos = 0

    # --- recibir
    def escucha(self, x):       # en otro hilo: solo cuentas, sin tocar self.est
        fase = np.exp(-2j * np.pi * self.opcion("tono") * np.arange(len(x)) / 12000)
        pureza = 2 * abs(np.dot(x, fase)) ** 2 / (len(x) * np.dot(x, x) + 1e-12)
        self.seguidos = self.seguidos + len(x) if pureza > 0.5 else 0
        if self.seguidos > 6000:
            self.seguidos = -12000
            return ["pitido"]
        return []

    def atiende(self, cosa, fin):
        self.est.guarda(otro="TODOS", autor="?", mio=0, texto="¡Pitido!", hora=time.time(),
                        estado="recibido", red=self.clave)

    # --- enviar
    def prepara(self, otro, texto, via=""):
        if otro != "TODOS":
            raise ValueError("Los pitidos son para todos")
        return dict(texto=texto)

    async def despacha(self, f):
        self.est.pon_estado(f["n"], "enviando")
        await self.est.canal_libre()
        fs = self.est.audio.fs
        x = self.est.amplitud * np.sin(2 * np.pi * self.opcion("tono") * np.arange(fs) / fs)
        async with self.est.antena:
            await self.est.suena(x.astype(np.float32))
        self.est.pon_estado(f["n"], "enviado")


MODO = Pitido
```

`pruebas/prueba_modulos.py` instala este mismo ejemplo y comprueba que funciona.

## Lo que ofrece la estación (`self.est`)
| | |
|---|---|
| `est.yo`, `est.grupos`, `est.cfg` | nombre propio, grupos y ajustes generales |
| `async with est.antena` + `est.suena(audio)` | transmite: PTT, audio y soltar. El audio va a `est.audio.fs` |
| `est.canal_libre()` | espera a que nadie esté hablando |
| `est.guarda(...)`, `est.pon_estado(n, estado)` | mensajes; con `estado="cola"` saldrán cuando toque |
| `est.oido(nombre, self, snr, ...)` | apunta una estación oída |
| `est.enlaza(vecino, [(nombre, intermediarios, zona o None)], self)` | apunta a quién alcanza una estación: sale en la agenda y en el mapa |
| `est.puede_contestar(nombre)` | tope de respuestas automáticas por minuto |
| `est.nuevo(...)` | True la primera vez que se ve algo, para no duplicar |
| `est.tarea(corrutina)` | trabajo en segundo plano |

Todos los modos escuchan a la vez, pero **solo transmite el elegido**: compruébalo con `self.activo` antes de contestar.
Lo demás que se puede ofrecer (anuncios, vías, consultas rápidas, avisos) está comentado en `modos/base.py`.

`nucleo/modem.py` trae un módem 8-FSK con corrección de errores para modos parecidos a JS8 o FT8; un modo con otra
modulación trae el suyo. `modos/chat/` y `modos/js8/` son los dos ejemplos grandes.

## Dos radios y puente
Con dos radios, `self.est` es la radio de tu modo: `antena`, `suena()`, `canal_libre()`, `amplitud`, `previo` y `reservado` son los suyos, y lo
demás lo pide ella a la estación. Usa siempre `red=self.clave` al guardar o mandar, porque la persona puede estar escribiendo en otro modo.

Para que tu modo participe en el puente (`nucleo/puente.py`), al recibir un mensaje que no sea para ti llama a
`self.est.puente.cruza(self, autor, destino, texto)`. Lo que llega de la otra radio pasa por `puentea()`, que ya funciona si tienes `prepara()`.
Los avisos de entrega son opcionales: `puente_entregado()`.
