<p align="center"><img src="empaqueta/icono.svg" width="120" alt="RadioChat"></p>
<h1 align="center">RadioChat</h1>
<p align="center">Messaggi brevi via radio, con l'aspetto di una chat. Pensato per la CB (27 MHz) in banda laterale.</p>

<p align="center">
  <a href="README.md"><img src="docs/banderas/es.svg" width="24" alt=""> Español</a> &nbsp;·&nbsp;
  <a href="README.en.md"><img src="docs/banderas/en.svg" width="24" alt=""> English</a> &nbsp;·&nbsp;
  <a href="README.fr.md"><img src="docs/banderas/fr.svg" width="24" alt=""> Français</a> &nbsp;·&nbsp;
  <a href="README.it.md"><img src="docs/banderas/it.svg" width="24" alt=""> <b>Italiano</b></a> &nbsp;·&nbsp;
  <a href="README.de.md"><img src="docs/banderas/de.svg" width="24" alt=""> Deutsch</a>
</p>

<p align="center"><a href="../../releases/latest"><b>⬇ Scarica</b></a> &nbsp; <a href="../../actions/workflows/paquetes.yml"><img src="../../actions/workflows/paquetes.yml/badge.svg" alt="Compilazione"></a></p>

![Una conversazione in RadioChat](docs/img/chat.it.webp)

Scrivi, e RadioChat trasmette il testo come suono con la tua radio. Non servono Internet né server: le stazioni parlano tra loro, e
quelle che ne sentono altre fanno da ponte.

- **Tre modi** nello stesso programma: **RadioChat**, veloce; **JS8Call**, compatibile con il programma originale; e **Rattlegram**,
  per walkie-talkie con VOX, compatibile con l'app Android.
- **Due radio insieme**, per esempio il CB e un walkie-talkie PMR, con un ponte che passa i messaggi dall'una all'altra.
- **Conferma e inoltro:** ripete ciò che si perde, passa per stazioni intermedie e conserva i messaggi fino a 72 ore.
- **Linea di vista** tra due punti, con il profilo del terreno. Il posto scelto si invia via radio, e il telefono ci porta con una bussola.
- **Telecomando** per accendere e spegnere via radio i tuoi ripetitori, anche se sono un telefono. La chiave passa con un codice QR.
- **Rubrica** che si riempie da sola, con le stazioni dirette e quelle raggiungibili tramite altre.
- **Mappa del mondo con griglia Maidenhead**, che funziona senza connessione.
- Tema chiaro e scuro, sfondo personale e cinque lingue.

> **Tutto viaggia in chiaro.** Chiunque sia sulla frequenza può leggerlo. Il programma inoltre **trasmette da solo**: si annuncia ogni
> 15 minuti e risponde alle richieste. Controlla che cosa consente il tuo Paese in fatto di frequenze, potenza e modi.

| Rubrica | Mappa |
|---|---|
| ![Rubrica](docs/img/agenda.it.webp) | ![Mappa](docs/img/mapa.it.webp) |

## Installare
Scarica il file per il tuo sistema da [Releases](../../releases/latest). Si apre nel browser, all'indirizzo `http://127.0.0.1:8073`.

| Sistema | File | Come si apre |
|---|---|---|
| **Linux** (2018 o successivo) | `…-linux-x86_64.AppImage`<br>`…-linux-aarch64.AppImage` (Raspberry Pi a 64 bit) | `chmod +x RadioChat-*.AppImage` e doppio clic |
| **Windows** 10 e 11, 64 bit | `…-windows-x64-portable.zip` | Estrai e apri `RadioChat.exe`. Non si installa |
| **macOS** 10.15 o successivo, Intel | `…-macos-intel.dmg` | Trascina RadioChat in Applicazioni |
| **macOS** 11 o successivo, serie M | `…-macos-apple-silicon.dmg` | Trascina RadioChat in Applicazioni |

**Linux:** Alla prima apertura l'AppImage si aggiunge da sola al menu delle applicazioni, con la sua icona. Se sposti il file, aprilo una volta dalla nuova posizione.

