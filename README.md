<p align="center"><img src="empaqueta/icono.svg" width="120" alt="RadioChat"></p>
<h1 align="center">RadioChat</h1>
<p align="center">Mensajes cortos por radio, con aspecto de chat. Pensado para CB (27 MHz) en banda lateral.</p>

<p align="center">
  <a href="README.md"><img src="docs/banderas/es.svg" width="24" alt=""> <b>Español</b></a> &nbsp;·&nbsp;
  <a href="README.en.md"><img src="docs/banderas/en.svg" width="24" alt=""> English</a> &nbsp;·&nbsp;
  <a href="README.fr.md"><img src="docs/banderas/fr.svg" width="24" alt=""> Français</a> &nbsp;·&nbsp;
  <a href="README.it.md"><img src="docs/banderas/it.svg" width="24" alt=""> Italiano</a> &nbsp;·&nbsp;
  <a href="README.de.md"><img src="docs/banderas/de.svg" width="24" alt=""> Deutsch</a>
</p>

<p align="center"><a href="../../releases/latest"><b>⬇ Descargar</b></a> &nbsp; <a href="../../actions/workflows/paquetes.yml"><img src="../../actions/workflows/paquetes.yml/badge.svg" alt="Compilación"></a></p>

![Conversación en RadioChat](docs/img/chat.es.webp)

Escribes, y RadioChat transmite el texto como sonido por tu emisora. No necesita Internet ni servidores: las estaciones hablan
entre ellas, y las que oyen a otras hacen de puente.

- **Tres modos** en el mismo programa: **RadioChat**, rápido; **JS8Call**, compatible con el programa original; y **Rattlegram**,
  para walkies con VOX, compatible con la app de Android.
- **Dos radios a la vez**, por ejemplo la CB y un walkie PMR, con un puente que pasa los mensajes de una a otra.
- **Confirmación y reenvío:** repite lo que se pierde, pasa por estaciones intermedias y guarda los mensajes hasta 72 horas.
- **Línea de visión** entre dos puntos, con el perfil del terreno. El sitio elegido se manda por radio, y el móvil lleva hasta él con una brújula.
- **Mando a distancia** para encender y apagar por radio tus repetidores, también los que son un móvil. La clave se pasa con un código QR.
- **Agenda** que se llena sola, con las estaciones directas y las que se alcanzan a través de otras.
- **Mapa mundial con cuadrícula Maidenhead**, que funciona sin conexión.
- Tema claro y oscuro, fondo propio y cinco idiomas.

> **Todo va en claro.** Cualquiera que esté en la frecuencia puede leerlo. El programa además **transmite solo**: se anuncia cada
> 15 minutos y contesta a consultas. Comprueba qué permite la normativa de tu país en cuanto a frecuencias, potencia y modos.

| Agenda | Mapa |
|---|---|
| ![Agenda](docs/img/agenda.es.webp) | ![Mapa](docs/img/mapa.es.webp) |

## Instalar
Descarga el archivo de tu sistema en [Releases](../../releases/latest). Se abre en tu navegador, en `http://127.0.0.1:8073`.

| Sistema | Archivo | Cómo se abre |
|---|---|---|
| **Linux** (2018 o posterior) | `…-linux-x86_64.AppImage`<br>`…-linux-aarch64.AppImage` (Raspberry Pi de 64 bits) | `chmod +x RadioChat-*.AppImage` y doble clic |
| **Windows** 10 y 11, 64 bits | `…-windows-x64-portable.zip` | Descomprime y abre `RadioChat.exe`. No se instala. Para llevarlo en un USB, crea al lado un `portable.txt` vacío |
| **macOS** 10.15 o posterior, Intel | `…-macos-intel.dmg` | Arrastra RadioChat a Aplicaciones |
| **macOS** 11 o posterior, serie M | `…-macos-apple-silicon.dmg` | Arrastra RadioChat a Aplicaciones |

**Linux:** la primera vez que lo abres, el AppImage se añade solo al menú de aplicaciones, con su icono. Si mueves el archivo, ábrelo una vez desde su nuevo sitio.

Los programas no llevan firma comercial, así que la primera vez el sistema avisa:
- **Windows:** «Más información» y «Ejecutar de todas formas».
- **macOS:** ábrelo una vez, y después Ajustes del Sistema → Privacidad y seguridad → «Abrir igualmente». Permite el micrófono: es por
  donde entra el audio de la emisora.

