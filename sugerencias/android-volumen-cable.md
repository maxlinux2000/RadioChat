# Android: el volumen multimedia sube solo con un cable o tarjeta USB conectados

## Contexto
App Android (Java, minSdk 24) que emite audio hacia un walkie por un cable tipo
cascos (TRRS) o una tarjeta de sonido USB. El VOX del walkie hace de PTT.
Síntoma: el volumen sube solo y aparece la barra de volumen del sistema.

## Estado: qué es seguro y qué no
- Seguro: la app cambiaba STREAM_MUSIC en cada emisión y luego lo restauraba.
- Hipótesis SIN confirmar: el cable o el USB genera pulsaciones falsas de
  volumen. Los botones de unos cascos van por el hilo del micrófono (se
  distinguen por su resistencia) y una tarjeta USB puede enviar teclas HID.
  Indicio: la app usaba setStreamVolume(..., 0), sin FLAG_SHOW_UI, que no
  debería mostrar la barra; una tecla de volumen sí la muestra.
- La solución compila contra clases sustitutas del SDK; aún no está probada
  en un móvil real.

## Solución 1: no subir y bajar el volumen en cada emisión
- Antes: guardar volumen -> poner 80 % -> emitir -> restaurar.
- Ahora: se cambia solo si no está ya en su valor, y se deja puesto.
- Se restaura únicamente si la salida es el altavoz del móvil. Android guarda un
  volumen distinto por tipo de salida, así que el del cable no afecta al altavoz.
- Se ajusta DESPUÉS de comprobar con getRoutedDevice() que el audio sale por el
  dispositivo pedido. Antes se escriben 400 ms de silencio para que haya ruta.
- Durante la emisión se revisa cada 400 ms y se corrige si algo lo ha movido.
- Se relee el valor tras ponerlo: Android puede limitarlo (volumen seguro). Se
  acepta el que quede, para no insistir en bucle.

```java
/** tanto: % deseado. puesto: valor que quedó la última vez (-1 la primera). */
private int ponVolumen(int tanto, int puesto) {
    int hay = gestor.getStreamVolume(AudioManager.STREAM_MUSIC);
    if (hay == puesto) return hay;                 // nadie lo ha tocado
    int max = gestor.getStreamMaxVolume(AudioManager.STREAM_MUSIC);
    int quiero = Math.max(1, Math.round(max * tanto / 100f));
    if (hay == quiero) return hay;
    gestor.setStreamVolume(AudioManager.STREAM_MUSIC, quiero, 0);   // 0 = sin barra
    return gestor.getStreamVolume(AudioManager.STREAM_MUSIC);       // el real
}

// en el bucle de escritura del AudioTrack, con bloques de 40 ms:
int puesto = ponVolumen(volumen, -1);
for (int i = 0, n = 0; i < pcm.length && !corta; i += paso) {
    if (++n % 10 == 0) puesto = ponVolumen(volumen, puesto);
    int k = p.write(pcm, i, Math.min(paso, pcm.length - i));
    if (k < 0) throw new IllegalStateException("AudioTrack " + k);
}
```

El nivel fino hacia la radio se regula aparte, multiplicando las muestras PCM.

## Solución 2: ignorar las teclas que vienen del cable
En la Activity. Las teclas físicas del móvil siguen funcionando.

```java
static volatile int fantasmas;      // contador, se enseña en la interfaz

@Override
public boolean dispatchKeyEvent(KeyEvent e) {
    switch (e.getKeyCode()) {
        case KeyEvent.KEYCODE_VOLUME_UP:
        case KeyEvent.KEYCODE_VOLUME_DOWN:
        case KeyEvent.KEYCODE_VOLUME_MUTE:
        case KeyEvent.KEYCODE_HEADSETHOOK:
        case KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE:
            InputDevice d = e.getDevice();
            if (d == null || !delCable(d)) break;
            if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) {
                fantasmas++;
                Log.w("APP", "tecla " + e.getKeyCode() + " del cable: " + d.getName());
            }
            return true;            // consumida: ni cambia el volumen ni sale la barra
        default:
    }
    return super.dispatchKeyEvent(e);
}

private static boolean delCable(InputDevice d) {
    if (Build.VERSION.SDK_INT >= 29 && d.isExternal()) return true;    // USB
    String n = String.valueOf(d.getName()).toLowerCase(Locale.ROOT);
    return n.contains("headset") || n.contains("jack") || n.contains("usb");
}
```

## Límites
- dispatchKeyEvent solo recibe teclas con la Activity en primer plano. Con otra
  app delante o la pantalla apagada, el volumen puede moverse; lo corrige la
  Solución 1 al emitir.
- La clavija de cascos puede no figurar como externa: por eso se mira también el
  nombre, que depende del fabricante. Puede haber que ajustar la lista.
- Una MediaSession con VolumeProvider podría recibir las teclas en segundo
  plano, pero también capturaría las del propio móvil. No se ha usado.

## Cómo confirmar la causa
1. Cerrar la app, dejar el cable conectado y hacer entrar audio por la radio.
   Si sale la barra, es el cable o el USB.
2. `adb shell getevent -lt` muestra KEY_VOLUMEUP y qué dispositivo lo envía. Con
   el puerto USB ocupado, usar adb por wifi.
3. `adb shell dumpsys audio` lista los últimos cambios de volumen y, según la
   versión, la app que los pidió.
4. Contador en la app: si la barra sale y `fantasmas` sigue en 0, o el nombre
   del dispositivo no está en la lista o la causa es otra.

## Referencia
APRSdroid (github.com/ge0rg/aprsdroid) no cambia el volumen del sistema: solo
pone al máximo el volumen de su propio AudioTrack y deja el resto al usuario.