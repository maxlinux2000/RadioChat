#!/bin/bash
# Permiso para usar interfaces USB (/dev/ttyUSB*, /dev/ttyACM*) en Linux. Hace falta una sola vez.
#   bash permisos-usb.sh        o bien        ./RadioChat-*.AppImage --permisos-usb
set -e
quien="${SUDO_USER:-$USER}"
if [ "$(id -u)" = 0 ]; then S=""; else S="sudo"; fi
i="${LC_ALL:-${LC_MESSAGES:-${LANG:-es}}}"; i="${i:0:2}"
di() { case "$i" in es) echo "$1";; fr) echo "$3";; it) echo "$4";; de) echo "$5";; *) echo "$2";; esac; }
grupo="dialout"                                     # Debian, Ubuntu, Fedora; en Arch es uucp
if ! getent group dialout >/dev/null; then
    if getent group uucp >/dev/null; then grupo="uucp"; else $S groupadd --system dialout; fi
fi
# Lo normal es root:dialout; si algún equipo crea el puerto como root:root, la regla lo corrige ahora, al reiniciar
# y cada vez que se enchufe. uaccess da permiso además a quien esté sentado en el equipo.
echo "SUBSYSTEM==\"tty\", KERNEL==\"ttyUSB[0-9]*|ttyACM[0-9]*\", GROUP=\"$grupo\", MODE=\"0660\", TAG+=\"uaccess\"" \
    | $S tee /etc/udev/rules.d/60-radiochat.rules >/dev/null
if command -v udevadm >/dev/null && [ -d /run/udev ]; then
    $S udevadm control --reload || true
    $S udevadm trigger --action=add --subsystem-match=tty || true
    $S udevadm settle --timeout=10 || true
else
    di "AVISO: aquí no funciona udev (¿es un contenedor?). Da el permiso en el equipo anfitrión." \
       "WARNING: udev is not running here (is this a container?). Set the permission on the host computer." \
       "ATTENTION : udev ne fonctionne pas ici (conteneur ?). Donnez l'autorisation sur la machine hôte." \
       "ATTENZIONE: qui udev non funziona (è un container?). Dai il permesso sul computer host." \
       "WARNUNG: udev läuft hier nicht (Container?). Erteile die Berechtigung auf dem Host-Rechner."
fi
if [ -n "$quien" ] && [ "$quien" != root ] && ! id -nG "$quien" | grep -qw "$grupo"; then
    $S usermod -aG "$grupo" "$quien"
    di "Te he añadido al grupo $grupo. Cierra la sesión de escritorio y vuelve a entrar." \
       "You have been added to the $grupo group. Log out of the desktop and back in." \
       "Vous avez été ajouté au groupe $grupo. Fermez la session de bureau et reconnectez-vous." \
       "Ti ho aggiunto al gruppo $grupo. Esci dalla sessione del desktop e rientra." \
       "Du wurdest zur Gruppe $grupo hinzugefügt. Melde dich vom Desktop ab und wieder an."
fi
for p in /dev/ttyUSB* /dev/ttyACM*; do
    [ -e "$p" ] || continue
    g=$(stat -c '%U:%G %a' "$p")
    case "$g" in
        "root:$grupo 66"*) echo "OK  $p  $g" ;;
        *) echo "??  $p  $g"
           di "Desenchufa y vuelve a enchufar la interfaz." "Unplug the interface and plug it in again." \
              "Débranchez puis rebranchez l'interface." "Scollega e ricollega l'interfaccia." \
              "Ziehe das Interface ab und stecke es wieder ein." ;;
    esac
done
if command -v brltty >/dev/null || [ -e /sbin/brltty ]; then
    di "AVISO: tienes brltty (líneas braille). Suele adueñarse de los adaptadores CH340. Si no usas braille: sudo apt remove brltty" \
       "WARNING: brltty (braille displays) is installed. It often grabs CH340 adapters. If you do not use braille: sudo apt remove brltty" \
       "ATTENTION : brltty (afficheurs braille) est installé. Il s'approprie souvent les adaptateurs CH340. Sans braille : sudo apt remove brltty" \
       "ATTENZIONE: è installato brltty (display braille). Spesso si appropria degli adattatori CH340. Se non usi il braille: sudo apt remove brltty" \
       "WARNUNG: brltty (Braillezeilen) ist installiert. Es belegt oft CH340-Adapter. Ohne Braille: sudo apt remove brltty"
fi