Para apagarlo: el botón ⏻, arriba, junto al nombre. Cerrar la pestaña no lo para.

### Probarlo sin emisora
☰ → Modo desarrollador → **Abrir laboratorio**: varias estaciones simuladas que hablan entre ellas. Con «En cadena» se ve el reenvío.

## Conectar la emisora
Sirve cualquier interfaz con audio de entrada y salida, y PTT por puerto serie USB (EasyDigi y parecidas), VOX o Hamlib.

| Interfaz | Emisora |
|---|---|
| Salida del ordenador → transformador → **audio TX** | Entrada de audio del conector de micro |
| **Audio RX** → transformador → entrada del ordenador | Salida auxiliar o de altavoz externo |
| **PTT** (colector del optoacoplador) | Patilla PTT del micro |
| **GND** del lado radio (emisor del optoacoplador) | Masa del micro |

Las patillas del micro cambian de una emisora a otra: mira su manual. No unas la masa del ordenador con la de la radio.

1. Con la emisora **apagada**, abre ☰, elige el PTT, su puerto y la línea RTS, y guarda.
2. Enciéndela con carga artificial y pulsa «Probar solo el PTT»: debe transmitir 1 segundo **y volver**. Si no transmite, prueba DTR.
   Si se queda transmitiendo, desenchufa el USB.
3. Elige las tarjetas de audio y sube el volumen de recepción hasta que el medidor diga «correcto».
4. Pulsa «Transmitir 2 s de tono», sube el nivel hasta que el ALC empiece a moverse y baja un poco. Quita compresor, eco y roger beep.
5. Con PTT por cable, pon «Tono previo» en 100 ms.

Los modos digitales transmiten a potencia continua: empieza bajo y vigila que la emisora no se caliente.

### Permiso del puerto USB
Solo en Linux, y una sola vez. Si aparece «sin permiso», ejecuta esto; después cierra la sesión y vuelve a entrar:
```
./RadioChat-*.AppImage --permisos-usb
```
Si el puerto no aparece y tienes instalado `brltty`, se queda con los adaptadores CH340: `sudo apt remove brltty`.

## Dos radios y puente
Con dos tarjetas de audio USB puedes tener la CB y un walkie a la vez. En ☰ → **Segunda radio**, actívala, elige su modo (Rattlegram),
sus tarjetas y el PTT, y guarda. RadioChat recuerda cada tarjeta por su nombre y su conector USB, no por el número que le dé el
sistema: si una no está, lo dice y no usa otra en su lugar. En Linux, al volver a enchufarla se abre sola.

**Walkie con VOX:** deja «Tono previo» en unos 600 ms, y súbelo si se pierde el principio. Pon la sensibilidad del VOX al máximo y quita
el roger beep. Si los mensajes llegan pero no los ✓✓, sube «Espera antes de contestar» en Modos → Rattlegram.

**Red y repetidor:** los mensajes pasan de walkie en walkie hasta quien no se oye directamente. Una estación en un sitio alto puede hacer de
repetidor para todos: actívalo en Modos → Rattlegram → Repetidor. Es la misma red que usa RadioChat para Android; está descrita en
[PROTOCOLO.md](modos/rattlegram/PROTOCOLO.md).

**Puente:** el interruptor sale bajo la lista de conversaciones. Pasa lo escrito para todos, para tus grupos y para alguien que solo se
oye en la otra radio, con el nombre del autor delante (`30ABC1> hola`) o detrás en JS8Call (`HOLA *DE* 30ABC1`). Lo que ya ha cruzado un
puente no vuelve a cruzar. JS8Call tarda de 1 a 3 minutos por mensaje: si el walkie tiene mucho tráfico, parte se quedará sin pasar.

> En PMR446 muchos países no admiten datos, ni estaciones fijas o repetidores. Consulta tu normativa antes de usar el puente ahí.

## Mensajes largos, notas y copia de seguridad
- **Mensajes largos:** si pasan de 128 letras salen en partes, como los SMS, hasta 9. Antes de enviar se ve cuántas son y cuánto tardarán. Cada una se
  confirma por separado y al otro lado se ven como un solo mensaje. Si falta alguna, se puede pedir. Las versiones anteriores leen las partes sueltas.
