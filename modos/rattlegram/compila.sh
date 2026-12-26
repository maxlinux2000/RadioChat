#!/bin/bash
# Vuelve a crear las bibliotecas de bin/ para todos los sistemas, desde cualquier Linux o Mac.
# Solo hace falta si se cambia algo en fuente/. Necesita:   pip install ziglang
set -euo pipefail
cd "$(dirname "$0")/fuente"
mkdir -p ../bin
una() {   # destino, archivo, opciones
    echo "$2"
    "${PYTHON:-python3}" -m ziglang c++ -target "$1" -O3 -s -std=c++17 -shared -fvisibility=hidden "${@:3}" radiochat.cpp -o "../bin/$2"
}
una x86_64-linux-gnu.2.28  rattlegram-linux-x86_64.so    -mcpu=x86_64_v2 -fPIC
una aarch64-linux-gnu.2.28 rattlegram-linux-aarch64.so   -fPIC
una x86_64-macos.10.15     rattlegram-macos-x86_64.dylib -mcpu=x86_64_v2
una aarch64-macos.11.0     rattlegram-macos-arm64.dylib
una x86_64-windows-gnu     rattlegram-windows-amd64.dll  -mcpu=x86_64_v2
rm -f ../bin/*.lib ../bin/*.pdb
ls -l ../bin
