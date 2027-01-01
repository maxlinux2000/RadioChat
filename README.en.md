<p align="center"><img src="empaqueta/icono.svg" width="120" alt="RadioChat"></p>
<h1 align="center">RadioChat</h1>
<p align="center">Short messages over the radio that look like a chat. Designed for CB (27 MHz) on sideband.</p>

<p align="center">
  <a href="README.md"><img src="docs/banderas/es.svg" width="24" alt=""> Español</a> &nbsp;·&nbsp;
  <a href="README.en.md"><img src="docs/banderas/en.svg" width="24" alt=""> <b>English</b></a> &nbsp;·&nbsp;
  <a href="README.fr.md"><img src="docs/banderas/fr.svg" width="24" alt=""> Français</a> &nbsp;·&nbsp;
  <a href="README.it.md"><img src="docs/banderas/it.svg" width="24" alt=""> Italiano</a> &nbsp;·&nbsp;
  <a href="README.de.md"><img src="docs/banderas/de.svg" width="24" alt=""> Deutsch</a>
</p>

<p align="center"><a href="../../releases/latest"><b>⬇ Download</b></a> &nbsp; <a href="../../actions/workflows/paquetes.yml"><img src="../../actions/workflows/paquetes.yml/badge.svg" alt="Build"></a></p>

![A conversation in RadioChat](docs/img/chat.en.webp)

You type, and RadioChat transmits the text as sound through your radio. It needs no Internet and no servers: stations talk to each
other, and those that can hear others act as a bridge.

- **Three modes** in one program: **RadioChat**, which is fast; **JS8Call**, compatible with the original program; and **Rattlegram**,
  for handhelds with VOX, compatible with the Android app.
- **Two radios at once**, for example the CB and a PMR handheld, with a bridge that passes messages between them.
- **Confirmation and relaying:** it repeats what is lost, goes through intermediate stations and keeps messages for up to 72 hours.
- **Line of sight** between two points, with the terrain profile. The chosen place is sent by radio, and the phone leads you there with a compass.
- **Remote control** to turn your repeaters on and off by radio, including those that are a phone. The key is passed with a QR code.
- **Contacts** that fill in by themselves, with direct stations and those reached through others.
- **World map with a Maidenhead grid** that works offline.
- Light and dark themes, your own background and five languages.

> **Everything is sent in the clear.** Anyone on the frequency can read it. The program also **transmits by itself**: it announces
> itself every 15 minutes and answers queries. Check what your country allows in terms of frequencies, power and modes.

| Contacts | Map |
|---|---|
| ![Contacts](docs/img/agenda.en.webp) | ![Map](docs/img/mapa.en.webp) |

## Install
Download the file for your system from [Releases](../../releases/latest). It opens in your browser at `http://127.0.0.1:8073`.

| System | File | How to open it |
|---|---|---|
| **Linux** (2018 or later) | `…-linux-x86_64.AppImage`<br>`…-linux-aarch64.AppImage` (64-bit Raspberry Pi) | `chmod +x RadioChat-*.AppImage`, then double-click |
| **Windows** 10 and 11, 64-bit | `…-windows-x64-portable.zip` | Unzip and open `RadioChat.exe`. Nothing is installed |
| **macOS** 10.15 or later, Intel | `…-macos-intel.dmg` | Drag RadioChat to Applications |
| **macOS** 11 or later, M series | `…-macos-apple-silicon.dmg` | Drag RadioChat to Applications |

**Linux:** The first time you open it, the AppImage adds itself to the applications menu with its icon. If you move the file, open it once from its new location.

The programs have no commercial signature, so the system warns you the first time:
- **Windows:** “More info”, then “Run anyway”.
- **macOS:** open it once, then go to System Settings → Privacy & Security → “Open Anyway”. Allow the microphone: that is how the audio
  from the radio comes in.

To turn it off: the ⏻ button at the top, next to the name. Closing the tab does not stop it.

### Try it without a radio
☰ → Developer mode → **Open the lab**: several simulated stations that talk to each other. “In a chain” shows how relaying works.

## Connect your radio
Any interface will do if it has audio in and out, and PTT by USB serial port (EasyDigi and similar), VOX or Hamlib.

| Interface | Radio |
|---|---|
| Computer output → transformer → **TX audio** | Audio input on the microphone connector |
| **RX audio** → transformer → computer input | Auxiliary or external speaker output |
| **PTT** (optocoupler collector) | PTT pin on the microphone connector |
| **GND** on the radio side (optocoupler emitter) | Microphone ground |

Microphone pins differ from one radio to another: check its manual. Do not join the computer's ground to the radio's.

