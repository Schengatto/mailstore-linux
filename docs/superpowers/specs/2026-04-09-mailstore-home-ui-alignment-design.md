# MailStore Home UI Alignment — Design

**Date:** 2026-04-09
**Status:** Draft (pending user review)
**Scope:** Full architectural refactor of the Qt UI to match MailStore Home v10 layout
**Out of scope:** New functional features (Export, Backup, Password Protection of archive,
OAuth flows); pixel-perfect theming; real provider icon assets (placeholders for first cut).

## Context

The current MailStore Linux UI is a `QMainWindow` with a fixed three-pane splitter
(folder tree | message list | preview), a full menubar (File/Archivio/Account/Strumenti/Aiuto)
and a top toolbar with sync buttons and a search field. See
[mailstore/ui/main_window.py](../../../mailstore/ui/main_window.py).

The reference product, MailStore Home v10, uses a fundamentally different shell:

- **No visible menubar.** All navigation lives in a left-side navigator panel.
- The navigator is a single continuous tree that mixes action entries
  (Start Page, Search E-mail, Archive E-mail, Administrative Tools, About) with a
  data subtree ("My Archive" → accounts → folders).
- The main area on the right is a **router**: its contents change entirely based on
  the navigator selection. The three-pane mailbox view is just *one* of the pages,
  shown when a folder under "My Archive" is selected.
- The account creation flow is a provider-tile page launching per-provider branded
  dialogs (e.g. "Archive Gmail" with a colored header).

## Goals

1. Visually and structurally align MailStore Linux with MailStore Home v10.
2. Preserve all currently-working functionality (archive, IMAP sync, search, master
   password, account add/remove).
3. Decompose the monolithic main window into focused, independently testable page
   widgets.
4. Hide navigator entries for features we do not implement (Export, Backup, Password
   Protection of archive), rather than showing "coming soon" stubs.

## Non-goals

- Implementing Export, Backup, or archive-level Password Protection features.
- Pixel-perfect visual match (fonts, spacing, exact colors).
- Real branded provider icons (placeholders acceptable initially; tracked as deferred
  task).
- OAuth / Authorize flows for Gmail/Outlook (IMAP + app password only, as today).
- Internationalization beyond current Italian labels (`self.tr(...)` preserved).

## User decisions captured

| Topic | Decision |
|---|---|
| Alignment scope | Complete alignment (full refactor) |
| Feature gap handling | Hide navigator entries for unimplemented features |
| Menubar | Minimal: `File → Esci (Ctrl+Q)` and `Aiuto → Informazioni` |
| Archive flow | Provider tile page + branded per-provider dialog |
| Start Page | Faithful to MailStore Home: Quick Access column + Dashboard column |
| Navigator architecture | Approach 1: single unified `QTreeView` |

## Architecture

```
MainWindow (QMainWindow)
├── menubar (minimal): File(Esci) | Aiuto(Informazioni)
├── statusbar
└── centralWidget: QSplitter(Horizontal)
    ├── NavigatorWidget  [initial width ~240px]
    │   ├── QLineEdit "Cerca nell'archivio"
    │   ├── QToolButton tab "Archivio" | "Cerca" (exclusive)
    │   └── NavigatorTreeView (QTreeView, unified model)
    │       ├── [icon] Start Page                 → page "start"
    │       ├── [icon] Il mio archivio (expandable) → page "browser"
    │       │   └── account → folders (live from DB)
    │       ├── [icon] Cerca email                 → page "search"
    │       ├── [icon] Archivia email              → page "archive_email"
    │       ├── [icon] Strumenti amministrativi    → page "admin"
    │       └── [icon] Informazioni                → page "about"
    │
    └── QStackedWidget  [stretch=1]
        ├── StartPage
        ├── ArchiveBrowserPage   (3-pane: folders | list | preview)
        ├── SearchPage
        ├── ArchiveEmailPage     (provider tiles + configured profiles)
        ├── AdminToolsPage
        └── AboutPage
```

**Navigation contract.** `NavigatorWidget` emits a single signal
`navigation_requested(page_id: str, context: dict)` where `context` is empty for
action entries and carries `{account_id, folder_id}` when a folder under
"Il mio archivio" is selected. The shell's dispatcher handles the signal:
calls `stack.setCurrentWidget(...)` and, for `"browser"`, also calls
`page.show_folder(account_id, folder_id)`.

