<p align="center"><img src="empaqueta/icono.svg" width="120" alt="RadioChat"></p>
<h1 align="center">RadioChat</h1>
<p align="center">Des messages courts par radio, présentés comme une messagerie. Conçu pour la CB (27 MHz) en bande latérale.</p>

<p align="center">
  <a href="README.md"><img src="docs/banderas/es.svg" width="24" alt=""> Español</a> &nbsp;·&nbsp;
  <a href="README.en.md"><img src="docs/banderas/en.svg" width="24" alt=""> English</a> &nbsp;·&nbsp;
  <a href="README.fr.md"><img src="docs/banderas/fr.svg" width="24" alt=""> <b>Français</b></a> &nbsp;·&nbsp;
  <a href="README.it.md"><img src="docs/banderas/it.svg" width="24" alt=""> Italiano</a> &nbsp;·&nbsp;
  <a href="README.de.md"><img src="docs/banderas/de.svg" width="24" alt=""> Deutsch</a>
</p>

<p align="center"><a href="../../releases/latest"><b>⬇ Télécharger</b></a> &nbsp; <a href="../../actions/workflows/paquetes.yml"><img src="../../actions/workflows/paquetes.yml/badge.svg" alt="Compilation"></a></p>

![Une conversation dans RadioChat](docs/img/chat.fr.webp)

Vous écrivez, et RadioChat émet le texte sous forme de son avec votre radio. Ni Internet ni serveur : les stations se parlent entre
elles, et celles qui en entendent d'autres servent de pont.

- **Trois modes** dans le même programme : **RadioChat**, rapide ; **JS8Call**, compatible avec le programme original ; et
  **Rattlegram**, pour talkies avec VOX, compatible avec l'application Android.
- **Deux radios à la fois**, par exemple la CB et un talkie PMR, avec une passerelle qui transmet les messages de l'une à l'autre.
- **Confirmation et relais :** il répète ce qui se perd, passe par des stations intermédiaires et conserve les messages jusqu'à 72 heures.
- **Ligne de vue** entre deux points, avec le profil du terrain. Le site choisi est envoyé par radio, et le téléphone y mène avec une boussole.
- **Télécommande** pour allumer et éteindre vos répéteurs par radio, même si c'est un téléphone. La clé passe par un code QR.
- **Carnet** qui se remplit tout seul, avec les stations directes et celles qu'on joint par d'autres.
- **Carte du monde avec grille Maidenhead**, qui fonctionne hors ligne.
- Thèmes clair et sombre, fond personnalisé et cinq langues.

> **Tout est émis en clair.** Quiconque est sur la fréquence peut le lire. De plus, le programme **émet tout seul** : il s'annonce
> toutes les 15 minutes et répond aux demandes. Vérifiez ce que votre pays autorise en matière de fréquences, de puissance et de modes.

| Carnet | Carte |
|---|---|
| ![Carnet](docs/img/agenda.fr.webp) | ![Carte](docs/img/mapa.fr.webp) |

## Installer
Téléchargez le fichier de votre système dans [Releases](../../releases/latest). Il s'ouvre dans votre navigateur, à l'adresse
`http://127.0.0.1:8073`.

| Système | Fichier | Comment l'ouvrir |
|---|---|---|
| **Linux** (2018 ou plus récent) | `…-linux-x86_64.AppImage`<br>`…-linux-aarch64.AppImage` (Raspberry Pi 64 bits) | `chmod +x RadioChat-*.AppImage`, puis double-clic |
| **Windows** 10 et 11, 64 bits | `…-windows-x64-portable.zip` | Décompressez et ouvrez `RadioChat.exe`. Rien n'est installé  |
| **macOS** 10.15 ou plus récent, Intel | `…-macos-intel.dmg` | Glissez RadioChat dans Applications |
| **macOS** 11 ou plus récent, série M | `…-macos-apple-silicon.dmg` | Glissez RadioChat dans Applications |

**Linux:** À la première ouverture, l'AppImage s'ajoute toute seule au menu des applications, avec son icône. Si vous déplacez le fichier, ouvrez-le une fois depuis son nouvel emplacement.

Les programmes n'ont pas de signature commerciale ; le système vous avertit donc la première fois :
- **Windows :** « Informations complémentaires », puis « Exécuter quand même ».
- **macOS :** ouvrez-le une fois, puis Réglages Système → Confidentialité et sécurité → « Ouvrir quand même ». Autorisez le microphone :
  c'est par là qu'entre l'audio de la radio.