I programmi non hanno una firma commerciale, quindi la prima volta il sistema avvisa:
- **Windows:** «Ulteriori informazioni», poi «Esegui comunque».
- **macOS:** aprilo una volta, poi Impostazioni di Sistema → Privacy e sicurezza → «Apri comunque». Consenti il microfono: è da lì che
  entra l'audio della radio.

Per spegnerlo: il pulsante ⏻, in alto, accanto al nome. Chiudere la scheda non lo ferma.

### Provarlo senza radio
☰ → Modalità sviluppatore → **Apri il laboratorio**: più stazioni simulate che parlano tra loro. «In catena» mostra l'inoltro.

## Collegare la radio
Va bene qualsiasi interfaccia con ingresso e uscita audio, e PTT tramite porta seriale USB (EasyDigi e simili), VOX o Hamlib.

| Interfaccia | Radio |
|---|---|
| Uscita del computer → trasformatore → **audio TX** | Ingresso audio del connettore microfono |
| **Audio RX** → trasformatore → ingresso del computer | Uscita ausiliaria o altoparlante esterno |
| **PTT** (collettore dell'optoisolatore) | Piedino PTT del microfono |
| **GND** lato radio (emettitore dell'optoisolatore) | Massa del microfono |

I piedini del microfono cambiano da una radio all'altra: consulta il manuale. Non unire la massa del computer a quella della radio.

1. Con la radio **spenta**, apri ☰, scegli il PTT, la porta e la linea RTS, e salva.
2. Accendila con un carico fittizio e premi «Prova solo il PTT»: deve trasmettere per 1 secondo **e tornare**. Se non trasmette, prova
   DTR. Se resta in trasmissione, scollega l'USB.
3. Scegli le schede audio e alza il volume di ricezione finché l'indicatore dice «corretto».
4. Premi «Trasmetti 2 s di tono», alza il livello finché l'ALC comincia a muoversi e abbassalo un po'. Togli compressore, eco e roger beep.
5. Con il PTT via cavo, imposta «Tono iniziale» a 100 ms.

I modi digitali trasmettono a potenza continua: comincia basso e controlla che la radio non si scaldi.

### Permesso della porta USB
Solo su Linux, e una volta sola. Se compare «nessun permesso», esegui questo; poi esci dalla sessione e rientra:
```
./RadioChat-*.AppImage --permisos-usb
```
Se la porta non compare e hai installato `brltty`, è lui a prendersi gli adattatori CH340: `sudo apt remove brltty`.

## Due radio e ponte
Con due schede audio USB puoi tenere insieme il CB e un walkie-talkie. In ☰ → **Seconda radio**, attivala, scegli il suo modo
(Rattlegram), le sue schede e il PTT, e salva. RadioChat ricorda ogni scheda dal nome e dalla presa USB, non dal numero che le dà il
sistema: se una manca lo dice, e non ne usa un'altra al suo posto. Su Linux si riapre da sola quando la ricolleghi.

**Walkie-talkie con VOX:** lascia il tono iniziale a circa 600 ms e aumentalo se si perde l'inizio. Metti la sensibilità del VOX al massimo
e togli il roger beep. Se i messaggi arrivano ma i ✓✓ no, aumenta «Attesa prima di rispondere» in Modi → Rattlegram.

**Rete e ripetitore:** i messaggi passano di walkie-talkie in walkie-talkie fino a chi non si sente direttamente. Una stazione in un posto alto
può fare da ripetitore per tutti: attivalo in Modi → Rattlegram → Ripetitore. RadioChat per Android usa la stessa rete, descritta in
[PROTOCOLO.md](modos/rattlegram/PROTOCOLO.md) (in spagnolo).

**Ponte:** l'interruttore è sotto l'elenco delle conversazioni. Passa i messaggi per tutti, per i tuoi gruppi e per chi si sente solo
sull'altra radio, con il nome dell'autore davanti (`30ABC1> ciao`) o dietro in JS8Call (`CIAO *DE* 30ABC1`). Ciò che ha già attraversato un
ponte non ne attraversa un altro. JS8Call impiega da 1 a 3 minuti per messaggio: se il walkie-talkie ha molto traffico, una parte non passerà.

> In PMR446 molti Paesi non ammettono dati, né stazioni fisse o ripetitori. Controlla le tue norme prima di usare lì il ponte.

## Messaggi lunghi, note e backup
- **Messaggi lunghi:** fino a 9 parti, come gli SMS. Ognuna è confermata; dall'altra parte si vede un solo messaggio e si può chiedere la parte mancante.
- **Le mie note:** una conversazione con se stessi, mai trasmessa. **Ricerca** in ogni conversazione con la lente.
- **Backup:** ☰ → *Salva un backup*. Messaggi, rubrica, impostazioni e chiavi del telecomando; si apre anche su Android.
- **Dati:** `~/.local/share/radiochat` e `~/.config/radiochat` su Linux, `~/Library/Application Support/RadioChat` su macOS, AppData su Windows.
  Su chiavetta USB, crea un file vuoto `portable.txt` accanto a `RadioChat.exe`.

## Avvisi meteo via radio
Chi è in montagna senza copertura chiede via radio, e il computer di casa risponde con gli avvisi ufficiali AEMET (Spagna) per la sua posizione.
Senza IA: RadioChat legge i dati da [mcp-meteo](https://github.com/maxlinux2000/mcp-meteo), installato sullo stesso computer, e lo avvia se serve.

- **Chiedere:** il pulsante `METEO?`, o dal telefono tocca il nome della stazione → *Chiedi gli avvisi meteo qui*. Modi RadioChat e Rattlegram.
- **Avvisare tutti:** *Impostazioni → Avvisa tutti del maltempo nella mia zona*: quando compare o cambia un avviso, ogni ora e alla fine. Spento di serie.
- Senza Internet, con dati di oltre un'ora o fuori zona risponde NON SI SA, mai «nessun avviso».

## Telecomando
Il pulsante **Comando** apre una barra a destra. Serve a fermare e riavviare via radio un tuo ripetitore, senza salire in montagna.

1. In **Aggiungi un dispositivo** scrivi il nome del ripetitore e premi **Crea chiave e QR**. Resta nell'elenco dei dispositivi controllati.
2. Se il ripetitore è un **telefono**, scansionalo da lì: *Radio → Telecomando → Scansiona QR*. Se è un altro **computer**, scrivi la chiave nella
   sua barra Comando, in «Lascia controllare questo computer».
3. Per comandare anche dal tuo telefono, scansiona lo stesso QR.

Puoi spegnerlo senza limite o da 1 a 24 ore, e poi torna da solo. La risposta dice com'è rimasto e, se è un telefono, quanta batteria ha.
Gli ordini viaggiano in chiaro, come tutto, ma con un codice che vale una sola volta. Chi li sente non può ripeterli né inventarne altri.
Chi vede il QR può comandare: non pubblicarlo. Funziona con RadioChat e Rattlegram, non con JS8Call.

## Linea di vista
In **Mappa → Linea di vista** metti due punti, A e B, toccando la mappa o scrivendo un locatore, delle coordinate o una stazione. Vedrai il profilo
del terreno, se si vedono e di quanto alzare le antenne. **Sali all'altura più vicina** porta il punto alla cima entro 500 m.

La prima volta bisogna scaricare il rilievo della zona: circa 11 MB per ogni quadrato di 1° × 1°. Poi funziona senza connessione. È l'unica cosa che RadioChat chiede a
Internet, e solo quando premi Scarica.

Con **Invia A a…** mandi il posto a un'altra stazione. Se ha RadioChat per Android, apre il messaggio e una bussola indica direzione e distanza, in linea retta.

**Zone viste da A** colora la mappa attorno a quel punto: verde, si vede bene; giallo, si vede appena; rosso, coperto. Metti A dove devi arrivare e cerca un posto verde per B. Vale per l'altezza
d'antenna indicata in B: più è alta, più zone si aprono. Non dice fin dove arriva la tua potenza.

Il calcolo non vede edifici né alberi. È pensato per VHF e UHF; in CB l'onda aggira meglio gli ostacoli e può arrivare anche se risulta coperta.
Rilievo: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles), di Mapzen, con [queste fonti](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

## I tre modi
Si scelgono con due interruttori. Quello in alto è il programma con cui parli: **RadioChat** o **JS8Call**. Quello in basso, il protocollo con cui si
trasmette: **JS8** o **Rattlegram**. JS8Call ha solo JS8, quindi scegliendolo il protocollo cambia da solo. RadioChat con JS8 usa un formato proprio,
che JS8Call non capisce.

| | RadioChat JS8 | JS8Call | RadioChat Rattlegram |
|---|---|---|---|
| Parla con | Altri RadioChat | JS8Call originale e RadioChat in questo modo | Altri RadioChat e l'app Rattlegram |
| 128 caratteri | Circa 8 s | Da 1 a 3 min | Meno di 2 s |
| Testo | Tutto, emoji comprese | Maiuscole; senza accenti se chiedi conferma | Tutto, emoji comprese; 170 byte in totale |
| Orologio | Non importa | In orario, con meno di 1 s di errore | Non importa |
| Se non arriva | Ripete, inoltra e conserva | Lo ripeti tu, o lo lasci nella casella di un'altra stazione | Ripete. L'app non conferma |

**Heartbeat e CQ in JS8Call.** In questo modo ci sono due pulsanti. **Heartbeat** dice che sei in ascolto; gli altri rispondono da soli con il segnale con cui ti ricevono. **Annunciami (CQ)** è la
chiamata generale, perché qualcuno ti parli. L'heartbeat si ripete secondo *☰ → Modi → JS8Call → Heartbeat*, con gli intervalli del programma originale: a richiesta, 10, 15, 30, 60 o i minuti che vuoi.
Il pulsante mostra, tra parentesi, quanto manca al prossimo.

**Attività in JS8Call.** La striscia compressa a destra conta le novità. Aprila per vedere chi risponde al tuo heartbeat e con che segnale ti riceve, chi ti chiede qualcosa (INFO?, SNR?…) e cosa gli è stato
risposto. *Tutto* mostra anche gli heartbeat degli altri. Clicca una riga per aprire la conversazione. Si conservano le ultime 300.

✓ trasmesso, in viaggio o in una casella · ✓✓ confermato dal destinatario.

## Dal telefono, nella tua rete
Avvia il programma con `--host 0.0.0.0 --password LA_TUA_PASSWORD` e apri dal telefono l'indirizzo del computer, porta 8073.
La connessione non è cifrata: non esporla a Internet. `--help` mostra le altre opzioni.

## Compilare
| Pacchetto | Comando | Dove |
|---|---|---|
| AppImage | `bash empaqueta/appimage.sh` | Qualsiasi Linux; servono solo `curl` e `tar` |
| Windows portable | `powershell -ExecutionPolicy Bypass -File empaqueta\windows.ps1` | Windows con Python 3.13 |
| DMG | `bash empaqueta/macos.sh` | Un Mac dello stesso tipo, con Python 3.13 |

Il risultato finisce in `salida/`. Su GitHub fa tutto `.github/workflows/paquetes.yml`: quando invii un'etichetta
compila, prova e pubblica la versione. Deve coincidere con `VERSION` in `nucleo/comun.py`:
```
git tag v0.21.0 && git push origin v0.21.0
```
Per usarlo dal codice su Debian o Ubuntu: `bash instalar.sh`, poi `./radiochat`.

## Com'è fatto
`radiochat.py` server · `nucleo/` audio, PTT, modem e stazione · `modos/` una cartella per modo · `web/` interfaccia · `idiomas/`
traduzioni · `empaqueta/` pacchetti · `pruebas/` prove. Il codice è scritto in spagnolo. Per aggiungere un modo:
[modos/LEEME.md](modos/LEEME.md) (in spagnolo). I tuoi modi possono stare anche nella cartella dei dati, dentro `modos/`.

## Stato e licenza
Programma sperimentale. Provato in simulazione, tramite scheda audio e con JS8Call 2.2.0; ancora poca esperienza in aria.

Licenza [GPL-3.0](LICENSE). Il modem e il modo JS8Call derivano da [JS8Call](https://github.com/js8call/js8call) e WSJT-X.
Il modem Rattlegram è di [aicodix](https://github.com/aicodix/rattlegram), con licenza propria in `modos/rattlegram/fuente/`.
Mappa: Natural Earth (pubblico dominio) e GeoNames (CC BY 4.0).