**Isolation principle.** Every page is a standalone `QWidget` that receives, via
its constructor, only the services it actually needs (explicit injection:
`Archive`, `ArchiveService`, `CredentialService`, `SearchService`). Pages do not
know about the shell or about each other. The shell orchestrates all cross-page
interactions.

**Quick search shortcut.** Pressing Enter in the navigator search box emits
`navigation_requested("search", {"query": text})`. `SearchPage` reads the
context, populates its main search field, and runs the query.

## Components

### Navigator (`mailstore/ui/navigator/`)

- `navigator_model.py` — `NavigatorModel(QStandardItemModel)` with custom roles:
  - `ROLE_KIND` values: `"page"`, `"archive_root"`, `"account"`, `"folder"`
  - `ROLE_PAGE` values: `"start"`, `"browser"`, `"search"`, `"archive_email"`, `"admin"`, `"about"`
  - `ROLE_ACCOUNT_ID`, `ROLE_FOLDER_ID`
- `navigator_widget.py` — `NavigatorWidget(QWidget)` composes the search box,
  the tabs, and a `NavigatorTreeView(QTreeView)`. Public API:
  - `populate(archive: Archive)` — rebuild the whole model
  - `refresh_archive_subtree()` — rebuild only the "Il mio archivio" subtree,
    preserving current selection when possible
  - Signal `navigation_requested(str, dict)`

The `_add_folders` logic currently in
[mailstore/ui/widgets/archive_tree.py](../../../mailstore/ui/widgets/archive_tree.py)
is extracted into a pure helper `build_account_subtree(parent_item, archive, account_id)`
reusable by both the new navigator and the in-page `FolderTreeView`.

### Pages (`mailstore/ui/pages/`)

| Page | File | Responsibility |
|---|---|---|
| `StartPage` | `start_page.py` | Two-column layout. Left `QGroupBox "Accesso rapido"` with 4 large `QToolButton` (96×96, icon+label below): Archivia email, Cerca email, Strumenti, Informazioni. Right `QGroupBox "Dashboard"` with `QFormLayout` (Versione, Archivio, Path, N account, N messaggi, Spazio su disco) and a link list (GUIDA.md, README.md). Emits `navigate_to(page_id)` on card click; shell catches and forwards to navigator selection. |
| `ArchiveBrowserPage` | `archive_browser_page.py` | Houses the existing three-pane splitter (folder tree, message list, preview), extracted from the current `main_window._build_central`. Public `show_folder(account_id, folder_id)` drives the internal folder tree selection. |
| `SearchPage` | `search_page.py` | Structured form matching MailStore Home Search: `QGroupBox "Ricerca"` (query + 5 scope checkboxes), `QGroupBox "Generale"` (Folder, From, To/Cc, Date), `QGroupBox "Avanzate"` (with/without attachments, Size, Priority). Unsupported-feature checkboxes are disabled with tooltip. Results in a `QTableView` below, paired with a `MessagePreview` via inner splitter. Buttons: "Nuova query", "Cerca". |
| `ArchiveEmailPage` | `archive_email_page.py` | Top `QGroupBox "Aggiungi nuovo archivio email"` with `QGridLayout` of provider cards (from `mailstore.imap.providers.PROVIDERS`). Each card is a `QToolButton` (160×120, icon + name). Click opens `BrandedAccountWizard(provider)`. Middle: toolbar row with `[Sincronizza tutti gli account]` button (replaces current toolbar "Sincronizza tutto"). Bottom `QGroupBox "Profili configurati"` with `QTableView` columns (Nome, Email, Server, Ultima sincro, Stato) and per-row buttons "Sincronizza ora" (replaces current toolbar "Solo selezionato"), "Rimuovi". |
| `AdminToolsPage` | `admin_tools_page.py` | Sections (`QGroupBox`): **Archivio** (path, dimensione, N messaggi, N blob) · **Indice ricerca** (FTS status + "Ricostruisci indice") · **Manutenzione** ("Verifica integrità DB" via `PRAGMA integrity_check`, "Compatta archivio" via `VACUUM`) · **Sicurezza** ("Cambia master password" → existing `ChangeMasterDialog`). A bottom `QTextEdit` acts as operation log. |
| `AboutPage` | `about_page.py` | Replaces the existing `AboutDialog`. Logo, version, paths, credits, license, links. |

