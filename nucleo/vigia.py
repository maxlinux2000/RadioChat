"""Si el programa se queda bloqueado, deja escrito en qué punto. Sin esto, un cuelgue no deja ningún rastro."""
import faulthandler
import logging
import sys
import threading
import time
from .comun import VERSION

ESPERA = 10                                       # s sin responder para darlo por colgado


def vigila(bucle, archivo):
    """Un hilo aparte pregunta cada segundo al principal si sigue ahí."""
    visto, avisado = time.monotonic(), False

    def aqui():
        nonlocal visto
        visto = time.monotonic()

    def corre():
        nonlocal avisado
        while True:
            try:
                bucle.call_soon_threadsafe(aqui)
            except RuntimeError:                  # el programa ha acabado
                return
            time.sleep(1)
            parado = time.monotonic() - visto
            if parado < ESPERA:
                avisado = False
            elif not avisado:
                avisado = True
                logging.error("el programa no responde desde hace %.0f s: detalles en %s", parado, archivo)
                try:
                    nuevo = not archivo.exists() or archivo.stat().st_size > 200_000
                    with open(archivo, "w" if nuevo else "a", encoding="utf8") as f:
                        print(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} RadioChat {VERSION} {sys.platform}", file=f, flush=True)
                        faulthandler.dump_traceback(f, all_threads=True)
                except OSError as e:
                    logging.error("no se pudo escribir: %s", e)
    threading.Thread(target=corre, name="vigia", daemon=True).start()