Pour l'éteindre : le bouton ⏻, en haut, à côté du nom. Fermer l'onglet ne l'arrête pas.

### L'essayer sans radio
☰ → Mode développeur → **Ouvrir le laboratoire** : plusieurs stations simulées qui se parlent. « En chaîne » montre le relais.

## Brancher la radio
Toute interface convient si elle a une entrée et une sortie audio, et un PTT par port série USB (EasyDigi et similaires), VOX ou Hamlib.

| Interface | Radio |
|---|---|
| Sortie de l'ordinateur → transformateur → **audio TX** | Entrée audio de la prise micro |
| **Audio RX** → transformateur → entrée de l'ordinateur | Sortie auxiliaire ou haut-parleur externe |
| **PTT** (collecteur de l'optocoupleur) | Broche PTT du micro |
| **GND** côté radio (émetteur de l'optocoupleur) | Masse du micro |

Les broches du micro changent d'une radio à l'autre : consultez son manuel. Ne reliez pas la masse de l'ordinateur à celle de la radio.

1. Radio **éteinte**, ouvrez ☰, choisissez le PTT, son port et la ligne RTS, puis enregistrez.
2. Allumez-la sur charge fictive et cliquez sur « Tester seulement le PTT » : elle doit émettre 1 seconde **puis revenir**. Si elle n'émet
   pas, essayez DTR. Si elle reste en émission, débranchez l'USB.
3. Choisissez les cartes son et montez le volume de réception jusqu'à ce que l'indicateur affiche « correct ».
4. Cliquez sur « Émettre 2 s de tonalité », montez le niveau jusqu'à ce que l'ALC commence à bouger, puis baissez un peu. Désactivez
   compresseur, écho et roger beep.
5. Avec un PTT par câble, réglez « Tonalité préalable » sur 100 ms.

Les modes numériques émettent à puissance continue : commencez bas et veillez à ce que la radio ne chauffe pas.

### Autorisation du port USB
Sous Linux seulement, et une seule fois. Si « pas d'autorisation » s'affiche, lancez ceci, puis fermez la session et reconnectez-vous :
```
./RadioChat-*.AppImage --permisos-usb
```
Si le port n'apparaît pas et que `brltty` est installé, c'est lui qui prend les adaptateurs CH340 : `sudo apt remove brltty`.

## Deux radios et passerelle
Avec deux cartes son USB, vous pouvez utiliser la CB et un talkie en même temps. Dans ☰ → **Deuxième radio**, activez-la, choisissez son
mode (Rattlegram), ses cartes et le PTT, puis enregistrez. RadioChat retient chaque carte par son nom et sa prise USB, pas par le numéro
que lui donne le système : s'il en manque une, il le dit et n'en utilise pas une autre. Sous Linux, elle se rouvre seule une fois rebranchée.

**Talkie avec VOX :** laissez la tonalité préalable à environ 600 ms, et augmentez-la si le début se perd. Réglez la sensibilité du VOX au
maximum et coupez le roger beep. Si les messages arrivent mais pas les ✓✓, augmentez « Attente avant de répondre » dans Modes → Rattlegram.

**Réseau et répéteur :** les messages passent de talkie en talkie jusqu'à qui ne s'entend pas directement. Une station sur un point haut peut
servir de répéteur pour tous : activez-le dans Modes → Rattlegram → Répéteur. RadioChat pour Android utilise le même réseau, décrit dans
[PROTOCOLO.md](modos/rattlegram/PROTOCOLO.md) (en espagnol).

**Passerelle :** l'interrupteur est sous la liste des conversations. Elle transmet les messages pour tous, pour vos groupes et pour
quelqu'un qu'on n'entend que sur l'autre radio, avec le nom de l'auteur devant (`30ABC1> salut`) ou derrière en JS8Call
(`SALUT *DE* 30ABC1`). Ce qui a déjà traversé une passerelle n'en traverse pas une autre. JS8Call met de 1 à 3 minutes par message : si
le talkie a beaucoup de trafic, une partie ne passera pas.

> En PMR446, beaucoup de pays n'autorisent ni les données, ni les stations fixes ou les relais. Vérifiez vos règles avant d'y utiliser la passerelle.

## Messages longs, notes et sauvegarde
- **Messages longs :** jusqu'à 9 parties, comme les SMS. Chacune est confirmée ; en face on voit un seul message et l'on peut demander la partie manquante.
- **Mes notes :** une conversation avec soi-même, jamais émise. **Recherche** dans chaque conversation avec la loupe.
- **Sauvegarde :** ☰ → *Faire une sauvegarde*. Messages, contacts, réglages et clés de télécommande ; s'ouvre aussi sur Android.
- **Données :** `~/.local/share/radiochat` et `~/.config/radiochat` sous Linux, `~/Library/Application Support/RadioChat` sous macOS, AppData sous Windows.
  Sur clé USB, créez un fichier vide `portable.txt` à côté de `RadioChat.exe`.

## Alertes météo par radio
Quelqu'un en montagne sans réseau demande par radio, et l'ordinateur de la maison répond avec les alertes officielles d'AEMET (Espagne) pour sa position.
Sans IA : RadioChat lit les données de [mcp-meteo](https://github.com/maxlinux2000/mcp-meteo), installé sur le même ordinateur, et le démarre si besoin.

- **Demander :** le bouton `METEO?`, ou sur un téléphone, touchez le nom de la station → *Demander les alertes météo ici*. Modes RadioChat et Rattlegram.
- **Prévenir tout le monde :** *Réglages → Prévenir tout le monde du mauvais temps dans ma zone* : au début, à chaque changement, chaque heure et à la fin. Désactivé par défaut.
- Sans Internet, avec des données de plus d'une heure ou hors zone, la réponse est ON NE SAIT PAS, jamais « pas d'alerte ».

## Télécommande
Le bouton **Commande** ouvre une barre à droite. Elle sert à arrêter et relancer par radio un de vos répéteurs, sans monter à la montagne.

1. Dans **Ajouter un appareil**, tapez le nom du répéteur et appuyez sur **Créer la clé et le QR**. Il reste dans la liste des appareils commandés.
2. Si le répéteur est un **téléphone**, scannez-le avec lui : *Radio → Télécommande → Scanner un QR*. Si c'est un autre **ordinateur**, tapez la clé
   dans sa barre Commande, dans « Laisser commander cet ordinateur ».
3. Pour commander aussi depuis votre téléphone, scannez le même QR avec lui.

Vous pouvez l'éteindre sans limite ou de 1 à 24 heures ; il revient alors tout seul. La réponse donne son état et, pour un téléphone, sa batterie.
Les ordres passent en clair, comme tout le reste, mais avec un code qui ne sert qu'une fois. Qui les entend ne peut ni les répéter ni en inventer.
Qui voit le QR peut commander : ne le publiez pas. Cela marche avec RadioChat et Rattlegram, pas avec JS8Call.

## Ligne de vue
Dans **Carte → Ligne de vue**, placez deux points, A et B, en touchant la carte ou en tapant un locator, des coordonnées ou une station. Vous verrez le profil
du terrain, si la vue est directe et de combien monter les antennes. **Monter au point haut voisin** déplace le point au plus haut à moins de 500 m.

La première fois, il faut télécharger le relief de la zone : environ 11 Mo par carré de 1° × 1°. Ensuite, tout marche hors ligne. C'est la seule chose que RadioChat demande à
Internet, et seulement quand vous appuyez sur Télécharger.

**Envoyer A à…** envoie le site à une autre station. Avec RadioChat pour Android, elle ouvre le message et une boussole indique la direction et la distance, en ligne droite.

**Zones vues depuis A** colore la carte autour de ce point : vert, bien visible ; jaune, tout juste ; rouge, masqué. Placez A là où vous devez arriver et cherchez un endroit vert pour B. Cela vaut pour
la hauteur d'antenne indiquée pour B : plus haute, elle ouvre plus de zones. La portée de votre puissance n'est pas indiquée.

Le calcul ignore bâtiments et arbres. Il est fait pour la VHF et l'UHF ; en CB l'onde contourne mieux les obstacles et peut passer même si la ligne est coupée.
Relief : [Terrain Tiles](https://registry.opendata.aws/terrain-tiles), de Mapzen, avec [ces sources](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

## Les trois modes
Deux interrupteurs les choisissent. Celui du haut est le programme avec lequel vous parlez : **RadioChat** ou **JS8Call**. Celui du bas, le protocole
d'émission : **JS8** ou **Rattlegram**. JS8Call n'a que JS8 : en le choisissant, le protocole change tout seul. RadioChat en JS8 utilise son propre
format, que JS8Call ne comprend pas.

| | RadioChat JS8 | JS8Call | RadioChat Rattlegram |
|---|---|---|---|
| Parle avec | D'autres RadioChat | JS8Call original et RadioChat dans ce mode | D'autres RadioChat et l'application Rattlegram |
| 128 caractères | Environ 8 s | De 1 à 3 min | Moins de 2 s |
| Texte | Tout, émojis compris | Majuscules ; sans accents si vous demandez une confirmation | Tout, émojis compris ; 170 octets au total |
| Horloge | Sans importance | À l'heure, à moins de 1 s près | Sans importance |
| Si ça n'arrive pas | Répète, relaie et conserve | Vous le répétez, ou le laissez dans la boîte d'une autre station | Répète. L'application ne confirme pas |

**Heartbeat et CQ dans JS8Call.** Ce mode a deux boutons. **Heartbeat** dit que vous êtes à l'écoute ; les autres répondent seuls avec le signal reçu. **M'annoncer (CQ)** est l'appel général,
pour que quelqu'un vous parle. Le heartbeat se répète selon *☰ → Modes → JS8Call → Heartbeat*, avec les intervalles du programme d'origine : à la demande, 10, 15, 30, 60 ou le nombre de minutes voulu.
Le bouton indique, entre parenthèses, le temps restant avant le prochain.

**Activité dans JS8Call.** La bande repliée à droite compte les nouveautés. Dépliez-la pour voir qui répond à votre heartbeat et avec quel signal il vous reçoit, qui vous demande quelque chose (INFO?, SNR?…) et la
réponse donnée. *Tout* montre aussi les heartbeats des autres. Cliquez sur une ligne pour ouvrir la conversation. Les 300 dernières sont conservées.

✓ émis, en route ou dans une boîte · ✓✓ confirmé par le destinataire.

## Depuis le téléphone, sur votre réseau
Lancez le programme avec `--host 0.0.0.0 --password VOTRE_MOT_DE_PASSE` et ouvrez sur le téléphone l'adresse de l'ordinateur, port 8073.
La connexion n'est pas chiffrée : ne l'exposez pas à Internet. `--help` affiche les autres options.

## Compiler
| Paquet | Commande | Où |
|---|---|---|
| AppImage | `bash empaqueta/appimage.sh` | N'importe quel Linux ; il suffit de `curl` et `tar` |
| Windows portable | `powershell -ExecutionPolicy Bypass -File empaqueta\windows.ps1` | Windows avec Python 3.13 |
| DMG | `bash empaqueta/macos.sh` | Un Mac du même type, avec Python 3.13 |

Le résultat se trouve dans `salida/`. Sur GitHub, `.github/workflows/paquetes.yml` fait tout : quand vous envoyez une étiquette,
il compile, teste et publie la version. Elle doit correspondre à `VERSION` dans `nucleo/comun.py` :
```
git tag v0.21.0 && git push origin v0.21.0
```
Pour l'utiliser depuis le code sous Debian ou Ubuntu : `bash instalar.sh`, puis `./radiochat`.

## À l'intérieur
`radiochat.py` serveur · `nucleo/` audio, PTT, modem et station · `modos/` un dossier par mode · `web/` interface · `idiomas/`
traductions · `empaqueta/` paquets · `pruebas/` tests. Le code est écrit en espagnol. Pour ajouter un mode :
[modos/LEEME.md](modos/LEEME.md) (en espagnol). Vos propres modes peuvent aussi aller dans le dossier de données, dans `modos/`.

## État et licence
Programme expérimental. Testé en simulation, par carte son et avec JS8Call 2.2.0 ; encore peu d'expérience sur l'air.

Licence [GPL-3.0](LICENSE). Le modem et le mode JS8Call dérivent de [JS8Call](https://github.com/js8call/js8call) et de WSJT-X.
Le modem Rattlegram est d'[aicodix](https://github.com/aicodix/rattlegram), avec sa propre licence dans `modos/rattlegram/fuente/`.
Carte : Natural Earth (domaine public) et GeoNames (CC BY 4.0).
