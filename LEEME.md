# RadioChat

Chat por radio con interfaz web, pensado para 27 MHz en SSB. Todo va en claro. Antes se llamaba JS8Chat.
Cada **modo** es un módulo; vienen dos y se cambia con el interruptor de arriba a la izquierda.

| | RadioChat | JS8Call |
|---|---|---|
| Habla con | otros RadioChat | JS8Call original y RadioChat en este modo |
| 128 caracteres | unos 8 s | de 1 a 3 min |
| Texto | todo, con emojis | mayúsculas; sin acentos si pides confirmación |
| Reloj | da igual | en hora (Debian lo hace solo con Internet) |
| Si no llega | repite, reenvía y guarda hasta 72 h | lo repites tú, o lo dejas en un buzón |

Probado en simulación, por tarjeta de sonido y contra JS8Call 2.2.0 original; todavía no en el aire.
Para crear un modo nuevo: `modos/LEEME.md`.

## Instalar en Debian 13
```
unzip RadioChat.zip
cd radiochat
bash instalar.sh
./radiochat
```
Se abre http://127.0.0.1:8073. Si tenías JS8Chat, la primera vez copia tus mensajes y ajustes; ciérralo antes.
Sin emisora: `./radiochat --dev 4` abre 4 sesiones simuladas que hablan entre ellas.

## Conectar la emisora con una EasyDigi o parecida
| Interfaz | Emisora |
|---|---|
| salida del ordenador → transformador → **audio TX** | entrada de audio del conector de micro |
| **audio RX** → transformador → entrada del ordenador | salida auxiliar o de altavoz externo |
| **PTT** (colector del optoacoplador) | patilla PTT del micro |
| **GND** del lado radio (emisor del optoacoplador) | masa del micro |

- Las patillas del micro cambian de una emisora a otra aunque el conector sea igual: mira su manual.
- Comprueba que el PTT de tu emisora sea «a masa» (se transmite al unir PTT con GND). En muchas CB hay además un
  contacto que conmuta la recepción: si al enchufar la interfaz deja de oírse, falta ese puente.
- No unas la masa del ordenador con la de la radio: los transformadores están para eso.
- La entrada de micro es muy sensible. Si el nivel mínimo ya satura, hace falta un atenuador, por ejemplo 100 kΩ en serie
  y 1 kΩ a masa en el lado de la radio.

### Ajuste, por este orden
1. Emisora **apagada**. ☰ → PTT: «Puerto serie (USB)», elige el puerto y la línea RTS. Guarda.
2. Enciéndela con carga artificial y pulsa «Probar solo el PTT»: debe pasar a transmitir 1 segundo **y volver**.
   Si no transmite, prueba DTR, o las dos. Si se queda transmitiendo, desenchufa el USB.
3. Elige las tarjetas de audio. En recepción, sube el volumen hasta que el medidor diga «correcto».
4. «Transmitir 2 s de tono»: sube el nivel hasta que el ALC o la potencia dejen de crecer y baja un poco.
   Quita compresor, eco, roger beep y ganancia de micro.
5. Pon «Tono previo» en 100 ms: con PTT por cable no hacen falta los 300 del VOX.

Con los modos digitales la emisora transmite a potencia continua: empieza bajo y vigila que no se caliente.

### Si algo falla
- **No aparece el puerto:** si está instalado `brltty`, se queda con los adaptadores CH340: `sudo apt remove brltty`.
- **Sin permiso:** `ls -l /dev/ttyUSB0` debe decir `root dialout`. Si dice `root root`, ejecuta otra vez `bash instalar.sh`:
  pone una regla de udev que lo corrige sin reiniciar. Después cierra la sesión y vuelve a entrar.
- **Al enchufar el USB o arrancar el ordenador la radio transmite un instante:** es normal en estos adaptadores.
  Enciende la emisora después.

## Modo RadioChat
- **Anuncio** cada 15 min (ajustable): nombre, zona y a quién oyes. Las novedades se repiten una vez.
- **Reenvío** hasta 3 intermediarios si no oyes al destinatario.
- **En espera:** sin respuesta tras 4 intentos se guarda y sale cuando se vuelva a oír al otro.

