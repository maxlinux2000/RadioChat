"""Conmutación de la radio: VOX, puerto serie (RTS/DTR) o rigctld de Hamlib."""
import asyncio
from .idioma import _
from .sistema import MAC, WINDOWS


class PTT:
    def __init__(self, cfg):
        self.tipo, self.puerto, self.linea = cfg["ptt"], cfg["ptt_puerto"], cfg["ptt_linea"]
        self.rig, self.serie = cfg["rigctld"], None

    async def pon(self, activo):
        if self.tipo == "serie":
            import serial
            if self.serie is None:
                self.serie = serial.Serial()
                self.serie.port = self.puerto
                self.serie.rts = self.serie.dtr = False
                try:
                    self.serie.open()
                except serial.SerialException as e:
                    self.serie = None
                    if "ermission" in str(e):
                        raise RuntimeError(
                            _("{puerto} lo está usando otro programa", puerto=self.puerto) if WINDOWS or MAC else
                            _("sin permiso para usar {puerto}. Mira en el manual «Permiso del puerto USB»", puerto=self.puerto)) from e
                    raise RuntimeError(_("no se encuentra {puerto}, ¿está enchufada la interfaz?", puerto=self.puerto)) from e
            try:
                for linea in ("rts", "dtr") if self.linea == "ambas" else (self.linea,):
                    setattr(self.serie, linea, activo)
            except OSError as e:                  # se ha desenchufado: la próxima vez se vuelve a abrir
                self.cierra()
                raise RuntimeError(_("la interfaz USB no responde, ¿está enchufada?")) from e
        elif self.tipo == "rigctld":
            host, __, puerto = self.rig.partition(":")
            r, w = await asyncio.wait_for(asyncio.open_connection(host, int(puerto or 4532)), 3)
            try:
                w.write(b"T 1\n" if activo else b"T 0\n")
                await w.drain()
                resp = (await asyncio.wait_for(r.readline(), 3)).decode().strip()
                if resp != "RPRT 0":
                    raise RuntimeError(_("rigctld respondió: {r}", r=resp or "-"))
            finally:
                w.close()

    def cierra(self):
        if self.serie:
            try:
                self.serie.close()                # al cerrarse, el sistema baja RTS y DTR
            except OSError:
                pass
            self.serie = None
