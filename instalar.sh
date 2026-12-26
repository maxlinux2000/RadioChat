#!/bin/bash
# Instala RadioChat desde el código en Debian, Ubuntu y derivadas. Uso: bash instalar.sh
# Si solo quieres usarlo, es más fácil el AppImage.
set -e
cd "$(dirname "$(readlink -f "$0")")"
if [ "$(id -u)" = 0 ]; then S=""; else S="sudo"; fi
if [ -n "$S" ] && ! command -v sudo >/dev/null; then
    echo "No está instalado sudo. Como root ejecuta:  apt install python3-venv libportaudio2 && bash empaqueta/permisos-usb.sh"
    echo "y después, con tu usuario:  bash instalar.sh --sin-apt"
    [ "$1" = "--sin-apt" ] || exit 1
fi
if [ "$1" != "--sin-apt" ]; then
    $S apt-get update
    $S apt-get install -y python3 python3-venv libportaudio2
    bash empaqueta/permisos-usb.sh
fi
/usr/bin/python3 -m venv entorno
entorno/bin/pip install --quiet --upgrade -r requirements.txt
cat > radiochat <<'R'
#!/bin/bash
aqui="$(dirname "$(readlink -f "$0")")"
exec "$aqui/entorno/bin/python" "$aqui/radiochat.py" "$@"
R
chmod +x radiochat
menu="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$menu"
printf '[Desktop Entry]\nType=Application\nName=RadioChat\nGenericName=Radio chat\nExec="%s/radiochat"\nTerminal=false\nIcon=%s/empaqueta/icono.png\nCategories=Network;HamRadio;\n' "$PWD" "$PWD" > "$menu/radiochat.desktop"
echo
echo "Listo. Para abrir RadioChat:            ./radiochat"
echo "Para probarlo sin emisora, 4 sesiones: ./radiochat --dev 4"
