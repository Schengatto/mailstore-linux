# MailStore Linux — Spec di design (Fase 1)

**Data:** 2026-04-08
**Autore:** brainstorming guidato (Claude + utente)
**Stato:** bozza in attesa di revisione utente
**Scope:** definisce la **Fase 1 (MVP)** di un'applicazione di archiviazione email portable per Linux Mint, ispirata a MailStore Home. Le fasi successive (2-5) sono descritte solo a livello di indice per inquadrare la roadmap; ogni fase successiva avrà il proprio spec dedicato.

---

## 1. Obiettivo del progetto

Realizzare un'applicazione desktop per Linux Mint che permetta di **archiviare in modo sicuro, deduplicato e ricercabile** le email provenienti da uno o più account IMAP, replicando le funzionalità chiave di MailStore Home con due differenze fondamentali:

1. Gira nativamente su Linux (non è una porting da Windows).
2. È **completamente portable**: l'eseguibile e tutti i dati vivono in una singola cartella spostabile su chiavetta USB, senza installazione né file di configurazione di sistema.

L'utente target principale è una persona con un account email Tiscali (e potenzialmente account aggiuntivi su Libero, Virgilio, Gmail, Outlook, Yahoo, IMAP generico) che vuole conservare in locale, in modo strutturato e cercabile, lo storico completo della propria posta.

---

## 2. Roadmap a fasi

Il progetto è suddiviso in 5 fasi indipendenti. Questa spec copre **solo la Fase 1**.

| Fase | Titolo | Contenuto sintetico |
|---|---|---|
| **1** (questa) | **Fondamenta + IMAP multi-provider** | Storage portable, archiviazione IMAP read-only da Tiscali/Libero/Virgilio/Gmail-AppPwd/Outlook/Yahoo/IMAP generico, ricerca full-text, UI PyQt6, master password, AppImage |
| 2 | Import file locali | `.eml`, `.mbox`, profili Thunderbird, Evolution, KMail |
| 3 | Client desktop avanzati + OAuth | OAuth2 Gmail/M365 vero, import `.pst` (libpff), `.msg` (extract-msg) |
| 4 | Export + ricerca avanzata | Export `.mbox`/`.eml`/PDF, query avanzate (`from:`, `subject:`, `has:attachment`, range date), tag manuali, statistiche |
| 5 | Automazione + hardening | Schedulazione (problema su USB: solo "sync all'avvio" o trigger manuale), compattazione, GC, cifratura completa archivio, verifica integrità |

---

## 3. Requisiti della Fase 1

### 3.1 Funzionali

