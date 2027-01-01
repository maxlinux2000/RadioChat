<p align="center"><img src="empaqueta/icono.svg" width="120" alt="RadioChat"></p>
<h1 align="center">RadioChat</h1>
<p align="center">Kurze Nachrichten per Funk, dargestellt wie ein Chat. Für CB-Funk (27 MHz) in Einseitenband.</p>

<p align="center">
  <a href="README.md"><img src="docs/banderas/es.svg" width="24" alt=""> Español</a> &nbsp;·&nbsp;
  <a href="README.en.md"><img src="docs/banderas/en.svg" width="24" alt=""> English</a> &nbsp;·&nbsp;
  <a href="README.fr.md"><img src="docs/banderas/fr.svg" width="24" alt=""> Français</a> &nbsp;·&nbsp;
  <a href="README.it.md"><img src="docs/banderas/it.svg" width="24" alt=""> Italiano</a> &nbsp;·&nbsp;
  <a href="README.de.md"><img src="docs/banderas/de.svg" width="24" alt=""> <b>Deutsch</b></a>
</p>

<p align="center"><a href="../../releases/latest"><b>⬇ Herunterladen</b></a> &nbsp; <a href="../../actions/workflows/paquetes.yml"><img src="../../actions/workflows/paquetes.yml/badge.svg" alt="Build"></a></p>

![Eine Unterhaltung in RadioChat](docs/img/chat.de.webp)

Du schreibst, und RadioChat sendet den Text als Ton über dein Funkgerät. Internet oder Server sind nicht nötig: Die Stationen
sprechen direkt miteinander, und wer andere hört, dient als Brücke.

- **Drei Modi** in einem Programm: **RadioChat**, schnell; **JS8Call**, kompatibel mit dem Originalprogramm; und **Rattlegram** für
  Handfunkgeräte mit VOX, kompatibel mit der Android-App.
- **Zwei Funkgeräte gleichzeitig**, zum Beispiel CB und ein PMR-Handfunkgerät, mit einer Brücke, die Nachrichten weitergibt.
- **Bestätigung und Weiterleitung:** wiederholt Verlorenes, nutzt Zwischenstationen und bewahrt Nachrichten bis zu 72 Stunden auf.
- **Sichtlinie** zwischen zwei Punkten, mit Geländeprofil. Der gewählte Ort geht per Funk hinaus, und das Handy führt mit einem Kompass hin.
- **Fernsteuerung**, um deine Repeater per Funk ein- und auszuschalten, auch wenn einer ein Handy ist. Der Schlüssel wird per QR-Code übergeben.
- **Kontakte**, die sich selbst füllen: direkte Stationen und solche, die über andere erreichbar sind.
- **Weltkarte mit Maidenhead-Gitter**, die offline funktioniert.
- Helles und dunkles Design, eigener Hintergrund und fünf Sprachen.

> **Alles wird unverschlüsselt gesendet.** Jeder auf der Frequenz kann mitlesen. Außerdem **sendet das Programm von selbst**: Es kündigt
> sich alle 15 Minuten an und beantwortet Anfragen. Prüfe, welche Frequenzen, Leistungen und Betriebsarten in deinem Land erlaubt sind.

| Kontakte | Karte |
|---|---|
| ![Kontakte](docs/img/agenda.de.webp) | ![Karte](docs/img/mapa.de.webp) |

## Installieren
Lade die Datei für dein System unter [Releases](../../releases/latest) herunter. Das Programm öffnet sich im Browser unter
`http://127.0.0.1:8073`.

| System | Datei | So wird es geöffnet |
|---|---|---|
| **Linux** (2018 oder neuer) | `…-linux-x86_64.AppImage`<br>`…-linux-aarch64.AppImage` (Raspberry Pi, 64 Bit) | `chmod +x RadioChat-*.AppImage`, dann Doppelklick |
| **Windows** 10 und 11, 64 Bit | `…-windows-x64-portable.zip` | Entpacken und `RadioChat.exe` öffnen. Keine Installation |
| **macOS** 10.15 oder neuer, Intel | `…-macos-intel.dmg` | RadioChat in den Ordner „Programme“ ziehen |
| **macOS** 11 oder neuer, M-Serie | `…-macos-apple-silicon.dmg` | RadioChat in den Ordner „Programme“ ziehen |

**Linux:** Beim ersten Öffnen trägt sich das AppImage selbst mit Symbol in das Anwendungsmenü ein. Wenn du die Datei verschiebst, öffne sie einmal am neuen Ort.

Die Programme haben keine kommerzielle Signatur, deshalb warnt das System beim ersten Mal:
- **Windows:** „Weitere Informationen“, dann „Trotzdem ausführen“.
- **macOS:** einmal öffnen, dann Systemeinstellungen → Datenschutz & Sicherheit → „Dennoch öffnen“. Erlaube das Mikrofon: Darüber kommt
  das Audio vom Funkgerät.