### Widgets (`mailstore/ui/widgets/`)

- `folder_tree.py` — renamed from `archive_tree.py`. Same logic, new name reflects
  role as the inner tree of `ArchiveBrowserPage` rather than the app-wide navigator.
- `message_list.py` — unchanged.
- `message_preview.py` — unchanged.
- `provider_card.py` — new. `QToolButton` subclass with standardized size, icon
  loading from `mailstore/ui/assets/providers/<provider_id>.png` (falls back to a
  `QStyle.StandardPixmap` placeholder when missing), and `clicked(Provider)`
  signal.

### Branded wizard (`mailstore/ui/dialogs/branded_account_wizard.py`)

Replaces the current `account_wizard.py`. Concretely:

```
BrandedAccountWizard(QDialog)
├── _header: HeaderWidget
│     background color (provider.brand_color, fallback #2C5282)
│     QLabel icon 48×48 + QLabel title 16pt bold ("Archivia Gmail")
├── _body: QStackedWidget
│     page_basic:    QFormLayout (Nome, Host [readonly if preset], Porta,
│                     Email, Password) + provider notes
│     page_advanced: QGroupBox "Filter" (unread-only checkbox,
│                     "Only older than" date — inert for now),
│                     QGroupBox "Connection" (Timeout seconds)
└── _buttons: [< Impostazioni avanzate] [Annulla] [Salva]
```

The wizard is constructed with the provider already chosen (`BrandedAccountWizard(provider, archive, credential_service, parent)`),
because provider selection happens on the `ArchiveEmailPage` tile grid. On "Salva"
the flow is identical to the current `_TestPage._on_test`: synchronous IMAP
CONNECT/LOGIN/LIST/LOGOUT, then `db.insert_account` + `credential_service.set_password`,
then `accept()`.

A new optional field `Provider.brand_color: str | None` is added to
`mailstore/imap/providers.py`. Missing values default to `#2C5282`.

### Shell (`mailstore/ui/main_window.py`, rewritten)

- Builds minimal menubar + statusbar + splitter(navigator, stack)
- Instantiates all pages once at boot and inserts them into the stack
- Owns the navigation dispatcher (maps `page_id` → stack index)
- Owns `refresh()` that is called after account add/remove/sync to rebuild the
  navigator archive subtree

## Data flow

### Boot
1. `MainWindow.__init__` receives `data_dir`, `ArchiveService`, `CredentialService`
2. Opens/creates default archive via existing logic
3. Instantiates pages, inserts into stack
4. `navigator.populate(archive)`
5. Selects "Start Page" by default

### User clicks a navigator entry
1. `NavigatorWidget._on_current_changed` reads `ROLE_KIND` + `ROLE_PAGE` + IDs
2. Emits `navigation_requested(page_id, context)`
3. Shell dispatcher: `stack.setCurrentWidget(self._pages[page_id])`
4. If `page_id == "browser"` and context has IDs: `page.show_folder(**context)`

### User adds an account from the tile grid
1. `ArchiveEmailPage` provider card clicked → `BrandedAccountWizard(provider).exec()`
2. On accept: wizard has already written to DB + credential service
3. `ArchiveEmailPage` emits `accounts_changed`
4. Shell catches and calls `navigator.refresh_archive_subtree()` +
   `archive_email_page.refresh_profiles_table()`

### User syncs accounts
- "Sincronizza tutti gli account" button on `ArchiveEmailPage` triggers the
  existing `SyncProgressDialog` with `account_ids=None`.
- "Sincronizza ora" row button on `ArchiveEmailPage.profiles_table` triggers
  `SyncProgressDialog` with `account_ids=[aid]`.
- The navigator can also offer a context menu on account/folder entries with
  "Sincronizza questo account" for ergonomics (deferred; not required for first
  cut).
- After the dialog closes, shell refreshes the navigator archive subtree and
  the browser page's inner folder tree.

### User runs a quick search from the navigator search box
1. Enter pressed in `NavigatorWidget._search_box`
2. Emits `navigation_requested("search", {"query": text})`
3. Shell switches stack to `SearchPage`
4. Dispatcher also calls `search_page.run_query(text)` which populates the form
   and triggers the search