1. With the radio **off**, open ☰, choose the PTT, its port and the RTS line, and save.
2. Turn it on with a dummy load and press “Test the PTT only”: it should transmit for 1 second **and go back**. If it does not transmit,
   try DTR. If it keeps transmitting, unplug the USB.
3. Choose the sound devices and raise the receive volume until the meter says “correct”.
4. Press “Transmit a 2 s tone”, raise the level until the ALC starts to move and lower it a little. Turn off compressor, echo and roger beep.
5. With wired PTT, set “Lead-in tone” to 100 ms.

Digital modes transmit at continuous power: start low and make sure the radio does not overheat.

### USB port permission
Linux only, and only once. If you see “no permission”, run this; then log out and back in:
```
./RadioChat-*.AppImage --permisos-usb
```
If the port does not show up and `brltty` is installed, it is grabbing the CH340 adapters: `sudo apt remove brltty`.

## Two radios and the bridge
With two USB sound cards you can run the CB and a handheld at the same time. In ☰ → **Second radio**, turn it on, choose its mode
(Rattlegram), its cards and PTT, and save. RadioChat remembers each card by its name and USB socket, not by the number the system gives
it: if one is missing it says so and never uses another instead. On Linux, it reopens by itself when you plug it back in.

**Handheld with VOX:** leave "Lead-in tone" at about 600 ms and raise it if the beginning is lost. Set VOX sensitivity to maximum and turn
the roger beep off. If messages arrive but the ✓✓ do not, raise "Wait before replying" in Modes → Rattlegram.

**Network and repeater:** messages hop from handheld to handheld to reach stations that cannot hear each other. A station on high ground can
act as a repeater for everyone: turn it on in Modes → Rattlegram → Repeater. RadioChat for Android uses the same network, described in
[PROTOCOLO.md](modos/rattlegram/PROTOCOLO.md) (in Spanish).

**Bridge:** the switch is below the conversation list. It passes messages for everyone, for your groups and for anyone only heard on the
other radio, with the author's name in front (`30ABC1> hello`) or behind in JS8Call (`HELLO *DE* 30ABC1`). Anything that has already
crossed a bridge does not cross again. JS8Call takes 1 to 3 minutes per message: if the handheld is busy, some will not be passed on.

> On PMR446 many countries do not allow data, or base stations and repeaters. Check your rules before using the bridge there.

## Long messages, notes and backup
- **Long messages** go in up to 9 parts, like SMS. Each part is confirmed on its own; the other side sees one message and can ask for a missing part.
- **My notes:** a conversation with yourself that is never transmitted. **Search** inside any conversation with the magnifying glass.
- **Backup:** ☰ → *Save a backup*. It holds messages, contacts, settings and remote-control keys, and opens on Android too.
- **Data:** `~/.local/share/radiochat` and `~/.config/radiochat` on Linux, `~/Library/Application Support/RadioChat` on macOS, AppData on Windows.
  On a USB stick, create an empty `portable.txt` next to `RadioChat.exe`.