- **Mis notas:** una conversación contigo mismo que nunca se transmite. Con ⋮ se guarda en ella cualquier mensaje, o se manda una nota a otra estación.
- **Buscar:** la lupa de cada conversación. No distingue acentos ni mayúsculas.
- **Copia de seguridad:** ☰ → *Guardar una copia*. Lleva mensajes, agenda, ajustes, fondo y claves del mando, y se abre también en Android.

| Dónde está | Linux | macOS | Windows |
|---|---|---|---|
| Mensajes, agenda y relieve | `~/.local/share/radiochat` | `~/Library/Application Support/RadioChat` | `%LOCALAPPDATA%\RadioChat` |
| Ajustes y claves del mando | `~/.config/radiochat` | igual | `%APPDATA%\RadioChat` |
| Registro | `~/.local/state/radiochat` | `~/Library/Logs/RadioChat` | `%LOCALAPPDATA%\RadioChat` |

## Avisos del tiempo por radio
Quien está en el monte sin cobertura pregunta por radio, y el ordenador de casa le contesta con los avisos oficiales de AEMET para su posición.
No hay IA de por medio: RadioChat lee los datos de [mcp-meteo](https://github.com/maxlinux2000/mcp-meteo), instalado en el mismo ordenador
(`~/IA/MCP/meteo`, o `$IA_DIR/MCP/meteo`). Si no está en marcha, lo arranca; al salir para solo el que arrancó.

- **Preguntar:** desde un ordenador, el botón `METEO?`; desde un móvil, toca el nombre de la estación → *Pedir los avisos del tiempo aquí*.
  También vale escribir `METEO? IN80DK`. Funciona en los modos RadioChat y Rattlegram.
- **Avisar a todos:** *Ajustes → Avisar a todos del mal tiempo en mi zona*. Transmite cuando aparece o cambia un aviso, cada hora mientras dure
  y al terminar. Viene apagado.
- **Tres respuestas distintas:** el aviso, «sin avisos oficiales» o «NO SE SABE». Sin Internet, con datos de más de una hora o fuera de la
  zona vigilada nunca dice que no haya avisos. Siempre va la hora del dato.

Son avisos por comarcas, no una previsión de tu valle. Si ves tormenta, no esperes a la radio.

## Mando a distancia
El botón **Mando** abre una barra a la derecha. Sirve para parar y reanudar por radio un repetidor tuyo, sin subir al monte.

1. En **Añadir un aparato** escribe el nombre del repetidor y pulsa **Crear clave y QR**. Queda en la lista de aparatos controlados.
2. Si el repetidor es un **móvil**, escanéalo desde él: *Radio → Mando a distancia → Escanear QR*. Si es otro **ordenador**, escribe la clave en su
   barra Mando, en «Dejar que controlen este ordenador».
3. Para mandar también desde tu móvil, escanea con él ese mismo QR.

Puedes apagarlo sin plazo o de 1 a 24 horas, y vuelve solo. La contestación dice cómo ha quedado y, si es un móvil, la batería que tiene.
Las órdenes van en claro, como todo, pero llevan un código que solo vale una vez. Quien las oiga no puede repetirlas ni inventar otras.
Quien vea el QR sí puede mandar: no lo publiques. Funciona en RadioChat y Rattlegram, no en JS8Call.

## Línea de visión
En **Mapa → Línea de visión** pones dos puntos, A y B, tocando el mapa o escribiendo un localizador, unas coordenadas o una estación. Verás el perfil
del terreno, si se ven y cuánto habría que subir las antenas. **Subir al alto más cercano** lleva el punto a la cima que tenga a menos de 500 m.

La primera vez hay que descargar el relieve de esa zona: unos 11 MB por cada cuadrado de 1° × 1°. Después funciona sin conexión. Es lo único que RadioChat pide a
Internet, y solo cuando pulsas Descargar.

Con **Enviar A a…** mandas el sitio a otra estación. Si tiene RadioChat para Android, abre el mensaje y una brújula le dice hacia dónde ir y cuánto falta, en línea recta.

**Zonas vistas desde A** pinta el mapa alrededor de ese punto: verde, se ve bien; amarillo, se ve justo; rojo, tapado. Pon A donde necesites llegar y busca para B un sitio verde. Vale para la altura
de antena que hayas puesto en B: con más altura salen más zonas. No dice hasta dónde llega tu potencia.

El cálculo no ve edificios ni árboles. Está pensado para VHF y UHF; en CB la onda rodea mejor los obstáculos, y puede oírse aunque salga tapado.
Relieve: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles), de Mapzen, con [estas fuentes](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

## Los tres modos
Se eligen con dos interruptores. El de arriba es el programa con el que hablas: **RadioChat** o **JS8Call**. El de abajo, el protocolo con el que se
transmite: **JS8** o **Rattlegram**. JS8Call solo tiene JS8, así que al elegirlo el protocolo cambia solo. RadioChat con JS8 usa su propio formato,
que JS8Call no entiende.

| | RadioChat JS8 | JS8Call | RadioChat Rattlegram |
|---|---|---|---|
| Habla con | Otros RadioChat | JS8Call original y RadioChat en este modo | Otros RadioChat y la app Rattlegram |
| 128 caracteres | Unos 8 s | De 1 a 3 min | Menos de 2 s |
| Texto | Todo, con emojis | Mayúsculas; sin acentos si pides confirmación | Todo, con emojis; 170 bytes en total |
| Reloj | Da igual | En hora, con menos de 1 s de error | Da igual |
| Si no llega | Repite, reenvía y guarda | Lo repites tú, o lo dejas en el buzón de otra estación | Repite. La app no confirma |

**Heartbeat y CQ en JS8Call.** En ese modo hay dos botones. **Heartbeat** dice que estás a la escucha; los demás contestan solos con la señal con la que te reciben. **Anunciarme (CQ)** es la llamada
general, para que alguien te hable. El heartbeat se repite según *☰ → Modos → JS8Call → Heartbeat*, con los intervalos del programa original: a petición, 10, 15, 30, 60 o los minutos que quieras.
Entre paréntesis, en el botón, lo que falta para el próximo.

**Actividad en JS8Call.** La tira plegada de la derecha lleva la cuenta de lo nuevo. Al desplegarla se ve quién contesta a tu heartbeat y con qué señal te recibe, quién te pide algo (INFO?, SNR?…) y qué se le ha
contestado. En *Todo* salen también los heartbeats de los demás. Pulsa una línea para abrir la conversación con esa estación. Se guardan las 300 últimas.

✓ transmitido, en camino o en un buzón · ✓✓ confirmado por el destinatario.

## Desde el móvil, en tu red
Abre el programa con `--host 0.0.0.0 --clave TU_CLAVE` y entra desde el móvil a la dirección del ordenador, puerto 8073.
La conexión no va cifrada: no la expongas a Internet. `--help` muestra las demás opciones.

## Compilar
| Paquete | Orden | Dónde |
|---|---|---|
| AppImage | `bash empaqueta/appimage.sh` | Cualquier Linux; solo necesita `curl` y `tar` |
| Windows portable | `powershell -ExecutionPolicy Bypass -File empaqueta\windows.ps1` | Windows con Python 3.13 |
| DMG | `bash empaqueta/macos.sh` | Un Mac del mismo tipo, con Python 3.13 |

El resultado queda en `salida/`. En GitHub lo hace todo `.github/workflows/paquetes.yml`: al subir
una etiqueta compila, prueba y publica la versión. La etiqueta debe coincidir con `VERSION` en `nucleo/comun.py`:
```
git tag v0.21.0 && git push origin v0.21.0
```
Para usarlo desde el código en Debian o Ubuntu: `bash instalar.sh` y `./radiochat`.

## Por dentro
`radiochat.py` servidor · `nucleo/` audio, PTT, módem y estación · `modos/` un modo por carpeta · `web/` interfaz · `idiomas/`
traducciones · `empaqueta/` paquetes · `pruebas/`. Para añadir un modo: [modos/LEEME.md](modos/LEEME.md). Los modos propios también
pueden ir en la carpeta de datos, dentro de `modos/`.

## Estado y licencia
Programa experimental. Probado en simulación, por tarjeta de sonido y contra JS8Call 2.2.0; aún con poca experiencia en el aire.

Licencia [GPL-3.0](LICENSE). El módem y el modo JS8Call derivan de [JS8Call](https://github.com/js8call/js8call) y WSJT-X.
El módem de Rattlegram es de [aicodix](https://github.com/aicodix/rattlegram), con licencia propia en `modos/rattlegram/fuente/`.
Mapa: Natural Earth (dominio público) y GeoNames (CC BY 4.0).
