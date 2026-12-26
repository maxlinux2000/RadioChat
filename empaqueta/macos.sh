#!/bin/bash
# Crea el DMG de RadioChat para la arquitectura de este Mac (Intel o Apple Silicon):   bash empaqueta/macos.sh
# Necesita Python 3.13 de python.org. Para el otro tipo de Mac hay que ejecutarlo en uno de ellos.
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"; cd "$raiz"
version="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' nucleo/comun.py)"
case "$(uname -m)" in
arm64)  plataforma=macosx_11_0_arm64;   nombre=apple-silicon ;;
x86_64) plataforma=macosx_10_15_x86_64; nombre=intel ;;
esac
"${PYTHON:-python3}" -m venv construye/entorno-macos
py=construye/entorno-macos/bin/python
# las bibliotecas para el macOS más antiguo posible, no para el de este equipo
$py -m pip download --quiet --only-binary=:all: --platform "$plataforma" --python-version 3.13 -d "construye/ruedas-$nombre" \
    -r requirements.txt pyobjc-framework-Cocoa
$py -m pip install --quiet --no-index --find-links "construye/ruedas-$nombre" -r requirements.txt pyobjc-framework-Cocoa
$py -m pip install --quiet "pyinstaller>=6.22" "dmgbuild>=1.6.5"
# PyInstaller firma «ad hoc»: basta para que funcione, pero macOS pedirá confirmación la primera vez
$py -m PyInstaller --noconfirm --distpath construye/macos --workpath construye/trabajo empaqueta/radiochat.spec
app=construye/macos/RadioChat.app
codesign --verify --deep --strict "$app"
mkdir -p salida
dmg="salida/RadioChat-$version-macos-$nombre.dmg"
$py -m dmgbuild -s empaqueta/dmg.py -D app="$app" "RadioChat $version" "$dmg"
echo "Listo: $dmg"