## Modo JS8Call
- Texto libre, `MSG` con ACK, `INFO?`, `SNR?`, `GRID?`, `HEARING?`, `STATUS?`, `AGN?`, `QUERY CALL`, CQ y @ALLCALL.
- **Buzón para terceros:** al escribir a quien no se oye, elige «Dejarlo en el buzón de…» encima del mensaje.
  Tu estación también guarda los que le dejen y los entrega cuando el dueño se anuncia o pregunta (`QUERY MSGS`).
- Si otra estación dice que guarda algo para ti, RadioChat lo pide y lo confirma solo.
- **Relevo:** «Que lo reenvíe…». JS8Call original solo entiende el camino de vuelta con nombres de radioaficionado,
  así que con nombres de CB la confirmación puede no volver; el buzón sí funciona.
- Un JS8Call recién instalado pregunta a su operador antes de contestar.

## Aspecto
En el panel de control, apartado **Aspecto**. Se aplica al momento.
- **Tema:** automático (el del sistema), claro u oscuro. Cada navegador recuerda el suyo.
- **Fondo de las conversaciones:** el dibujo de RadioChat (uno por tema), tu propia imagen o liso. Tu imagen se guarda con
  tus datos, reducida a 2560 píxeles como mucho.

## Agenda
Botón **Agenda**, arriba a la izquierda. Se llena sola.
- **Conexión directa:** las que has oído en la última hora. De cada una cuelgan las que se alcanzan **a través de ella**;
  una misma estación puede salir en varias.
- **Sin conexión ahora:** las que se conocen de antes. Se pueden quitar; si se las vuelve a oír, vuelven.
- **Nota** de hasta 60 caracteres junto al nombre, por ejemplo el operador. Se queda en tu ordenador, no se transmite.
- En modo RadioChat cada anuncio dice a qué estaciones se llega y su zona, de 7 en 7 si hay más.
- En modo JS8Call no se transmite nada más: se deduce de lo que se oye (quién da SNR o ACK a quién). Con `HEARING?` se
  sabe más. La zona de las indirectas solo se conoce si se oye su respuesta a `GRID?`.

**Tráfico** (estimado con velocidad Normal y anuncios cada 15 min): con 10 estaciones que se oyen todas, los anuncios
ocupan un 7 % del canal (6 % en la 0.7). Si van a pasar del 10 %, el programa los espacia solo, hasta unos 27 min.

## Mapa
Botón **Mapa**, arriba a la izquierda. Funciona sin Internet: los datos van dentro del programa (5 MB).
- La cuadrícula cambia con el zoom: `IN` → `IN80` → `IN80DK` → `IN80DK52`.
- Círculo verde: estación directa. Rombo morado: indirecta, unida a la que la alcanza. Gris: sin conexión ahora.
- Las que no han dicho su zona no se pueden situar; la leyenda dice cuántas son.
- Pulsa en una para ver distancia y rumbo, y abrir su conversación.
- Pulsa en cualquier punto para saber su localizador o ponerlo como tu zona. Busca pueblos, estaciones y localizadores.
- Llega hasta carreteras principales y pueblos de más de 1000 habitantes; no tiene calles.

Datos: Natural Earth (dominio público) y GeoNames (CC BY 4.0).

## Grupos
En ☰ → Grupos escribe los tuyos (`@MADRID @SIERRA`). Funcionan en los dos modos, sin confirmación.

## ✓
✓ transmitido, en camino o en un buzón · ✓✓ confirmado por el destinatario.

## Desde el móvil, en tu red
`./radiochat --host 0.0.0.0 --clave TU_CLAVE`. La conexión no va cifrada: no la expongas a Internet.

## Por dentro
`radiochat.py` servidor · `nucleo/` audio, PTT, módem y estación · `modos/` un modo por carpeta · `web/` interfaz ·
`pruebas/` (por ejemplo `entorno/bin/python pruebas/prueba_enlace.py`).
Licencia GPLv3; el módem y el modo JS8Call derivan de JS8Call y WSJT-X.
