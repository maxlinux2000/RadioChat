#!/bin/bash
# Permiso para usar interfaces USB (/dev/ttyUSB*, /dev/ttyACM*) en Linux. Hace falta una sola vez.
#   bash permisos-usb.sh        o bien        ./RadioChat-*.AppImage --permisos-usb
set -e
export PATH="$PATH:/usr/sbin:/sbin"                 # en Debian, «su» no las pone y no se encontraría usermod
# A quién se le da el permiso: a quien lo ejecuta, aunque sea con sudo o desde una consola de root
quien="${SUDO_USER:-$(id -un)}"
if [ "$quien" = root ]; then quien="$(logname 2>/dev/null || true)"; fi
if [ -z "$quien" ] || [ "$quien" = root ]; then quien="$(stat -c %U "$0")"; fi
if [ "$(id -u)" = 0 ]; then S=""; else S="sudo"; fi
i="${LC_ALL:-${LC_MESSAGES:-${LANG:-es}}}"; i="${i:0:2}"
di() { case "$i" in es) echo "$1";; fr) echo "$3";; it) echo "$4";; de) echo "$5";; *) echo "$2";; esac; }
grupo="dialout"                                     # Debian, Ubuntu, Fedora; en Arch es uucp
if ! getent group dialout >/dev/null; then
    if getent group uucp >/dev/null; then grupo="uucp"; else [ "$1" = --sesion ] || $S groupadd --system dialout; fi
fi
# ¿Está en el grupo, y lo sabe ya esta sesión? Los grupos se leen al entrar: hasta volver a entrar no valen.
recien=""
sesion() {
    if [ -n "$recien" ] || { [ "$(id -un)" = "$quien" ] && ! id -nG | grep -qw "$grupo"; }; then
        di "IMPORTANTE: $quien ya está en el grupo $grupo, pero esta sesión aún no lo sabe. Reinicia el ordenador, o cierra la sesión y vuelve a entrar." \
           "IMPORTANT: $quien is in the $grupo group, but this session does not know yet. Restart the computer, or log out and back in." \
           "IMPORTANT : $quien est dans le groupe $grupo, mais cette session ne le sait pas encore. Redémarrez l'ordinateur, ou fermez la session et reconnectez-vous." \
           "IMPORTANTE: $quien è nel gruppo $grupo, ma questa sessione non lo sa ancora. Riavvia il computer, oppure esci dalla sessione e rientra." \
           "WICHTIG: $quien ist in der Gruppe $grupo, aber diese Sitzung weiß es noch nicht. Starte den Rechner neu oder melde dich ab und wieder an."
    else
        echo "OK  $quien: $grupo"
    fi
}
if [ "$1" = --sesion ]; then                        # solo mirar; lo usa instalar.sh al final
    if id -nG "$quien" | grep -qw "$grupo"; then sesion; fi
    exit 0
fi
if [ -z "$quien" ] || [ "$quien" = root ]; then
    di "AVISO: no sé a qué usuario dar el permiso. Hazlo con:  sudo usermod -aG $grupo TU_USUARIO" \
       "WARNING: I do not know which user to give permission to. Run:  sudo usermod -aG $grupo YOUR_USER" \
       "ATTENTION : impossible de savoir à quel utilisateur donner l'autorisation. Lancez :  sudo usermod -aG $grupo VOTRE_UTILISATEUR" \
       "ATTENZIONE: non so a quale utente dare il permesso. Esegui:  sudo usermod -aG $grupo TUO_UTENTE" \
       "WARNUNG: Unklar, welcher Benutzer die Berechtigung bekommen soll. Führe aus:  sudo usermod -aG $grupo DEIN_BENUTZER"
else
    if ! id -nG "$quien" | grep -qw "$grupo"; then $S usermod -aG "$grupo" "$quien"; recien=1; fi
    id -nG "$quien" | grep -qw "$grupo" || { echo "ERROR: usermod -aG $grupo $quien" >&2; exit 1; }
    sesion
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
