"""Mensajes largos, en partes, como los SMS: «(1/3 K7) texto». Descrito en modos/rattlegram/PROTOCOLO.md.

Cada parte es un mensaje normal, con su confirmación y sus reintentos, así que cruza repetidores y puentes y se lee también en
las versiones anteriores. Quien las recibe las junta en la pantalla (web/partes.js). Es la misma forma que en Android.
"""
import random
import re

MAX_PARTES = 9
BYTES_PARTE = 117                                 # con el indicativo de un repetidor o un puente delante, sigue cabiendo
CIFRAS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RE_PARTE = re.compile(r"^\(([1-9])/([2-9]) ([0-9A-Z]{2})\)( ?)(.*)$", re.S)
RE_PIDE = re.compile(r"^PARTE\? ([0-9A-Z]{2}) ([1-9](?:,[1-9])*)$")


def trocea(texto, ident=None):
    """Lista de textos listos para enviar. Un espacio tras el paréntesis: se cortó entre palabras. Sin él: en medio de una."""
    ident = ident or random.choice(CIFRAS) + random.choice(CIFRAS)
    sitio, trozos, pega = BYTES_PARTE - 9, [], " "
    while texto:
        n = len(texto) if len(texto.encode()) <= sitio else len(texto.encode()[:sitio].decode("utf8", "ignore"))
        if n < len(texto):
            e = texto.rfind(" ", 1, n + 1)
            if e > n // 2:
                trozos.append((pega, texto[:e]))
                texto, pega = texto[e + 1:], " "
                continue
            while n > 1 and texto[n - 1] in " \n":      # un hueco en el borde se perdería por el camino
                n -= 1
        trozos.append((pega, texto[:n]))
        texto, pega = texto[n:], ""
    if len(trozos) > MAX_PARTES:
        return None
    return [f"({i}/{len(trozos)} {ident}){p}{t}" for i, (p, t) in enumerate(trozos, 1)]
