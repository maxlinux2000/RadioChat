"""PTT por puerto serie, con un adaptador de mentira."""
import sys, pathlib, asyncio, types
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
L = []
class Serial:
    falla = None
    def __init__(s): s.__dict__.update(abierto=False, port=None)
    def __setattr__(s, k, v):
        if k in ("rts", "dtr"):
            if s.falla: raise OSError(5, "Input/output error")
            L.append((k, bool(v), s.abierto))
        s.__dict__[k] = v
    def open(s):
        if s.port == "/dev/no": raise SerialException("could not open port: No such file")
        s.__dict__["abierto"] = True
    def close(s): L.append("cierra")
class SerialException(OSError): pass
m = types.ModuleType("serial"); m.Serial, m.SerialException = Serial, SerialException; sys.modules["serial"] = m
from nucleo.ptt import PTT
async def main():
    for linea, k in (("rts", ["rts"]), ("dtr", ["dtr"]), ("ambas", ["rts", "dtr"])):
        L.clear(); p = PTT(dict(ptt="serie", ptt_puerto="/dev/x", ptt_linea=linea, rigctld="")); await p.pon(True); await p.pon(False); p.cierra()
        assert {x[:2] for x in L[:2]} == {("rts", False), ("dtr", False)} and not L[0][2], "debe abrir en reposo"
        assert L[2:-1] == [(x, True, True) for x in k] + [(x, False, True) for x in k] and L[-1] == "cierra", L
    for pto, falla, txt in (("/dev/no", None, "no se encuentra"), ("/dev/x", True, "no responde")):
        p = PTT(dict(ptt="serie", ptt_puerto=pto, ptt_linea="rts", rigctld=""))
        if falla: await p.pon(False); Serial.falla = True
        try: await p.pon(True); assert 0
        except RuntimeError as e: assert txt in str(e), e; print("avisa:", e)
        assert p.serie is None; Serial.falla = None
    print("PTT serie correcto")
asyncio.run(main())
