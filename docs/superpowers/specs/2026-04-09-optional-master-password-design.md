# Design: Master password opzionale

**Data:** 2026-04-09  
**Stato:** approvato

## Obiettivo

Rimuovere l'obbligo della master password all'avvio. Di default le credenziali degli account sono salvate in chiaro. L'utente può attivare la master password dalle impostazioni se desidera cifrare le credenziali.

## Architettura: dual-mode CredentialService

Il `CredentialService` gestisce due modalità mutualmente esclusive:

| Modalità | File | Vault stato | Prompt avvio |
|----------|------|-------------|--------------|
| **Plaintext** | `credentials.json` | sempre unlocked | nessuno |
| **Encrypted** | `credentials.enc` | locked fino a unlock | `UnlockDialog` |

### Rilevamento modalità

All'inizializzazione il service rileva quale file esiste:

1. Esiste `credentials.enc` → modalità encrypted (backward-compatible)
2. Esiste solo `credentials.json` oppure nessun file → modalità plaintext
3. Se entrambi esistono → encrypted ha priorità

Nuova proprietà: `is_encrypted -> bool`.

### Formato credentials.json

```json
{
  "version": 1,
  "credentials": [
    {"account_id": 1, "username": "user@tiscali.it", "password": "secret123"},
    ...
  ]
}
```

Stesso schema del payload decifrato di `credentials.enc`, scritto in chiaro con atomic write (`.tmp` + `os.replace`).

### API CredentialService — modifiche

| Metodo | Oggi | Nuovo |
|--------|------|-------|
| `__init__(path)` | riceve path a `.enc` | riceve **directory** (data_dir), gestisce entrambi i file |
| `is_encrypted` | — | **nuovo**: `bool`, True se vault cifrato |
| `load()` | — | **nuovo**: carica `credentials.json` in memoria (modo plaintext) |
| `exists()` | True se `.enc` esiste | True se `.enc` o `.json` esiste |
| `is_unlocked()` | True se key derivata | True se encrypted+unlocked, oppure sempre True in plaintext |
| `unlock(pw)` | decifra `.enc` | invariato (solo modo encrypted) |
| `lock()` | azzera key+creds | invariato (solo modo encrypted) |
| `get_password(id)` | richiede unlock | funziona sempre in plaintext, richiede unlock in encrypted |
| `set_password(id, user, pw)` | richiede unlock | funziona sempre in plaintext (salva JSON), richiede unlock in encrypted |
| `remove_password(id)` | richiede unlock | funziona sempre in plaintext, richiede unlock in encrypted |
| `set_master_password(pw)` | crea vault da zero | **ridefinito**: migra plaintext→encrypted. Legge JSON, cifra, scrive `.enc`, cancella `.json` |
| `remove_master_password(pw)` | — | **nuovo**: verifica pw, decifra, scrive `.json`, cancella `.enc` |
| `change_master_password(old, new)` | invariato | invariato (solo modo encrypted) |

### Salvataggio plaintext

In modalità plaintext, `_save()` scrive `credentials.json` con atomic write (`write .tmp` + `os.replace` + `fsync`), stesso pattern del vault cifrato.

## Flusso di avvio (app.py)

```
start
  │
  ├─ credentials.enc esiste?
  │    ├─ sì → mostra UnlockDialog → se rifiutato: esci
  │    └─ no → credential_service.load()  (carica JSON o inizializza vuoto)
  │
  └─ mostra MainWindow
```

L'`UnlockDialog` perde la variante "primo avvio" (imposta master password). Mostra solo il campo password + sblocca.

## UI impostazioni (AdminToolsPage)

La sezione "Sicurezza" cambia in base alla modalità:

### Modo plaintext (nessuna master password attiva)

- Bottone: **"Attiva master password"**
- Click → dialogo con due campi (nuova password + conferma, min 8 caratteri)
- Conferma → `credential_service.set_master_password(pw)` → migrazione JSON→ENC
- Messaggio di conferma

### Modo encrypted (master password attiva)

- Bottone: **"Cambia master password"** (come oggi, usa `ChangeMasterDialog`)
- Bottone: **"Rimuovi master password"**
- Click "Rimuovi" → dialogo di conferma con campo password attuale
- Conferma → `credential_service.remove_master_password(pw)` → migrazione ENC→JSON
- Messaggio di conferma

## Backward compatibility

- Utenti esistenti con `credentials.enc` → tutto funziona come prima (UnlockDialog all'avvio)
- Nuove installazioni → nessun prompt, plaintext di default

## File coinvolti

| File | Modifica |
|------|----------|
| `mailstore/services/credential_service.py` | Dual-mode, `load()`, `remove_master_password()`, refactor `__init__` per accettare directory |
| `mailstore/app.py` | Condizionale su `is_encrypted` per UnlockDialog |
| `mailstore/ui/dialogs/unlock_dialog.py` | Rimuovere variante "primo avvio" |
| `mailstore/ui/pages/admin_tools_page.py` | Sezione sicurezza dinamica (attiva/cambia/rimuovi) |
| `mailstore/ui/dialogs/change_master_dialog.py` | Invariato |
| Nuovo: `mailstore/ui/dialogs/set_master_dialog.py` | Dialogo "Attiva master password" (2 campi + conferma) |
| Nuovo: `mailstore/ui/dialogs/remove_master_dialog.py` | Dialogo "Rimuovi master password" (1 campo pw + conferma) |
| `tests/unit/test_credential_service.py` | Test per entrambe le modalità e migrazioni |
| `tests/ui/test_unlock_dialog.py` | Aggiornare per nuova logica |
| `README.md` | Aggiornare descrizione |
| `packaging/distribution/README.txt` | Rimuovere passo "imposta master password" |

## Testing

- **Unit**: CredentialService plaintext CRUD, migrazione plaintext→encrypted, migrazione encrypted→plaintext, backward compat con vault esistente
- **UI**: avvio senza prompt in modo plaintext, UnlockDialog solo con vault cifrato, bottoni impostazioni dinamici