## Error handling

- **Navigator refresh resilience.** If `archive.db.list_accounts()` or `list_folders()`
  raises, the navigator shows a single red error child under "Il mio archivio"
  with the exception message. Other navigator entries remain fully functional.
- **Per-page isolation.** Each page catches its own exceptions and surfaces them
  in-place:
  - `SearchPage`: error `QLabel` below the form
  - `AdminToolsPage`: appends to bottom `QTextEdit` log
  - `ArchiveEmailPage`: `QMessageBox.warning` for account table actions
- **Idempotent navigation.** Selecting the currently-active page is a no-op
  (no flicker, no reload).
- **Wizard failure.** IMAP errors during "Salva" display in a status label inside
  the wizard body; the dialog stays open so the user can correct fields.

## Testing strategy

All tests use `pytest-qt` where Qt widgets are involved. Follows the existing
test organization under `tests/unit/` and `tests/integration/`.

1. **`tests/unit/ui/test_navigator_model.py`** — populate `NavigatorModel` with
   a fake archive (2 accounts, 3 folders each), assert tree shape and role values;
   trigger `_on_current_changed` and assert `navigation_requested` payloads.
2. **`tests/integration/test_main_window_shell.py`** — boot `MainWindow` with a
   real `Archive` on a temp directory; click each navigator entry; assert
   `stack.currentWidget()` matches expectations; assert no exceptions.
3. **`tests/unit/ui/test_branded_wizard.py`** — construct `BrandedAccountWizard`
   with a fake provider, mock `ImapClient`, drive the "Salva" button; verify DB
   and credential-service writes happen exactly once.
4. **`tests/unit/ui/test_pages_smoke.py`** — for each page, instantiate with fake
   services and call `.show()` + process events; assert no exceptions raised.
5. **Existing tests update.** Any test referencing `main_window._build_central`,
   `AccountWizard`, `ArchiveTreeView`, or `AboutDialog` must be updated. Expected
   touched files (non-exhaustive): `tests/integration/test_main_window.py`,
   tests that import the removed modules.

Not tested: pixel-perfect rendering, colors, hover states, focus styles. Only
behavior and widget structure.

## Migration / file plan

### New files
- `mailstore/ui/navigator/__init__.py`
- `mailstore/ui/navigator/navigator_model.py`
- `mailstore/ui/navigator/navigator_widget.py`
- `mailstore/ui/pages/__init__.py`
- `mailstore/ui/pages/start_page.py`
- `mailstore/ui/pages/archive_browser_page.py`
- `mailstore/ui/pages/search_page.py`
- `mailstore/ui/pages/archive_email_page.py`
- `mailstore/ui/pages/admin_tools_page.py`
- `mailstore/ui/pages/about_page.py`
- `mailstore/ui/widgets/provider_card.py`
- `mailstore/ui/dialogs/branded_account_wizard.py`
- `mailstore/ui/assets/providers/.gitkeep` (real icons deferred)

### Renamed files
- `mailstore/ui/widgets/archive_tree.py` → `mailstore/ui/widgets/folder_tree.py`
  (class `ArchiveTreeView` → `FolderTreeView`)

### Rewritten files
- `mailstore/ui/main_window.py` — shell only, no embedded 3-pane logic

### Removed files
- `mailstore/ui/dialogs/account_wizard.py` (replaced by `branded_account_wizard.py`)
- `mailstore/ui/dialogs/about_dialog.py` (replaced by `AboutPage`)

### Touched files (non-UI)
- `mailstore/imap/providers.py` — add optional `brand_color: str | None = None`
  field to `Provider`

## Deferred items (explicit TODO, not part of this refactor)

- Real provider icons under `mailstore/ui/assets/providers/`. First cut uses
  `QStyle.StandardPixmap` placeholders; replacing them is a pure asset task.
- OAuth "Authorize" button inside `BrandedAccountWizard` for Gmail/Outlook
  (currently IMAP + app password only).
- Full implementation of "with attachments" / "priority" search scopes in
  `SearchPage` (checkboxes rendered disabled with tooltip "non ancora supportato").
- Export, Backup, archive-level Password Protection pages — entries hidden from
  navigator until the features exist.

## Open questions

None at draft time. All architectural decisions were captured during brainstorming.