Ausschalten: der Knopf ⏻ oben neben dem Namen. Den Tab zu schließen reicht nicht.

### Ohne Funkgerät ausprobieren
☰ → Entwicklermodus → **Labor öffnen**: mehrere simulierte Stationen, die miteinander reden. „Als Kette“ zeigt die Weiterleitung.

## Funkgerät anschließen
Geeignet ist jedes Interface mit Audioein- und -ausgang und PTT über einen seriellen USB-Port (EasyDigi und ähnliche), VOX oder Hamlib.

| Interface | Funkgerät |
|---|---|
| Ausgang des Rechners → Übertrager → **TX-Audio** | Audioeingang der Mikrofonbuchse |
| **RX-Audio** → Übertrager → Eingang des Rechners | AUX- oder externer Lautsprecherausgang |
| **PTT** (Kollektor des Optokopplers) | PTT-Pin der Mikrofonbuchse |
| **GND** auf der Funkseite (Emitter des Optokopplers) | Mikrofonmasse |

Die Belegung der Mikrofonbuchse ist je nach Gerät verschieden: Sieh im Handbuch nach. Verbinde die Masse des Rechners nicht mit der des
Funkgeräts.

1. Bei **ausgeschaltetem** Funkgerät ☰ öffnen, PTT, Port und die Leitung RTS wählen und speichern.
2. Mit Dummyload einschalten und „Nur die PTT testen“ drücken: Es muss 1 Sekunde senden **und wieder auf Empfang gehen**. Sendet es nicht,
   probiere DTR. Bleibt es auf Sendung, ziehe das USB-Kabel ab.
3. Soundkarten wählen und die Empfangslautstärke erhöhen, bis die Anzeige „in Ordnung“ meldet.
4. „2 s Ton senden“ drücken, den Pegel erhöhen, bis die ALC gerade ausschlägt, dann etwas zurücknehmen. Kompressor, Echo und Rogerbeep
   ausschalten.
5. Bei PTT per Kabel den „Vorlaufton“ auf 100 ms stellen.

Digitale Betriebsarten senden mit Dauerleistung: Beginne niedrig und achte darauf, dass das Gerät nicht heiß wird.

### Berechtigung für den USB-Port
Nur unter Linux und nur einmal. Erscheint „keine Berechtigung“, führe dies aus, melde dich danach ab und wieder an:
```
./RadioChat-*.AppImage --permisos-usb
```
Wenn der Port fehlt und `brltty` installiert ist, belegt es die CH340-Adapter: `sudo apt remove brltty`.

## Zwei Funkgeräte und Brücke
Mit zwei USB-Soundkarten kannst du CB und ein Handfunkgerät gleichzeitig betreiben. Unter ☰ → **Zweites Funkgerät** einschalten, Modus
(Rattlegram), Karten und PTT wählen und speichern. RadioChat merkt sich jede Karte nach Namen und USB-Buchse, nicht nach der Nummer des
Systems: Fehlt eine, meldet es das und nimmt keine andere. Unter Linux wird sie nach dem Einstecken von selbst wieder geöffnet.

**Handfunkgerät mit VOX:** Lass den Vorlaufton bei etwa 600 ms und erhöhe ihn, wenn der Anfang fehlt. Stelle die VOX-Empfindlichkeit auf
Maximum und schalte den Roger-Beep ab. Kommen Nachrichten an, aber keine ✓✓, erhöhe „Wartezeit vor dem Antworten“ unter Modi → Rattlegram.

**Netz und Relais:** Nachrichten wandern von Funkgerät zu Funkgerät bis zu Stationen, die sich nicht direkt hören. Eine Station an einem hohen
Ort kann als Relais für alle dienen: Modi → Rattlegram → Relais. RadioChat für Android nutzt dasselbe Netz, beschrieben in
[PROTOCOLO.md](modos/rattlegram/PROTOCOLO.md) (auf Spanisch).

**Brücke:** Der Schalter ist unter der Gesprächsliste. Sie gibt Nachrichten an alle, an deine Gruppen und an Stationen weiter, die nur auf dem
anderen Funkgerät zu hören sind, mit dem Namen des Absenders davor (`30ABC1> hallo`) oder dahinter in JS8Call (`HALLO *DE* 30ABC1`). Was
schon über eine Brücke lief, läuft über keine weitere. JS8Call braucht 1 bis 3 Minuten pro Nachricht: Ist auf dem Handfunkgerät viel los,
bleibt ein Teil liegen.

> Auf PMR446 sind in vielen Ländern weder Daten noch Feststationen oder Relais erlaubt. Prüfe die Vorschriften, bevor du dort die Brücke nutzt.

