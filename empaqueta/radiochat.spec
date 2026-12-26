# Receta de PyInstaller para Windows (carpeta portable) y macOS (.app).
# No se usa directamente: lo hacen empaqueta/windows.ps1 y empaqueta/macos.sh
import re, sys
from pathlib import Path

RAIZ = Path(SPECPATH).parent
VERSION = re.search(r'VERSION = "(.*)"', (RAIZ / "nucleo/comun.py").read_text("utf8"))[1]
AQUI = RAIZ / "empaqueta"
sys.path.insert(0, str(RAIZ))
from PyInstaller.utils.hooks import collect_submodules

import platform
MAQUINA = platform.machine().lower()
MODEM = f"windows-{MAQUINA}.dll" if sys.platform == "win32" else f"macos-{MAQUINA}.dylib"

a = Analysis([str(RAIZ / "radiochat.py")], pathex=[str(RAIZ)],
             datas=[(str(RAIZ / "web"), "web"), (str(RAIZ / "idiomas"), "idiomas"), (str(RAIZ / "LICENSE"), "."),
                    (str(RAIZ / "modos/js8/palabras.xz"), "modos/js8"),
                    (str(RAIZ / f"modos/rattlegram/bin/rattlegram-{MODEM}"), "modos/rattlegram/bin"),
                    (str(RAIZ / "modos/rattlegram/fuente/LICENSE"), "modos/rattlegram/fuente")],
             # los modos se cargan por su nombre de carpeta: PyInstaller no los ve
             hiddenimports=collect_submodules("modos") + ["serial.tools.list_ports"],
             excludes=["tkinter", "PIL", "matplotlib", "scipy", "IPython", "pytest"])

info = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo,
                                                     VarStruct, VSVersionInfo)
    n = tuple((list(map(int, VERSION.split("."))) + [0] * 4)[:4])
    info = VSVersionInfo(ffi=FixedFileInfo(filevers=n, prodvers=n), kids=[
        StringFileInfo([StringTable("040904B0", [StringStruct(k, v) for k, v in dict(
            FileDescription="RadioChat", ProductName="RadioChat", FileVersion=VERSION, ProductVersion=VERSION,
            OriginalFilename="RadioChat.exe", LegalCopyright="GPL-3.0").items()])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])])])

icono = str(AQUI / ("icono.icns" if sys.platform == "darwin" else "icono.ico"))
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="RadioChat", console=False, upx=False, icon=icono, version=info)
todo = COLLECT(exe, a.binaries, a.datas, name="RadioChat", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(todo, name="RadioChat.app", icon=icono, bundle_identifier="org.radiochat.app", version=VERSION, info_plist={
        "CFBundleDisplayName": "RadioChat", "CFBundleVersion": VERSION,
        "NSMicrophoneUsageDescription": "RadioChat listens to the audio coming from your radio.",
        "NSAppSleepDisabled": True,                # sin esto macOS frena el programa cuando no se ve, y pierde audio
        "NSHighResolutionCapable": True, "LSApplicationCategoryType": "public.app-category.social-networking",
        "LSMinimumSystemVersion": "11.0" if __import__("platform").machine() == "arm64" else "10.15",
        "CFBundleLocalizations": ["es", "en", "fr", "it", "de"]})
