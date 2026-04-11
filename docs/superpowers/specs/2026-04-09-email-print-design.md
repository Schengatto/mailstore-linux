# Stampa Email dall'Anteprima

**Data**: 2026-04-09
**Stato**: Approvato

## Obiettivo

Permettere all'utente di stampare il contenuto di un'email dall'anteprima, aprendo la finestra di dialogo di stampa nativa del sistema operativo.

## Requisiti

1. L'utente può stampare l'email visualizzata nel `MessagePreview`
2. La stampa apre la finestra di dialogo nativa del SO (scelta stampante, copie, ecc.)
3. L'azione di stampa è disponibile tramite:
   - Pulsante "Stampa" nella toolbar del `MessagePreview`
   - Voce "Stampa" nel menu File della `MainWindow`
   - Scorciatoia `Ctrl+P`
4. Tutte le azioni di stampa sono abilitate solo quando un'email è selezionata/visualizzata

## Design

### MessagePreview — logica di stampa

`MessagePreview` espone un metodo pubblico `print_message()`:

1. Se nessun messaggio è caricato, non fa nulla
2. Crea un `QPrinter(QPrinter.PrinterMode.HighResolution)`
3. Apre `QPrintDialog(printer, self)`
4. Se l'utente conferma (`dialog.exec() == QDialog.DialogCode.Accepted`):
   - **Email HTML** (QWebEngineView visibile): `self._html_view.page().print(printer, callback)` — API asincrona
   - **Email testo** (QTextBrowser visibile): `self._text_view.print_(printer)` — API sincrona

Un segnale `print_available_changed(bool)` viene emesso quando cambia lo stato (email caricata/rimossa).

### Pulsante nel MessagePreview

Una toolbar sopra l'area di anteprima con un `QPushButton` icona stampante + testo "Stampa". Disabilitato quando nessuna email è selezionata. Collegato a `print_message()`.

### Menu File > Stampa

In `MainWindow`, aggiunta di una `QAction("Stampa", shortcut="Ctrl+P")` nel menu File. L'azione è abilitata solo quando la pagina attiva contiene un `MessagePreview` con un messaggio caricato. La `QAction` si collega a `print_message()` del preview attivo.

### Flusso di abilitazione

```
MessagePreview.show_message() → emette print_available_changed(True)
MessagePreview.clear()         → emette print_available_changed(False)
Cambio pagina nel navigator    → MainWindow verifica se la pagina ha un preview con messaggio
```

### Cosa non cambia

- Nessuna esportazione PDF separata
- Nessuna formattazione speciale per la stampa (si stampa ciò che si vede)
- Nessun header aggiuntivo sulla stampa (mittente, oggetto, ecc. sono già nell'anteprima)

## File coinvolti

| File | Modifica |
|------|----------|
| `mailstore/ui/widgets/message_preview.py` | Aggiunta `print_message()`, segnale `print_available_changed`, pulsante toolbar |
| `mailstore/ui/main_window.py` | Aggiunta azione "Stampa" nel menu File con `Ctrl+P`, logica abilitazione |

## Approccio scelto

Approccio A — Stampa diretta dal widget. La logica di stampa vive in `MessagePreview` che già possiede il contenuto renderizzato. Le pagine e il menu si limitano a chiamare `preview.print_message()`.