## Lange Nachrichten, Notizen und Sicherung
- **Lange Nachrichten** gehen in bis zu 9 Teilen, wie SMS. Jeder Teil wird bestätigt; die Gegenseite sieht eine Nachricht und kann einen fehlenden Teil anfordern.
- **Meine Notizen:** eine Unterhaltung mit dir selbst, die nie gesendet wird. **Suche** in jeder Unterhaltung mit der Lupe.
- **Sicherung:** ☰ → *Sicherung speichern*. Nachrichten, Kontakte, Einstellungen und Fernsteuer-Schlüssel; lässt sich auch in Android öffnen.
- **Daten:** `~/.local/share/radiochat` und `~/.config/radiochat` unter Linux, `~/Library/Application Support/RadioChat` unter macOS, AppData unter Windows.
  Auf dem USB-Stick: leere Datei `portable.txt` neben `RadioChat.exe` anlegen.

## Wetterwarnungen über Funk
Wer in den Bergen kein Netz hat, fragt über Funk, und der Computer zu Hause antwortet mit den amtlichen AEMET-Warnungen (Spanien) für seine Position.
Ohne KI: RadioChat liest die Daten von [mcp-meteo](https://github.com/maxlinux2000/mcp-meteo) auf demselben Computer und startet es bei Bedarf.

- **Fragen:** die Taste `METEO?`, oder am Handy den Namen der Station antippen → *Wetterwarnungen für hier abfragen*. Modi RadioChat und Rattlegram.
- **Alle warnen:** *Einstellungen → Alle vor schlechtem Wetter in meiner Zone warnen*: bei neuer oder geänderter Warnung, stündlich und am Ende. Ab Werk aus.
- Ohne Internet, mit Daten älter als eine Stunde oder außerhalb des Gebiets lautet die Antwort UNBEKANNT, nie „keine Warnung“.

## Fernsteuerung
Der Knopf **Fernsteuern** öffnet rechts eine Leiste. Damit hältst du einen eigenen Repeater per Funk an und setzt ihn fort, ohne auf den Berg zu steigen.

1. Gib unter **Gerät hinzufügen** den Namen des Repeaters ein und drücke **Schlüssel und QR erstellen**. Es bleibt in der Liste der gesteuerten Geräte.
2. Ist der Repeater ein **Handy**, scanne den Code damit: *Radio → Fernsteuerung → QR scannen*. Ist er ein anderer **Computer**, gib den Schlüssel in
   dessen Leiste unter „Diesen Computer steuern lassen“ ein.
3. Um auch vom eigenen Handy zu steuern, scanne denselben QR-Code damit.

Du kannst ihn unbegrenzt oder für 1 bis 24 Stunden ausschalten; danach läuft er von selbst weiter. Die Antwort nennt den Zustand und bei einem Handy den Akkustand.
Befehle gehen wie alles im Klartext, tragen aber einen Code, der nur einmal gilt. Wer sie hört, kann sie weder wiederholen noch neue erfinden.
Wer den QR-Code sieht, kann steuern: Veröffentliche ihn nicht. Das geht mit RadioChat und Rattlegram, nicht mit JS8Call.

## Sichtlinie
Unter **Karte → Sichtlinie** setzt du zwei Punkte, A und B, per Tipp auf die Karte oder als Locator, Koordinaten oder Station. Du siehst das
Geländeprofil, ob freie Sicht besteht und wie viel höher die Antennen müssten. **Zur nächsten Anhöhe** setzt den Punkt auf die höchste Stelle im Umkreis von 500 m.

Beim ersten Mal muss das Gelände des Gebiets geladen werden: etwa 11 MB je Feld von 1° × 1°. Danach geht es ohne Verbindung. Nur das holt RadioChat aus dem
Internet, und nur wenn du auf Laden drückst.

Mit **A senden an…** schickst du den Ort an eine andere Station. Mit RadioChat für Android öffnet sie die Nachricht, und ein Kompass zeigt Richtung und Entfernung in Luftlinie.

**Sichtbare Gebiete ab A** färbt die Karte um diesen Punkt: grün, gute Sicht; gelb, knappe Sicht; rot, verdeckt. Setz A dorthin, wo du hinkommen musst, und such für B eine grüne Stelle. Es gilt für die
bei B eingestellte Antennenhöhe: Höher heißt mehr Gebiete. Wie weit deine Leistung reicht, steht dort nicht.

Gebäude und Bäume fehlen in der Rechnung. Sie ist für VHF und UHF gedacht; auf CB kommt die Welle besser um Hindernisse herum und ist oft trotzdem zu hören.
Gelände: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles) von Mapzen, aus [diesen Quellen](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

## Die drei Modi
Zwei Schalter wählen sie aus. Der obere ist das Programm, mit dem du sprichst: **RadioChat** oder **JS8Call**. Der untere ist das Sendeprotokoll: **JS8**
oder **Rattlegram**. JS8Call kennt nur JS8, daher wechselt das Protokoll dann von selbst. RadioChat über JS8 nutzt ein eigenes Format, das JS8Call
nicht versteht.

| | RadioChat JS8 | JS8Call | RadioChat Rattlegram |
|---|---|---|---|
| Spricht mit | Anderen RadioChat-Stationen | Originalem JS8Call und RadioChat in diesem Modus | Anderen RadioChat-Stationen und der App Rattlegram |
| 128 Zeichen | Etwa 8 s | 1 bis 3 min | Unter 2 s |
| Text | Alles, auch Emojis | Großbuchstaben; ohne Umlaute, wenn du eine Bestätigung anforderst | Alles, auch Emojis; insgesamt 170 Byte |
| Uhrzeit | Egal | Auf weniger als 1 s genau | Egal |
| Wenn es nicht ankommt | Wiederholt, leitet weiter und speichert | Du wiederholst es oder hinterlegst es im Postfach einer anderen Station | Wiederholt. Die App bestätigt nicht |

**Heartbeat und CQ in JS8Call.** Dieser Modus hat zwei Knöpfe. **Heartbeat** sagt, dass du hörst; die anderen antworten von selbst, wie stark sie dich empfangen. **Ankündigen (CQ)** ist der allgemeine
Anruf, damit dich jemand anspricht. Der Heartbeat wiederholt sich nach *☰ → Modi → JS8Call → Heartbeat*, mit den Abständen des Originalprogramms: auf Anforderung, 10, 15, 30, 60 oder beliebig viele Minuten.
In Klammern steht auf dem Knopf, wie lange es bis zum nächsten dauert.

**Aktivität in JS8Call.** Der eingeklappte Streifen rechts zählt die Neuigkeiten. Ausgeklappt zeigt er, wer auf deinen Heartbeat antwortet und wie stark er dich empfängt, wer dich etwas fragt (INFO?, SNR?…) und was
geantwortet wurde. *Alles* zeigt auch die Heartbeats der anderen. Ein Klick auf eine Zeile öffnet die Unterhaltung. Die letzten 300 bleiben gespeichert.

✓ gesendet, unterwegs oder in einem Postfach · ✓✓ vom Empfänger bestätigt.

## Vom Handy im eigenen Netz
Starte das Programm mit `--host 0.0.0.0 --password DEIN_PASSWORT` und öffne auf dem Handy die Adresse des Rechners, Port 8073.
Die Verbindung ist nicht verschlüsselt: Mach sie nicht aus dem Internet erreichbar. `--help` zeigt die übrigen Optionen.

## Bauen
| Paket | Befehl | Wo |
|---|---|---|
| AppImage | `bash empaqueta/appimage.sh` | Jedes Linux; nur `curl` und `tar` nötig |
| Windows portable | `powershell -ExecutionPolicy Bypass -File empaqueta\windows.ps1` | Windows mit Python 3.13 |
| DMG | `bash empaqueta/macos.sh` | Ein Mac desselben Typs mit Python 3.13 |

Das Ergebnis liegt in `salida/`. Auf GitHub erledigt `.github/workflows/paquetes.yml` alles: Wenn du einen Tag hochlädst,
baut und testet es und veröffentlicht die Version. Er muss mit `VERSION` in `nucleo/comun.py` übereinstimmen:
```
git tag v0.21.0 && git push origin v0.21.0
```
Aus dem Quellcode unter Debian oder Ubuntu: `bash instalar.sh`, dann `./radiochat`.

## Aufbau
`radiochat.py` Server · `nucleo/` Audio, PTT, Modem und Station · `modos/` ein Ordner pro Modus · `web/` Oberfläche · `idiomas/`
Übersetzungen · `empaqueta/` Pakete · `pruebas/` Tests. Der Code ist auf Spanisch geschrieben. Einen Modus hinzufügen:
[modos/LEEME.md](modos/LEEME.md) (auf Spanisch). Eigene Modi können auch im Datenordner unter `modos/` liegen.

## Stand und Lizenz
Experimentelles Programm. In der Simulation, über Soundkarte und mit JS8Call 2.2.0 getestet; bisher wenig Erfahrung im Funkbetrieb.

Lizenz: [GPL-3.0](LICENSE). Modem und JS8Call-Modus stammen von [JS8Call](https://github.com/js8call/js8call) und WSJT-X ab.
Das Rattlegram-Modem stammt von [aicodix](https://github.com/aicodix/rattlegram), mit eigener Lizenz in `modos/rattlegram/fuente/`.
Karte: Natural Earth (gemeinfrei) und GeoNames (CC BY 4.0).