## Weather alerts by radio
Someone in the hills without coverage asks by radio, and the computer at home answers with AEMET's official alerts (Spain) for their position.
No AI involved: RadioChat reads the data from [mcp-meteo](https://github.com/maxlinux2000/mcp-meteo), installed on the same computer, and starts it if needed.

- **Ask:** the `METEO?` button, or on a phone tap the station's name → *Ask for the weather alerts here*. RadioChat and Rattlegram modes.
- **Warn everyone:** *Settings → Warn everyone of bad weather in my area*: when an alert appears or changes, hourly while it lasts, and when it ends. Off by default.
- Without Internet, with data over an hour old or outside the area covered, it says UNKNOWN, never "no alerts".

## Remote control
The **Remote** button opens a bar on the right. Use it to pause and resume a repeater of yours by radio, without climbing the hill.

1. Under **Add a device**, type the repeater's name and press **Create key and QR**. It stays in the list of controlled devices.
2. If the repeater is a **phone**, scan it from there: *Radio → Remote control → Scan QR*. If it is another **computer**, type the key in its
   Remote bar, under “Let others control this computer”.
3. To use your own phone as a remote too, scan the same QR code with it.

You can turn it off indefinitely or for 1 to 24 hours, after which it comes back by itself. The reply says how it was left and, for a phone, its battery level.
Commands are sent in the clear, like everything else, but carry a code that works only once. Whoever hears them can't replay them or make up others.
Whoever sees the QR code can send commands, so don't publish it. It works in RadioChat and Rattlegram, not in JS8Call.

## Line of sight
Under **Map → Line of sight** you set two points, A and B, by tapping the map or typing a locator, coordinates or a station. You'll see the terrain
profile, whether they are in view and how much the antennas would need to be raised. **Move to nearest high spot** takes the point to the highest place within 500 m.

The first time you need to download the terrain for that area: about 11 MB for each 1° × 1° square. After that it works offline. It is the only thing RadioChat requests from
the Internet, and only when you press Download.

**Send A to…** sends the place to another station. With RadioChat for Android they open the message and a compass shows which way to go and how far, in a straight line.

**Areas seen from A** colours the map around that point: green, clear view; yellow, barely in view; red, blocked. Put A where you need to reach and look for a green place for B. It applies to the
antenna height set for B: a higher one opens up more areas. It doesn't tell how far your power reaches.

The calculation doesn't see buildings or trees. It is meant for VHF and UHF; on CB the wave gets around obstacles better, and may be heard even when shown as blocked.
Terrain: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles), by Mapzen, from [these sources](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

## The three modes
Two switches choose them. The upper one is the program you talk to: **RadioChat** or **JS8Call**. The lower one is the protocol used on air: **JS8** or
**Rattlegram**. JS8Call only has JS8, so choosing it changes the protocol by itself. RadioChat over JS8 uses its own format, which JS8Call does not
understand.

| | RadioChat JS8 | JS8Call | RadioChat Rattlegram |
|---|---|---|---|
| Talks to | Other RadioChat stations | Original JS8Call, and RadioChat in this mode | Other RadioChat stations and the Rattlegram app |
| 128 characters | About 8 s | 1 to 3 min | Under 2 s |
| Text | Anything, emojis included | Capitals; no accents if you ask for confirmation | Anything, emojis included; 170 bytes in total |
| Clock | Does not matter | Correct to within 1 s | Does not matter |
| If it does not arrive | Repeats, relays and stores | You repeat it, or leave it in another station's mailbox | Repeats. The app does not confirm |

**Heartbeat and CQ in JS8Call.** That mode has two buttons. **Heartbeat** says you're listening; other stations answer by themselves with how well they receive you. **Announce me (CQ)** is the general
call, for someone to talk to you. The heartbeat repeats as set in *☰ → Modes → JS8Call → Heartbeat*, with the original program's intervals: on demand, 10, 15, 30, 60 or any number of minutes.
The button shows, in brackets, the time left until the next one.

**Activity in JS8Call.** The collapsed strip on the right counts what's new. Open it to see who answers your heartbeat and how well they receive you, who asks you something (INFO?, SNR?…) and what was
answered. *All* also shows other stations' heartbeats. Click a line to open the conversation with that station. The last 300 are kept.

✓ transmitted, on its way or in a mailbox · ✓✓ confirmed by the recipient.

## From your phone, on your own network
Start the program with `--host 0.0.0.0 --password YOUR_PASSWORD` and open the computer's address, port 8073, on your phone.
The connection is not encrypted: do not expose it to the Internet. `--help` lists the other options.

## Build
| Package | Command | Where |
|---|---|---|
| AppImage | `bash empaqueta/appimage.sh` | Any Linux; only needs `curl` and `tar` |
| Windows portable | `powershell -ExecutionPolicy Bypass -File empaqueta\windows.ps1` | Windows with Python 3.13 |
| DMG | `bash empaqueta/macos.sh` | A Mac of the same type, with Python 3.13 |

The result goes to `salida/`. On GitHub, `.github/workflows/paquetes.yml` does it all: when you push a tag it builds, tests
and publishes the release. The tag must match `VERSION` in `nucleo/comun.py`:
```
git tag v0.21.0 && git push origin v0.21.0
```
To run it from source on Debian or Ubuntu: `bash instalar.sh`, then `./radiochat`.

## Inside
`radiochat.py` server · `nucleo/` audio, PTT, modem and station · `modos/` one folder per mode · `web/` interface · `idiomas/`
translations · `empaqueta/` packages · `pruebas/` tests. The code is written in Spanish. To add a mode, see
[modos/LEEME.md](modos/LEEME.md) (in Spanish). Your own modes can also go in the data folder, inside `modos/`.

## Status and licence
Experimental software. Tested in simulation, through a sound card and against JS8Call 2.2.0; still with little experience on the air.

Licence: [GPL-3.0](LICENSE). The modem and the JS8Call mode derive from [JS8Call](https://github.com/js8call/js8call) and WSJT-X.
The Rattlegram modem is by [aicodix](https://github.com/aicodix/rattlegram), under its own licence in `modos/rattlegram/fuente/`.
Map: Natural Earth (public domain) and GeoNames (CC BY 4.0).
