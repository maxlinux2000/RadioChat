#!/bin/bash
# Crea el AppImage de RadioChat desde cualquier Linux:   bash empaqueta/appimage.sh
# Solo necesita bash, curl y tar. No usa sudo ni toca el sistema.
#
# Lleva dentro un Python portable y sus bibliotecas, en vez de las de este equipo: por eso el resultado funciona
# en cualquier distribución con glibc 2.28 o posterior (2018), aunque se cree en una mucho más nueva.
set -euo pipefail
raiz="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
[ -f "$raiz/radiochat.py" ] || { echo "No encuentro radiochat.py junto a la carpeta empaqueta"; exit 1; }
arq="$(uname -m)"
version="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$raiz/nucleo/comun.py")"
bajado="$raiz/construye/descargas"; dir="$raiz/construye/RadioChat.AppDir"; salida="$raiz/salida"
PY=3.13.18; PBS=20261215
case "$arq" in
x86_64)
    s_py=ff74eb4cbfedf13968cb04545b4626bbcd1c05bf976f7dbaa625cb5143ef44b7
    pa=linux-64/portaudio-19.6.0-h583fa2b_7.tar.bz2
    s_pa=4de3bbe980d9a8d27e13619d0c24daa3d947c317ae15d0e82c4d9cd129412e1e
    s_at=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
    s_rt=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d ;;
aarch64)
    s_py=6ba18019c976442543df14609e3c8d32943a85dff417900cea3fc9290a61748d
    pa=linux-aarch64/portaudio-19.6.0-h52479df_7.tar.bz2
    s_pa=15c6a3b9d242c8ad328eb9ab6088af8ddc31d85bc67d8f0e7226171f197afdf2
    s_at=f0837e7448a0c1e4e650a93bb3e85802546e60654ef287576f46c71c126a9158
    s_rt=00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444 ;;
*) echo "Arquitectura no preparada: $arq (x86_64 o aarch64)"; exit 1 ;;
esac

# baja URL ARCHIVO SHA256: una sola vez, y comprobando que es justo lo esperado
baja() {
    local f="${bajado:?}/${2:?}"
    [ -f "$f" ] && echo "$3  $f" | sha256sum -c --status && return
    echo "Descargando $2"
    curl -fL --retry 3 --progress-bar -o "$f.parte" "$1"
    echo "$3  $f.parte" | sha256sum -c --status || { echo "La descarga de $2 no es la esperada: $f.parte"; exit 1; }
    mv "$f.parte" "$f"
}
mkdir -p "$bajado" "$salida"
baja "https://github.com/astral-sh/python-build-standalone/releases/download/$PBS/cpython-$PY+$PBS-$arq-unknown-linux-gnu-install_only_stripped.tar.gz" "python-$arq.tar.gz" "$s_py"
baja "https://conda.anaconda.org/conda-forge/$pa" "portaudio-$arq.tar.bz2" "$s_pa"
baja "https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-$arq.AppImage" "appimagetool-$arq" "$s_at"
baja "https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-$arq" "runtime-$arq" "$s_rt"
chmod +x "$bajado/appimagetool-$arq"

rm -rf "${dir:?}"
mkdir -p "$dir/lib" "$dir/app/empaqueta"
tar xzf "$bajado/python-$arq.tar.gz" -C "$dir"    # crea python/
py="$dir/python/bin/python3"
echo "Instalando bibliotecas"
"$py" -s -m pip install --quiet --disable-pip-version-check --no-cache-dir --only-binary=:all: --no-compile -r "$raiz/requirements.txt"

cp -R "$raiz"/{radiochat.py,nucleo,modos,web,idiomas,LICENSE} "$dir/app/"
cp "$raiz/empaqueta/permisos-usb.sh" "$dir/app/empaqueta/"

"$py" -s -B - "$bajado/portaudio-$arq.tar.bz2" "$dir" <<'P'
import pathlib, shutil, sys, tarfile
d = pathlib.Path(sys.argv[2])
# PortAudio. ALSA se usa la del equipo: es la que sabe hablar con su PipeWire o PulseAudio
with tarfile.open(sys.argv[1]) as t:
    m = next(m for m in t if m.isfile() and pathlib.PurePath(m.name).name.startswith("libportaudio.so.2"))
    (d / "lib/libportaudio.so.2").write_bytes(t.extractfile(m).read())
# fuera lo que no se usa: ocupa más que lo que sí
lib = d / "python/lib"
sitio = lib / "python3.13"
sobra = [d / "python/include", d / "python/share", lib / "pkgconfig"]
for x in ("tcl*", "tk*", "itcl*", "thread*", "libtcl*", "libtk*"):
    sobra += lib.glob(x)
for x in ("idlelib", "tkinter", "turtledemo", "turtle.py", "ensurepip", "pydoc_data", "test", "lib-dynload/_tkinter*",
          "config-3.13-*", "site-packages/pip", "site-packages/pip-*", "site-packages/numpy/f2py"):
    sobra += sitio.glob(x)
sobra += [x for x in (sitio / "site-packages").rglob("tests") if x.is_dir()]
sobra += [x for x in (d / "python/bin").iterdir() if x.name not in ("python3", "python3.13")]
sobra += [x for x in d.rglob("__pycache__") if x.is_dir()]
for x in sobra:
    if x.is_dir() and not x.is_symlink():
        shutil.rmtree(x)
    elif x.exists() or x.is_symlink():
        x.unlink()
P
"$py" -s -m compileall -q --invalidation-mode unchecked-hash "$dir/python/lib/python3.13" "$dir/app" >/dev/null || true

cat > "$dir/AppRun" <<'R'
#!/bin/bash
aqui="$(dirname "$(readlink -f "$0")")"
[ "${1:-}" = --permisos-usb ] && exec bash "$aqui/app/empaqueta/permisos-usb.sh"
export RADIOCHAT_PORTAUDIO="$aqui/lib/libportaudio.so.2"
exec "$aqui/python/bin/python3" -s -E -B "$aqui/app/radiochat.py" "$@"
R
chmod +x "$dir/AppRun"
cat > "$dir/radiochat.desktop" <<'D'
[Desktop Entry]
Type=Application
Name=RadioChat
GenericName=Radio chat
GenericName[es]=Chat por radio
GenericName[fr]=Messagerie par radio
GenericName[it]=Chat via radio
GenericName[de]=Funk-Chat
Exec=radiochat
Icon=radiochat
Terminal=false
Categories=Network;HamRadio;
D
cp "$raiz/empaqueta/icono.png" "$dir/radiochat.png"
ln -s radiochat.png "$dir/.DirIcon"

final="$salida/RadioChat-$version-linux-$arq.AppImage"
# appimagetool es a su vez un AppImage: así no necesita FUSE
APPIMAGE_EXTRACT_AND_RUN=1 ARCH="$arq" "$bajado/appimagetool-$arq" --no-appstream --runtime-file "$bajado/runtime-$arq" \
    "$dir" "$final" >"$raiz/construye/appimagetool.log" 2>&1 || { cat "$raiz/construye/appimagetool.log"; exit 1; }
chmod +x "$final"
APPIMAGE_EXTRACT_AND_RUN=1 "$final" --comprueba
echo "Listo: $final ($(du -h "$final" | cut -f1))"