| ID | Requisito |
|---|---|
| F1 | L'utente può creare un archivio (namespace) e dargli un nome |
| F2 | L'utente può aggiungere uno o più account IMAP usando preset per provider comuni o configurazione manuale ("IMAP generico") |
| F3 | L'app si connette in IMAP **read-only** (`EXAMINE` + `BODY.PEEK[]`) e scarica tutti i messaggi di tutte le cartelle |
| F4 | I messaggi sono **deduplicati** per `content_hash` (sha256 dell'eml canonicalizzato) sia all'interno dello stesso account sia attraverso account diversi |
| F5 | Sync **incrementale**: al secondo run scarica solo i messaggi nuovi, gestendo correttamente i cambi di `UIDVALIDITY` |
| F6 | L'utente può navigare l'archivio tramite albero (archivio → account → cartelle remote nidificate) preservando la gerarchia originale |
| F7 | L'utente può cercare in tutto l'archivio (o restringere a cartella/account) con SQLite FTS5, ricerca case- e accent-insensitive |
| F8 | L'indice di ricerca include: subject, from, body plain text, **testo estratto da allegati** (PDF, DOCX, TXT) |
| F9 | L'utente può visualizzare il messaggio (header + body plain/HTML + lista allegati) con caricamento immagini esterne **disattivato di default** |
| F10 | L'utente può aprire/salvare singoli allegati su disco |
| F11 | Le password degli account sono memorizzate in un file cifrato (`credentials.enc`) protetto da una **master password** richiesta all'avvio |
| F12 | L'app è distribuita come **singolo AppImage** che, insieme alla sua cartella `data/`, costituisce un'installazione completa portable |
| F13 | L'app non scrive **mai** file fuori dalla propria cartella `data/` (eccetto temporanei brevi che vengono spostati in `data/`) |
| F14 | L'app è interamente in **italiano** (con inglese come fallback per altri locale) |
| F15 | È inclusa una **guida utente in italiano (`GUIDA.md`)** con setup passo-passo per ogni provider supportato |

### 3.2 Non funzionali

| ID | Requisito |
|---|---|
| NF1 | La UI non si blocca mai durante operazioni lunghe (sync, ricerca su archivi grandi, indicizzazione) |
| NF2 | L'app supporta archivi fino a ~500.000 messaggi senza degrado percepibile della UI (lazy loading delle liste) |
| NF3 | Il sync è interrompibile in qualsiasi momento senza corruzione del DB (commit ogni 50 messaggi, transazioni atomiche) |
| NF4 | Gli `.eml` salvati su disco sono **byte-perfect** rispetto a quanto ricevuto dal server (lo stream è preservato; la canonicalizzazione vive solo come buffer per l'hash) |
| NF5 | La master password è derivata via **Argon2id** (m=64MiB, t=3, p=4) prima di essere usata come chiave di cifratura |
| NF6 | La cifratura del file credenziali usa **XChaCha20-Poly1305** (AEAD autenticato) |
| NF7 | Il `blob_path` salvato nel DB è **relativo** alla cartella `data/`, mai assoluto |
| NF8 | SQLite è configurato in **WAL mode** con `synchronous=NORMAL` per ottimizzare l'I/O su USB |
| NF9 | L'AppImage gira su Linux Mint 21+ (kernel >= 5.15, glibc >= 2.35) senza dipendenze di sistema oltre a Xorg/Wayland e libc |
| NF10 | Test unitari coprono almeno: canonicalizzazione headers, dedup hash, sync incrementale, decifratura credenziali, paginazione FTS |

### 3.3 Fuori scope (Fase 1, esplicito)

- Composizione/invio di email (non è un client, è un archiviatore)
- Modifica o eliminazione di messaggi nell'archivio
- Drag & drop di messaggi fra cartelle
- Anteprima inline di PDF/immagini grandi (apertura via `xdg-open`)
- Tag manuali, etichette, categorie
- Stampa
- Plugin / estensioni
- Schedulazione automatica del sync (rivisitato in Fase 5)
- Cifratura dell'intero archivio (solo le credenziali sono cifrate)
- OAuth2 vero per Gmail / Microsoft 365 (Fase 3)
- Import da file `.mbox`, `.eml`, `.pst`, `.msg`, profili Thunderbird (Fase 2/3)
- Multi-thread sync (un account alla volta nella Fase 1)
- Streaming download per allegati > 100 MB

---

## 4. Architettura

### 4.1 Suddivisione in moduli

L'app è divisa in 5 moduli con confini netti, ognuno indipendente, testabile, con interfaccia minima verso gli altri.

```
┌─────────────────────────────────────────────────────────┐
│                       ui/  (PyQt6)                      │
│   wizard account · albero · lista · viewer · search     │
└──────────────────┬──────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────┐
│                     services/                           │
│  ArchiveService · SyncService · SearchService           │
│  (orchestrano core + storage; emettono segnali Qt)      │
└─────┬──────────────────────┬─────────────────────┬──────┘
      │                      │                     │
      ▼                      ▼                     ▼
┌──────────────┐    ┌──────────────────┐   ┌──────────────┐
│ imap/        │    │ storage/         │   │ search/      │
│ ImapClient   │    │ Database (SQLite)│   │ FtsIndex     │
│ (read-only)  │    │ BlobStore (.eml) │   │ (FTS5)       │
│ providers/   │    │ AttachmentText   │   │              │
└──────────────┘    └──────────────────┘   └──────────────┘
                            │
                            ▼
                   ┌──────────────────┐
                   │ data/            │
                   │ (relativo a app) │
                   └──────────────────┘
```

### 4.2 Responsabilità dei moduli

#### `imap/`
**Solo** parla IMAP. Non sa nulla di SQLite, FTS, filesystem locale.

- `ImapClient`: connect/disconnect, list_folders, examine_folder, fetch_uids, fetch_message. **Read-only by design**: nessun metodo `delete`/`store`/`expunge` esiste sull'oggetto. Internamente usa `imaplib.IMAP4_SSL`.
- `providers.py`: catalogo statico dei preset (`Provider` dataclass: `id`, `display_name`, `imap_host`, `imap_port`, `use_ssl`, `auth_type`, `setup_notes_md`).
- `canonicalize.py`: funzione `canonicalize_eml(raw: bytes) -> bytes` che rimuove header volatili (`Received:`, `Return-Path:`, `Delivered-To:`, `X-Received:`), normalizza CRLF, ordina gli header rimanenti in modo deterministico. Usata solo per calcolare l'hash; il blob salvato è l'originale.
- `mutf7.py`: encode/decode dei nomi cartella IMAP modified-UTF-7.

Testabile contro un fake IMAP server in-memory (`tests/fakes/fake_imap.py`).

#### `storage/`
Gestisce SQLite (schema, migrazioni, query, transazioni) e il BlobStore filesystem.

- `Database`: connessione SQLite, applicazione delle migrazioni, query CRUD per `messages`, `accounts`, `folders`, `message_placements`. Espone metodi a livello di dominio (es. `insert_message_if_new(content_hash, raw_bytes, parsed_meta) -> message_id`), non SQL grezzo.
- `BlobStore`: gestisce il pool `blobs/` con sharding 256-way (primi 2 hex-char dell'hash). Metodi: `store(hash: str, raw: bytes) -> str` (ritorna path relativo), `read(relative_path: str) -> bytes`, `exists(hash: str) -> bool`. Usa scrittura atomica (`write to .tmp + rename`).
- `migrations/`: cartella con file SQL numerati (`001_init.sql`, `002_…sql`). Migrazioni applicate automaticamente all'apertura del DB.
- `attachment_text.py`: estrazione testo da allegati. Funzioni separate per ogni formato (`extract_pdf`, `extract_docx`, `extract_txt`, `extract_html_inline`). Failure-safe: se un estrattore solleva, ritorna stringa vuota e logga.

Non importa nulla da `imap/` o `ui/`.

#### `search/`
Wrapper minimale sopra SQLite FTS5.

- `FtsIndex`: `index(message_id, subject, from_addr, body_text, attachments_text)` e `search(query, scope=None) -> list[message_id]`. Lo `scope` è opzionale e restringe a un account o cartella.
- L'indice è una virtual table SQLite FTS5 nello stesso `catalog.db` (no separazione, transazioni atomiche).
- Modalità FTS5 **contentless** (`content=''`): l'indice non duplica il testo, ricostruzione preview tramite `messages.id`.

#### `services/`
Orchestrazione. Unico strato che conosce più di un modulo sotto.

- `ArchiveService`: gestione archivi (crea, apri, lista). Mantiene un riferimento al `Database` e al `BlobStore` dell'archivio attivo.
- `SyncService(QObject)`: orchestrazione del sync IMAP. Prende un `ImapClient`, `Database`, `BlobStore`, `FtsIndex`. Esegue su `QThread` separato. Emette segnali Qt:
  - `progress(folder: str, current: int, total: int)`
  - `message_added(message_id: int)`
  - `folder_done(folder: str, count: int)`
  - `error(folder: str, msg: str)` — non fatale, continua
  - `fatal(msg: str)` — fatale, abortisce
  - `finished(stats: dict)`
  - Cancel via flag `_should_stop` controllato fra un messaggio e l'altro.
- `SearchService`: facciata per la UI sopra `FtsIndex`. Gestisce parsing query semplice (frasi, AND/OR/NOT), espande lo scope, ritorna risultati ordinati per rank o data.
- `CredentialService`: gestione del file `credentials.enc`. Metodi: `unlock(master_password: str) -> bool`, `set_master_password(new: str)`, `change_master_password(old, new)`, `get_password(account_id: int) -> str`, `set_password(account_id, password)`. Le password decifrate vivono solo in RAM (dict interno); azzerate via `bytearray` overwrite alla chiusura.

#### `ui/`
PyQt6 puro. Non importa mai direttamente `imap/`, `storage/`, `search/` — passa sempre per `services/`.

- `main_window.py`: `QMainWindow` con layout 3 pannelli (vedi sezione 7).
- `widgets/`: widget custom (`ArchiveTreeView`, `MessageListView`, `MessagePreview`).
- `dialogs/`: dialoghi (`UnlockDialog`, `AccountWizard`, `SyncProgressDialog`, `ChangeMasterPasswordDialog`, `AboutDialog`).
- `models/`: subclass di `QAbstractItemModel` per albero e lista (lazy loading).
- `translations/`: file `.ts` (it, en) e `.qm` compilati.

### 4.3 Confini e regole di import

| Modulo | Può importare da |
|---|---|
| `imap/` | (solo libreria standard + dipendenze esterne) |
| `storage/` | (solo libreria standard + dipendenze esterne) |
| `search/` | `storage/` (per accedere allo stesso `catalog.db`) |
| `services/` | `imap/`, `storage/`, `search/` |
| `ui/` | `services/` — **mai** direttamente `imap/storage/search` |

Questa regola è verificata da un test (`test_import_boundaries.py`) che fa parsing AST dei file e fallisce se trova import vietati.

---

## 5. Modello dati

### 5.1 Layout filesystem (cartella USB completa)

```
MailStoreLinux/                       ← cartella che metti su USB
├── MailStoreLinux.AppImage           ← eseguibile (~120 MB)
├── README.txt                        ← istruzioni minime in italiano
├── GUIDA.md                          ← guida completa in italiano
└── data/                             ← TUTTI i dati vivono qui
    ├── config.toml                   ← preferenze UI, lista archivi
    ├── credentials.enc               ← file cifrato (master password)
    └── archives/
        └── tiscali/                  ← un archivio = un namespace
            ├── catalog.db            ← SQLite (metadati + FTS5)
            └── blobs/
                ├── 3a/               ← sharding 256-way (primi 2 hex)
                │   └── 3a7f2c…b1.eml
                ├── 5e/
                │   └── 5e09a4…d2.eml
                └── …
```

**Regole sui path:**
- L'app trova `data/` come `./data/` relativo all'eseguibile (`os.path.dirname(sys.executable)` in AppImage, `os.path.dirname(__file__)` in dev). Override via env var `MAILSTORE_DATA_DIR`.
- L'app **non scrive mai** fuori da `data/`. Niente XDG, niente `~/.config`, niente `~/.local`. I temporanei di breve durata vivono in `data/.tmp/` e vengono ripuliti all'avvio.
- Tutti i path nel DB sono relativi a `data/archives/<archive>/` (es. `blob_path = "blobs/3a/3a7f2c…b1.eml"`).

### 5.2 Schema SQLite (`catalog.db`)

```sql
-- Una riga per ogni .eml unico (deduplicato per content_hash)
CREATE TABLE messages (
    id              INTEGER PRIMARY KEY,
    content_hash    TEXT NOT NULL UNIQUE,    -- sha256 hex dell'.eml canonicalizzato
    message_id      TEXT,                    -- header Message-ID (NULL se assente)
    subject         TEXT,
    from_addr       TEXT,
    to_addrs        TEXT,                    -- JSON array
    cc_addrs        TEXT,                    -- JSON array
    date_sent       INTEGER,                 -- Unix timestamp UTC
    size_bytes      INTEGER NOT NULL,
    has_attachments INTEGER NOT NULL,        -- 0/1
    blob_path       TEXT NOT NULL,           -- relativo: "blobs/3a/3a7f2c…b1.eml"
    indexed_at      INTEGER NOT NULL
);
CREATE INDEX idx_messages_date ON messages(date_sent DESC);
CREATE INDEX idx_messages_msgid ON messages(message_id);

-- Account configurati (più di uno supportato)
CREATE TABLE accounts (
    id              INTEGER PRIMARY KEY,
    provider_id     TEXT NOT NULL,           -- "tiscali", "libero", "gmail", "generic_imap"...
    display_name    TEXT NOT NULL,           -- es. "Posta personale"
    kind            TEXT NOT NULL,           -- "imap" (per ora sempre)
    host            TEXT NOT NULL,
    port            INTEGER NOT NULL,
    use_ssl         INTEGER NOT NULL,
    username        TEXT NOT NULL,
    -- Password NON è qui: in credentials.enc, riferita per account_id
    last_sync_at    INTEGER
);

-- Cartelle remote scoperte (gerarchia preservata)
CREATE TABLE folders (
    id              INTEGER PRIMARY KEY,
    account_id      INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    path            TEXT NOT NULL,           -- "INBOX/Lavoro/Alpha", separatore '/'
    delimiter       TEXT NOT NULL,           -- separatore IMAP originale
    uidvalidity     INTEGER,                 -- IMAP UIDVALIDITY corrente
    uidnext         INTEGER,                 -- prossimo UID atteso
    UNIQUE(account_id, path)
);

-- Dove vive un messaggio: una riga per ogni cartella in cui è apparso
CREATE TABLE message_placements (
    id              INTEGER PRIMARY KEY,
    message_id      INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    folder_id       INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    imap_uid        INTEGER NOT NULL,
    imap_uidvalidity INTEGER NOT NULL,
    flags           TEXT,                    -- JSON array dei flag IMAP
    fetched_at      INTEGER NOT NULL,
    UNIQUE(folder_id, imap_uid, imap_uidvalidity)
);
CREATE INDEX idx_placements_message ON message_placements(message_id);
CREATE INDEX idx_placements_folder ON message_placements(folder_id);

-- Indice full-text (contentless: solo indice, niente duplicazione)
CREATE VIRTUAL TABLE messages_fts USING fts5(
    subject,
    from_addr,
    body_text,
    attachments_text,
    content='',
    tokenize = 'unicode61 remove_diacritics 2'
);

-- Versioning schema
CREATE TABLE schema_version (
    version INTEGER PRIMARY KEY,
    applied_at INTEGER NOT NULL
);
INSERT INTO schema_version VALUES (1, strftime('%s', 'now'));
```

**Note di implementazione:**

- **Dedup**: il `content_hash` è calcolato sull'output di `canonicalize_eml(raw)`, MAI sui byte grezzi. Il blob salvato è invece sempre l'originale ricevuto dal server (NF4).
- **Path nel blob**: `blob_path` è generato come `f"blobs/{hash[:2]}/{hash}.eml"`. Nessun cap su lunghezza nome file (sha256 hex = 64 char, ben sotto i limiti di ext4/exFAT).
- **`message_placements` è la tabella che abilita "1 file su disco, N cartelle"**. Cancellare un placement non cancella il messaggio (resta finché ha almeno 1 placement). GC dei messaggi orfani: Fase 5.
- **`UNIQUE(folder_id, imap_uid, imap_uidvalidity)`**: previene duplicati al sync incrementale e gestisce correttamente cambi di UIDVALIDITY (i vecchi placement restano, i nuovi sono distinti per UIDVALIDITY).
- **FTS5 contentless**: la tabella `messages_fts` non duplica il testo. I match restituiscono `rowid` che corrisponde a `messages.id` (impostato esplicitamente in `INSERT INTO messages_fts(rowid, subject, ...)`).
- **`tokenize = 'unicode61 remove_diacritics 2'`**: ricerca case-insensitive e accent-insensitive ("perchè" trova "perché"). Importante per l'italiano.
- **PRAGMA all'apertura**:
  ```
  PRAGMA journal_mode = WAL;
  PRAGMA synchronous = NORMAL;
  PRAGMA foreign_keys = ON;
  PRAGMA temp_store = MEMORY;
  PRAGMA cache_size = -20000;  -- 20 MB cache
  ```

### 5.3 Formato `credentials.enc`

Binario, header fisso + corpo cifrato.

```
Offset  Size    Campo
------  ----    -----
0       8       magic "MSLCRED1"
8       16      salt (per Argon2id)
24      4       argon_m (memory cost in KiB, uint32 LE)
28      4       argon_t (time cost, uint32 LE)
32      4       argon_p (parallelism, uint32 LE)
36      24      nonce (per XChaCha20-Poly1305)
60      …       ciphertext (JSON cifrato, tag MAC integrato in coda)
```

**Plaintext (JSON dentro al ciphertext):**

```json
{
  "version": 1,
  "credentials": [
    {"account_id": 1, "username": "tu@tiscali.it", "password": "..."},
    {"account_id": 2, "username": "tu@gmail.com",  "password": "..."}
  ]
}
```

**Operazioni:**

- **Set master password (primo lancio):** genera `salt` random 16 byte, deriva chiave 32 byte con Argon2id(m=64MiB, t=3, p=4), serializza JSON vuoto, cifra con XChaCha20-Poly1305 (nonce random), scrive atomicamente (`write .tmp + rename`).
- **Unlock:** legge header, deriva chiave con Argon2id e i parametri letti, prova a decifrare. Se MAC fallisce → password sbagliata.
- **Aggiungi/aggiorna password:** unlock → modifica dict in RAM → ri-cifra con stesso salt e nuovo nonce → scrive atomicamente.
- **Cambia master password:** unlock con vecchia → ri-deriva con nuovo salt random → ri-cifra → scrive atomicamente.

**Libreria**: `PyNaCl` (`nacl.secret.Aead` per XChaCha20-Poly1305) + `argon2-cffi` per Argon2id. Entrambe pure-python wrappers di librerie C ben testate (libsodium, libargon2).

**Master password persa**: è irrecuperabile by design. L'utente può eliminare `credentials.enc`, ri-impostare una nuova master password e re-inserire le password degli account. **L'archivio email non viene perso**: solo le password.

---

## 6. Logica di sync IMAP (Fase 1)

### 6.1 Flusso completo per un singolo account

```
1. CONNECT
   - imap.tiscali.it:993 (o equivalente per altro provider)
   - SSL/TLS, validazione certificato standard
   - LOGIN <username> <password decifrata in RAM>

2. LIST FOLDERS
   - Comando IMAP: LIST "" "*"
   - Decodifica nomi cartella da modified-UTF-7
   - Per ogni cartella:
     - Normalizza path (separatore originale -> '/')
     - INSERT OR IGNORE in folders(account_id, path, delimiter)

3. PER OGNI CARTELLA: EXAMINE + sync
   - EXAMINE <folder>  (read-only: il server NON marca nulla come letto)
   - Leggi UIDVALIDITY e UIDNEXT del server
   - Tre casi:

   3a. PRIMA VOLTA (folders.uidvalidity = NULL):
       - SEARCH UID 1:* -> tutti gli UID, paginato in chunk da 5000
       - Per ogni UID nel chunk:
           - FETCH (UID FLAGS BODY.PEEK[])  ← BODY.PEEK NON marca come letto
           - Canonicalizza l'.eml (rimuovi Received, normalizza CRLF, ordina headers)
           - content_hash = sha256(canonicalizzato)
           - INSERT OR IGNORE in messages (se nuovo: salva l'.eml ORIGINALE in blobs/)
           - INSERT in message_placements(message_id, folder_id, uid, uidvalidity, flags)
           - Estrai testo (subject, body plain, allegati) -> INSERT in messages_fts
           - COMMIT ogni 50 messaggi
       - UPDATE folders SET uidvalidity = server_uidvalidity, uidnext = server_uidnext

   3b. INCREMENTALE (uidvalidity invariato):
       - SEARCH UID <last_uidnext>:* -> solo i nuovi
       - Stesso ciclo di 3a ma solo per i nuovi UID
       - UPDATE folders SET uidnext = server_uidnext

   3c. UIDVALIDITY CAMBIATO (raro):
       - I vecchi UID locali sono carta straccia, MA i messaggi restano (collegati per content_hash)
       - SEARCH UID 1:* come in 3a
       - FETCH come 3a
       - INSERT OR IGNORE in messages: la maggior parte saranno deduplicati per hash
       - INSERT in message_placements con NUOVO uid e NUOVA uidvalidity
       - I vecchi message_placements per quella cartella restano (storici); GC in Fase 5

4. LOGOUT
   - UPDATE accounts SET last_sync_at = strftime('%s', 'now')
```

### 6.2 Tabella problemi noti / soluzioni

| Problema | Soluzione |
|---|---|
| Server marca le mail come "lette" durante il sync | `EXAMINE` invece di `SELECT`, `BODY.PEEK[]` invece di `BODY[]` |
| Connessione cade a metà cartella | Commit ogni 50 messaggi; riprende dall'`uidnext` salvato |
| Stessa email in più cartelle | Dedup via `content_hash`: 1 file su disco, N righe in `message_placements` |
| `Received:` diversi sugli stessi messaggi | Canonicalizzazione header rimuove i campi volatili prima dell'hash |
| Allegati > 100 MB | Limite di sicurezza nella Fase 1: log warning e skip; streaming arriva in Fase 5 |
| Cartelle con caratteri non-ASCII | Decodifica modified-UTF-7 con `imap_utf7` (libreria standalone o implementazione interna in `imap/mutf7.py`) |
| `SEARCH UID 1:*` lento su cartelle 100k+ | Paginazione in chunk da 5000 UID |
| Rate limiting del provider | Sleep configurabile fra batch, esposto come setting "Velocità limite" |
| Certificato self-signed (rari provider self-hosted) | Toggle nel wizard "Salta verifica certificato" (con warning prominente) |

### 6.3 Threading

`SyncService` gira in un `QThread` dedicato. La UI si abbona ai segnali Qt e aggiorna progress bar / contatori senza mai bloccare. Cancel cooperativo via flag `_should_stop` controllato fra un messaggio e l'altro.

**Sync di più account:** sequenziale (un account dopo l'altro nello stesso QThread). Parallelismo deferred a Fase 4.

---

## 7. Interfaccia utente

### 7.1 Finestra principale — layout 3 pannelli

```
┌─────────────────────────────────────────────────────────────────────────┐
│ MailStore Linux — Archivio: tiscali                            _ □ ✕    │
├─────────────────────────────────────────────────────────────────────────┤
│ File   Archivio   Account   Strumenti   Aiuto                          │
├─────────────────────────────────────────────────────────────────────────┤
│ [+ Account] [↻ Sincronizza tutto] [↻ Solo selezionato]  [🔍 Cerca…   ] │
├──────────────────┬──────────────────────────────┬──────────────────────┤
│ ALBERO            │ LISTA MESSAGGI                │ ANTEPRIMA            │
│                  │                              │                      │
│ ▾ 📁 tiscali     │ Da             Oggetto       │ Da: Mario Rossi      │
│   ▾ 📧 Personale │ ──────────────────────────── │ A: tu@tiscali.it     │
│     ▸ INBOX (12k)│ Mario Rossi    Riunione…  📎 │ Data: 5 apr 2026     │
│     ▸ Inviata    │ Newsletter     Promo…        │ Oggetto: Riunione    │
│     ▸ Cestino    │ ...                          │ ────────────────     │
│   ▸ 📧 Gmail     │                              │ [body html/text]     │
│   ▸ 📧 Libero    │                              │                      │
├──────────────────┴──────────────────────────────┴──────────────────────┤
│ Pronto · 47.382 messaggi · ultimo sync: 8 apr 2026 18:42 · 4.2 GB     │
└─────────────────────────────────────────────────────────────────────────┘
```

### 7.2 Pannello sinistro — albero archivio

- `QTreeView` con `QAbstractItemModel` custom (lazy expansion).
- Livelli: archivio → account (nome scelto + provider tra parentesi) → cartelle remote nidificate con contatore messaggi.
- Click → la lista al centro mostra i messaggi del nodo (cumulativi se padre).
- Right-click su account: "Sincronizza ora", "Modifica…", "Rimuovi account", "Esporta cartella…" (Fase 4).
- Right-click su archivio: "Aggiungi account…", "Crea nuovo archivio…", "Apri cartella su disco".

### 7.3 Pannello centrale — lista messaggi

- `QTableView` con modello custom che implementa `canFetchMore()` / `fetchMore()` per lazy loading (chunk da 200 righe).
- Colonne: Da, Oggetto, Data, Dimensione, indicatore allegati `📎`.
- Ordinabile per ogni colonna (default: data desc).
- Doppio click → finestra separata. Single click → preview a destra.
- Selezione multipla → status bar mostra "N selezionati, M MB totali".

### 7.4 Pannello destro — anteprima messaggio

- Headers strutturati in alto.
- Body:
  - Plain text → `QTextBrowser` monospace.
  - HTML → `QWebEngineView` con `QWebEngineSettings.AutoLoadImages` **disattivato**, `JavascriptEnabled` **disattivato**, `LocalContentCanAccessRemoteUrls` **disattivato**. Pulsante "Mostra immagini esterne" per forzare.
- Lista allegati: nome, dimensione, icona tipo. Click → "Apri" (estrae in `data/.tmp/` e lancia `xdg-open`) o "Salva come…".
- Sempre disponibile: "Mostra sorgente .eml".

### 7.5 Wizard "Aggiungi account"

3 step:

1. **Scegli provider**: griglia con preset (Tiscali, Libero, Virgilio, Alice/TIM, Outlook.com, Yahoo, Gmail con App Password, IMAP generico).
2. **Configura**: form pre-compilato, modificabile solo se "IMAP generico". Mostra `setup_notes_md` del provider scelto (istruzioni specifiche, es. "per Gmail genera prima una App Password — clicca qui per le istruzioni").
3. **Test connessione**: CONNECT + LOGIN + LIST + LOGOUT. Se ok → salva account in DB + cifra password in `credentials.enc`. Se errore → messaggio comprensibile in italiano (mai un Python traceback).

### 7.6 Provider preset (Fase 1)

| Provider | Server | Porta | SSL | Auth |
|---|---|---|---|---|
| Tiscali | `imap.tiscali.it` | 993 | sì | password |
| Libero | `imapmail.libero.it` | 993 | sì | password |
| Virgilio | `in.virgilio.it` | 993 | sì | password |
| Alice / TIM | `imap.alice.it` | 993 | sì | password |
| Outlook.com / Hotmail / Live | `outlook.office365.com` | 993 | sì | password |
| Yahoo Mail | `imap.mail.yahoo.com` | 993 | sì | App Password (2FA + generata) |
| Gmail | `imap.gmail.com` | 993 | sì | App Password (2FA + generata) |
| IMAP generico | (utente) | 993 | (utente) | password |

Aggiungere un provider in futuro = aggiungere una riga a `imap/providers.py` + un file `docs/providers/<id>.md`. Nessun codice da modificare.

### 7.7 Altri dialoghi

- **`UnlockDialog`**: campo master password + "Sblocca". 3 tentativi sbagliati → chiusura app. Primo lancio: variante "Imposta master password" con conferma e indicatore robustezza minima (almeno 8 caratteri).
- **`SyncProgressDialog`**: progress bar globale, label cartella corrente, lista live ultimi messaggi scaricati, "Annulla" e "In background".
- **`ChangeMasterPasswordDialog`**: vecchia + nuova + conferma.
- **`AboutDialog`**: versione, link a `GUIDA.md`, percorso `data/` corrente.

### 7.8 Stato persistente UI (`config.toml`)

```toml
[window]
width = 1280
height = 800
splitter_left = 280
splitter_right = 380

[ui]
language = "it"          # "it" | "en" | "auto"
theme = "auto"           # "auto" | "light" | "dark"
last_archive = "tiscali"
last_folder = "Personale/INBOX"

[archives]
[[archives.list]]
name = "tiscali"
path = "archives/tiscali"
```

### 7.9 Internazionalizzazione

- Tutte le stringhe wrapped in `self.tr("...")`.
- Estrazione: `pylupdate6 ui/**/*.py -ts ui/translations/it.ts`.
- Compilazione: `lrelease ui/translations/it.ts`.
- Default: italiano (rilevato da `LANG`/`LC_ALL`, fallback inglese).
- Tutte le `.qm` bundled nell'AppImage.

### 7.10 Scorciatoie tastiera

- `Ctrl+F` → focus barra ricerca
- `Ctrl+R` → sincronizza tutto
- `Ctrl+Shift+R` → sincronizza account selezionato
- `Frecce` lista messaggi → naviga preview
- `Invio` → apre messaggio in finestra separata
- `Ctrl+Q` → esci

---

## 8. Strategia di test

### 8.1 Livelli di test

| Livello | Cosa testa | Strumenti |
|---|---|---|
| **Unit** | Funzioni pure: canonicalizzazione, mutf7, hash, parsing email, derivazione chiave Argon2id, cifratura/decifratura | `pytest` |
| **Integrazione storage** | DB schema, migrazioni, query CRUD, BlobStore I/O | `pytest` con `tmp_path` |
| **Integrazione IMAP** | `ImapClient` contro un fake IMAP server in-memory | `pytest` + `tests/fakes/fake_imap.py` |
| **Sync end-to-end** | `SyncService` completo: fake IMAP -> DB+blob+FTS -> verifiche | `pytest`, no QThread (run sincrono nei test) |
| **Service** | `CredentialService` cifra/decifra/cambia password | `pytest` con `tmp_path` |
| **UI smoke** | I dialoghi si aprono, i widget si renderizzano | `pytest-qt` |
| **Boundaries** | Verifica che `ui/` non importi `imap/storage/search` direttamente | parsing AST custom |

### 8.2 Casi di test critici (must-have per Fase 1)

1. **Canonicalizzazione idempotente**: `canonicalize(canonicalize(x)) == canonicalize(x)`.
2. **Stessa email con `Received:` diversi → stesso hash**.
3. **Sync prima volta**: 100 messaggi dummy → 100 righe in `messages`, 100 in `message_placements`, 100 file in `blobs/`, 100 documenti in FTS.
4. **Sync incrementale dopo aggiunta di 10 messaggi** → 110 in `messages`, 110 in `message_placements`, 0 download dei vecchi.
5. **Cambio UIDVALIDITY** → re-fetch completo, dedup per hash riusa i messaggi esistenti, nuovi placement aggiunti.
6. **Sync interrotto a metà** (raise simulato dopo 25 di 100 messaggi): riprende dal punto giusto, conta finale = 100.
7. **Stesso messaggio in 2 cartelle**: 1 riga in `messages`, 1 file in `blobs/`, 2 righe in `message_placements`.
8. **CredentialService roundtrip**: set → unlock → get → cambia → unlock → get.
9. **Master password sbagliata**: `unlock(wrong)` → False, nessuna eccezione, nessun side effect.
10. **FTS5 ricerca accent-insensitive**: query "perche" trova "perché".
11. **Boundaries test**: `import_boundaries.py` parsing AST: nessun `from imap import …` o `from storage import …` in `ui/`.

### 8.3 Coverage target

- `imap/`, `storage/`, `search/`, `services/`: ≥ 85%
- `ui/`: solo smoke test (no target percentuale)
- Globale: ≥ 75%

### 8.4 CI

GitHub Actions (o equivalente) con matrice:
- `ubuntu-22.04` (Linux Mint 21.x base)
- `ubuntu-24.04` (Linux Mint 22.x base)

Job:
1. Lint (`ruff`, `black --check`)
2. Type check (`mypy --strict` su `imap/`, `storage/`, `search/`, `services/`)
3. Unit + integration test
4. Build AppImage (smoke: lancia `--version`)

---

## 9. Layout progetto, dipendenze, build

### 9.1 Struttura repository

```
mailstore-linux/
├── mailstore/
│   ├── __init__.py
│   ├── __main__.py             ← entry point: lancia QApplication
│   ├── app.py                  ← bootstrap: trova data/, crea services, mostra UnlockDialog
│   ├── imap/
│   │   ├── __init__.py
│   │   ├── client.py
│   │   ├── providers.py
│   │   ├── canonicalize.py
│   │   └── mutf7.py
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── database.py
│   │   ├── blob_store.py
│   │   ├── attachment_text.py
│   │   └── migrations/
│   │       └── 001_init.sql
│   ├── search/
│   │   ├── __init__.py
│   │   └── fts_index.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── archive_service.py
│   │   ├── sync_service.py
│   │   ├── search_service.py
│   │   └── credential_service.py
│   └── ui/
│       ├── __init__.py
│       ├── main_window.py
│       ├── widgets/
│       ├── dialogs/
│       ├── models/
│       └── translations/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── fakes/
│   │   └── fake_imap.py
│   ├── ui/
│   └── conftest.py
├── docs/
│   ├── superpowers/
│   │   └── specs/
│   │       └── 2026-04-08-mailstore-linux-phase1-design.md (questo file)
│   └── providers/
│       ├── tiscali.md
│       ├── libero.md
│       ├── virgilio.md
│       ├── gmail.md
│       ├── yahoo.md
│       └── …
├── packaging/
│   ├── appimage/
│   │   ├── build.sh
│   │   ├── AppRun
│   │   └── mailstore-linux.desktop
│   └── icons/
├── GUIDA.md                    ← guida utente in italiano (deliverable Fase 1)
├── README.md                   ← README sviluppatore in inglese
├── pyproject.toml
├── ruff.toml
├── mypy.ini
└── .github/workflows/ci.yml
```

### 9.2 Dipendenze Python

Tutte installate da PyPI tramite `pip install -e .` in dev e bundled nell'AppImage in produzione.

| Pacchetto | Versione | Scopo |
|---|---|---|
| `PyQt6` | ≥ 6.6 | GUI |
| `PyQt6-WebEngine` | ≥ 6.6 | Visualizzazione HTML email |
| `PyNaCl` | ≥ 1.5 | XChaCha20-Poly1305 |
| `argon2-cffi` | ≥ 23 | KDF master password |
| `pypdf` | ≥ 4.0 | Estrazione testo PDF |
| `python-docx` | ≥ 1.1 | Estrazione testo DOCX |
| `chardet` | ≥ 5.0 | Detection encoding email body |
| `tomli` / `tomllib` | stdlib (3.11+) | Lettura `config.toml` |

`imaplib`, `email`, `sqlite3`, `hashlib`, `os`, `pathlib` → libreria standard Python.

**Versione Python target**: 3.11+ (per `tomllib` stdlib e match-statement). L'AppImage bundle Python 3.12.

### 9.3 Build AppImage

Strumento: **`python-appimage`** (https://github.com/niess/python-appimage), che produce un AppImage contenente Python interpreter + le dipendenze + uno script entry point.

`packaging/appimage/build.sh` (sketch):
```bash
#!/usr/bin/env bash
set -euo pipefail

# 1. Crea venv pulito
python3.12 -m venv /tmp/mailstore-build
source /tmp/mailstore-build/bin/activate
pip install --upgrade pip wheel

# 2. Installa l'app + dipendenze
pip install /path/to/mailstore-linux

# 3. Genera AppImage con python-appimage
python-appimage build app \
  --python-version 3.12 \
  --name MailStoreLinux \
  --icon packaging/icons/mailstore.png \
  --linux-tag manylinux2014_x86_64 \
  packaging/appimage/

# 4. Output: MailStoreLinux-<version>-x86_64.AppImage
```

L'AppImage finale è ~120 MB (Python + Qt + WebEngine + dipendenze). Lancio: `./MailStoreLinux-1.0.0-x86_64.AppImage`. Cerca `data/` accanto a sé.

### 9.4 Distribuzione utente finale

Lo "ZIP utente" che l'utente scarica/copia su USB:

```
MailStoreLinux/
├── MailStoreLinux.AppImage     (rinominato senza versione per semplicità)
├── README.txt                  (3 righe in italiano: "doppio click per avviare")
├── GUIDA.md
└── data/                       (vuota al primo lancio, popolata dall'app)
```

---

## 10. Guida utente in italiano (`GUIDA.md`)

**Deliverable di prima classe** della Fase 1, scritta in parallelo al codice.

Struttura:

1. **Cos'è MailStore Linux** (3 paragrafi)
2. **Cosa serve** (Linux Mint 21+, ~200 MB liberi sul USB per l'app + spazio per archivio)
3. **Primo avvio** (con screenshot)
   - Doppio click sull'AppImage
   - Imposta master password
   - Crea il primo archivio
4. **Aggiungere un account**
   - Scegli il provider
   - Sezione dedicata per ogni provider preset:
     - **Tiscali**: cosa inserire, troubleshooting comune
     - **Libero**: idem
     - **Virgilio**: idem
     - **Gmail**: come abilitare la 2FA, come generare una App Password (con screenshot del flusso Google), cosa inserire nell'app
     - **Yahoo**: come generare una App Password
     - **Outlook.com**: cosa inserire
     - **Alice/TIM**: cosa inserire
     - **IMAP generico**: cosa chiedere al provider
5. **Prima archiviazione**
   - Premi "Sincronizza"
   - Cosa aspettarsi (può essere lungo)
   - Come capire a che punto è
6. **Cercare le email**
   - Sintassi base
   - Restringere a una cartella o account
7. **Sfogliare l'archivio**
   - Albero, lista, anteprima
   - Aprire e salvare allegati
8. **Backup**
   - "Copia la cartella `MailStoreLinux/`. Fine."
   - Suggerimenti su frequenza, destinazioni
9. **Cambiare la master password**
10. **FAQ / Problemi comuni**
    - "Ho dimenticato la master password"
    - "Tiscali rifiuta la connessione"
    - "Gmail dice 'password sbagliata' anche se è giusta" → 9 volte su 10 serve App Password
    - "La chiavetta è piena"
    - "L'app non si avvia su un altro PC"
11. **Glossario** (IMAP, UIDVALIDITY, App Password, AppImage, ecc.)

---

## 11. Domande aperte / decisioni rimandate

Decisioni non bloccanti per partire ma da prendere prima di rilasciare la Fase 1:

| # | Domanda | Default tentativo | Quando decidere |
|---|---|---|---|
| Q1 | Filesystem della chiavetta USB di riferimento: ext4 o exFAT? | ext4 | Prima del primo build di test |
| Q2 | Limite di robustezza minima master password? | 8 caratteri (minimo), nessun requisito di complessità | Durante implementazione UnlockDialog |
| Q3 | Come gestire `data/.tmp/` quando l'app è chiusa scorrettamente? | Pulizia all'avvio successivo | Durante implementazione bootstrap |
| Q4 | Tema light/dark auto-rilevato da Cinnamon o forzato da config? | Auto, override in config | Durante implementazione main_window |
| Q5 | Gestione certificato self-signed (toggle "salta verifica")? | Toggle nascosto in modalità avanzata IMAP generico | Durante implementazione AccountWizard |
| Q6 | Logo e icona dell'app | Placeholder testuale per Fase 1, icona reale prima del rilascio | Prima del primo build di rilascio |
| Q7 | Strategia versioning (semver? data?) | semver (1.0.0 = prima Fase 1 stabile) | Prima del primo tag |

---

## 12. Criteri di accettazione Fase 1

La Fase 1 è considerata completa quando **tutte** queste condizioni sono vere:

- [ ] L'AppImage si lancia da una chiavetta USB su Linux Mint 21+ vergine senza errori.
- [ ] L'utente può impostare una master password al primo lancio.
- [ ] L'utente può creare un archivio.
- [ ] L'utente può aggiungere un account Tiscali e un account Gmail (con App Password) e un account Libero.
- [ ] L'utente può sincronizzare tutti gli account e vedere le email apparire nell'albero.
- [ ] La sincronizzazione **non** marca le email come lette sul server (verificato manualmente confrontando con webmail).
- [ ] L'utente può cercare con FTS5 e ottenere risultati pertinenti.
- [ ] L'utente può aprire un'email, vedere il body, scaricare gli allegati.
- [ ] Spostando la cartella `MailStoreLinux/` su un'altra macchina Linux Mint, l'app continua a funzionare con tutti i dati intatti.
- [ ] La master password è richiesta ad ogni avvio.
- [ ] `GUIDA.md` copre tutti i provider preset con screenshot.
- [ ] Tutti i test critici della sezione 8.2 passano.
- [ ] Coverage globale ≥ 75%, moduli core ≥ 85%.
- [ ] Nessun import vietato attraverso i confini moduli (test boundaries).
- [ ] CI verde su Ubuntu 22.04 e 24.04.

---

**Fine spec Fase 1.**
