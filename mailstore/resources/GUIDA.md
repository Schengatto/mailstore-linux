# MailStore Linux - Guida utente

Versione: 0.1.0
Lingua: italiano

## Cos'e' MailStore Linux

MailStore Linux e' un'applicazione che ti permette di **scaricare e conservare in locale tutte le tue email**, in modo sicuro e cercabile, senza dover dipendere dal sito del tuo provider. E' pensata per girare da una chiavetta USB su qualunque PC Linux Mint senza installazione.

Funziona con i provider piu' comuni: Tiscali, Libero, Virgilio, Alice/TIM, Outlook.com, Yahoo, Gmail (con App Password) e qualunque server IMAP standard.

## Cosa serve

- Linux Mint 21 o successiva (anche distribuzioni simili: Ubuntu 22.04+, Debian 12+)
- Una chiavetta USB con almeno 200 MB liberi per l'app, piu' lo spazio per le email (es. ~1 GB per 50.000 email senza allegati grandi)
- Una connessione internet per la sincronizzazione

## Primo avvio

1. **Copia la cartella `MailStoreLinux/` sulla chiavetta USB.** All'interno trovi:
   - `MailStoreLinux.AppImage` - l'eseguibile
   - `data/` - cartella dove l'app salvera' tutto (vuota all'inizio)
   - `GUIDA.md` - questa guida
   - `README.txt` - istruzioni rapide

2. **Doppio click su `MailStoreLinux.AppImage`.** Se Linux ti dice che non e' eseguibile, apri un terminale, vai nella cartella e digita:
   ```
   chmod +x MailStoreLinux.AppImage
   ```
   Poi riprova.

3. **Imposta la master password.** Al primo avvio, l'app ti chiede di scegliere una "master password". Questa password protegge le credenziali dei tuoi account email (Tiscali, Gmail, ecc.) e ti viene chiesta ad ogni avvio.

   - Lunghezza minima: 8 caratteri
   - **Annotala in un posto sicuro**: se la perdi, dovrai re-inserire le password dei tuoi account (ma le email archiviate non vanno perse)
   - L'app non la salva mai in chiaro su disco

## Aggiungere un account email

Premi il pulsante `+ Account` nella barra degli strumenti. Si apre una procedura guidata in 3 passi:

### Passo 1 - Scegli il provider

Seleziona il tuo provider dalla lista:

| Provider | Note |
|---|---|
| Tiscali | Funziona con email + password normale |
| Libero | Funziona con email + password normale |
| Virgilio | Funziona con email + password normale |
| Alice / TIM | Funziona con email + password normale |
| Outlook.com / Hotmail / Live | Funziona con email + password normale (o App Password se hai 2FA) |
| Yahoo Mail | **Richiede App Password** (vedi sezione apposita) |
| Gmail | **Richiede App Password** (vedi sezione apposita) |
| Altro (IMAP generico) | Per provider non in elenco |

### Passo 2 - Inserisci le credenziali

- **Nome (visualizzato):** un nome a tua scelta che vedrai nell'app, es. "Posta personale"
- **Server IMAP:** gia' compilato per i provider noti
- **Porta:** gia' compilata (di solito 993)
- **Email completa:** es. `mario.rossi@tiscali.it`
- **Password:** la password del tuo account (o l'App Password se richiesta)

### Passo 3 - Verifica connessione

Premi `Verifica`. L'app prova a connettersi al server. Se tutto va bene, premi `Fine` e l'account viene salvato. Se la connessione fallisce, controlla:

1. La password (e' il problema piu' comune)
2. La connessione internet
3. Per Gmail/Yahoo: che tu abbia generato e usato una App Password, non la password normale

## Provider che richiedono App Password

### Gmail

Google ha disattivato l'accesso IMAP con la password normale nel 2022. Devi creare una App Password.

1. Vai su https://myaccount.google.com/signinoptions/two-step-verification e attiva la verifica in 2 passaggi (2FA) se non l'hai gia' fatta.
2. Vai su https://myaccount.google.com/apppasswords
3. Crea una password per l'app, dale il nome "MailStore Linux"
4. Google ti mostra una stringa di 16 caratteri (es. `abcd efgh ijkl mnop`). **Copiala subito** - non la rivedrai piu'.
5. Incollala nell'app come "Password" (gli spazi sono ignorati)

### Yahoo Mail

1. Vai su https://login.yahoo.com/account/security
2. Clicca "Genera password app"
3. Dai un nome ("MailStore Linux") e copia la password generata
4. Incollala nell'app

## Prima archiviazione

Dopo aver aggiunto un account, premi `Sincronizza tutto`.

L'app si connette al server, scarica la lista delle cartelle e poi scarica i messaggi uno a uno. **Puo' richiedere parecchio tempo** la prima volta:

- 1.000 email: 1-2 minuti
- 10.000 email: 10-20 minuti
- 100.000 email: parecchie ore

Durante la sincronizzazione vedi una finestra con la barra di avanzamento e la cartella in lavorazione. Puoi premere "Annulla" in qualsiasi momento - la prossima sincronizzazione riprende dal punto in cui ti sei fermato.

**Importante:** la sincronizzazione **non** modifica nulla sul server. Le email restano dove sono. L'app e' solo lettura.

## Sfogliare l'archivio

L'interfaccia ha 3 pannelli:

1. **A sinistra: l'albero.** Vedi i tuoi archivi, gli account dentro ciascuno, e le cartelle remote nidificate (Inbox, Inviata, ecc.). Click su una cartella per vederne i messaggi.

2. **Al centro: la lista messaggi.** Mostra mittente, oggetto, data, dimensione e un indicatore se ci sono allegati. Click su un messaggio per vederlo nel pannello di destra.

3. **A destra: l'anteprima.** Mostra gli header (Da, A, Oggetto, Data) e il corpo del messaggio. Gli allegati sono in basso - doppio click per aprirli.

**Privacy:** quando un'email contiene immagini esterne (di solito sono "tracking pixel" che dicono al mittente che l'hai aperta), l'app **non le carica** automaticamente.

## Stampare un'email

Quando stai visualizzando un messaggio nell'anteprima, puoi stamparlo in tre modi:

1. **Menu File → Stampa** (o la scorciatoia **Ctrl+P**)
2. **Pulsante stampante** nella barra strumenti dell'anteprima messaggio

Si apre la finestra di stampa del sistema operativo, dove puoi scegliere la stampante (o "Stampa su PDF") e le opzioni di pagina.

**Nota:** il pulsante e la voce di menu sono attivi solo quando un messaggio e' selezionato nell'anteprima.

## Cercare le email

In alto a destra c'e' la barra di ricerca. Scrivi una o piu' parole e premi Invio. La ricerca esplora:

- Oggetto
- Mittente
- Corpo del messaggio (testo)
- Testo estratto dagli allegati (PDF, DOCX, TXT, HTML)

**Sintassi supportata:**

- Parole singole: `riunione`
- Frasi tra virgolette: `"riunione di lunedi"`
- Operatori: `riunione AND mario`, `bilancio OR fattura`, `riunione NOT cancellata`
- Accenti: `perche` trova anche `perche'`

I risultati appaiono nella lista al centro. Click su uno per vederlo a destra.

## Backup dell'archivio

Per fare un backup: **copia l'intera cartella `MailStoreLinux/`** (compresa la sottocartella `data/`) su un altro disco. Tutto quello che ti serve e' li' dentro.

Strumenti consigliati:
- `cp -a MailStoreLinux/ /percorso/backup/`
- `rsync -av MailStoreLinux/ /percorso/backup/MailStoreLinux/`
- Qualsiasi tool di backup che supporti il copiare cartelle

Frequenza consigliata: dopo ogni grande sincronizzazione, o almeno una volta a settimana.

## Cambiare la master password

Menu `Strumenti -> Cambia master password...`. Inserisci quella vecchia, quella nuova, e conferma. Le credenziali vengono ri-cifrate con la nuova chiave.

## Problemi comuni

### "Ho dimenticato la master password"

La master password e' irrecuperabile per design (e' quello che la rende sicura). Soluzione:

1. Chiudi l'app
2. Cancella il file `data/credentials.enc`
3. Riapri l'app
4. Imposta una nuova master password
5. Aggiungi di nuovo i tuoi account (le password Tiscali/Gmail/ecc. devi reinserirle)

**Le email archiviate restano intatte.** Solo le credenziali sono perse.

### "Tiscali (o Libero, o Virgilio) rifiuta la connessione"

- Verifica di poter accedere alla webmail dello stesso PC col browser
- Aspetta qualche minuto e riprova (alcuni provider hanno rate limit)
- Controlla che la password sia esattamente quella della webmail
- Se hai cambiato la password recentemente, puo' servire qualche minuto perche' venga propagata sui server IMAP

### "Gmail dice che la password e' sbagliata anche se l'ho appena copiata dalla webmail"

9 volte su 10 il problema e' che stai usando la **password normale** invece dell'**App Password**. Vedi la sezione Gmail sopra.

### "La chiavetta USB e' piena"

Le email senza allegati occupano poco (~10 KB ognuna). Gli allegati grandi occupano molto. Soluzioni:

- Sposta `MailStoreLinux/` su un disco piu' capiente (basta copiare la cartella, l'app continua a funzionare da li')
- In Fase 5 (futura) ci sara' la cifratura+compressione che riduce lo spazio del ~60%

### "L'app non si avvia su un altro PC"

L'AppImage e' compatibile con Linux Mint 21+, Ubuntu 22.04+, Debian 12+ e simili. Se sei su una distribuzione molto vecchia (es. CentOS 7, Linux Mint 19), l'AppImage puo' non avere tutte le librerie necessarie. Soluzione: usa una distribuzione piu' recente.

### "Non vedo le immagini nelle email"

E' intenzionale: vedi la sezione Privacy sopra.

## Glossario

- **IMAP:** il protocollo standard per accedere alle email sui server. Le email restano sul server e vengono solo "consultate".
- **App Password:** una password speciale generata da Google/Yahoo/Microsoft per consentire l'accesso IMAP da app di terze parti, senza esporre la password principale del tuo account.
- **UIDVALIDITY:** un numero che il server assegna a ogni cartella IMAP. Se cambia, vuol dire che la cartella e' stata "ricostruita" e i numeri di messaggio precedenti non sono piu' validi. L'app gestisce questo caso automaticamente.
- **AppImage:** un formato di pacchetto Linux portabile: un singolo file eseguibile che contiene tutte le sue dipendenze. Non richiede installazione.
- **Master password:** la password principale che protegge il tuo file di credenziali. Diversa dalle password dei singoli account email.
- **Archivio:** un namespace separato dentro l'app. Puoi avere piu' archivi (es. "Personale" e "Lavoro") per tenere separati account diversi.

## Contatti e segnalazioni

Per segnalare problemi o suggerimenti, vedi il file README.md nel sorgente del progetto.
