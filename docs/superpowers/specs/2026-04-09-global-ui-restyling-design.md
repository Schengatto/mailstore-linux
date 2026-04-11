# MailStore Linux — Global UI Restyling Design

**Date:** 2026-04-09
**Status:** Approved

## Goal

Restyle the entire MailStore Linux UI from its current bare/unstyled state to a compact, professional desktop application look — with dual theme support (light + dark) and real provider logos.

## Design Decisions

| Decision | Choice |
|----------|--------|
| Scope | Global (all pages, sidebar, dialogs, widgets) |
| Visual style | Compact/professional (dense, clean, desktop-native feel) |
| Themes | Light + Dark with user toggle, preference persisted in DB |
| Provider icons | Real logos (PNG/SVG in `assets/providers/`) |
| Table action buttons | Icon + text |
| Architecture | Centralized QSS files (`light.qss`, `dark.qss`) + QPalette |

## Architecture

### Theme System

- Two QSS files: `mailstore/ui/themes/light.qss` and `mailstore/ui/themes/dark.qss`
- A `ThemeManager` class in `mailstore/ui/theme_manager.py` that:
  - Loads and applies QSS to QApplication
  - Sets QPalette for proper system integration
  - Persists theme preference (via settings in DB or a simple config file)
  - Exposes a `toggle_theme()` method and `theme_changed` signal
- Theme toggle accessible from Help menu and/or a small icon in the status bar
- Default theme: follows system preference if detectable, otherwise dark

### QSS Scope

The QSS files style all standard Qt widgets globally:

- **QMainWindow, QWidget** — background colors, base font
- **QTreeView** (navigator sidebar) — item padding, hover/selected states, indentation
- **QTableWidget, QTableView** (profiles table, message list) — header style, row hover, alternating rows
- **QPushButton** — default, primary, danger variants via `QPushButton[cssClass="primary"]` etc.
- **QToolButton** (provider cards) — card-like appearance with border, hover, padding
- **QGroupBox** — section title styling (uppercase, colored, compact)
- **QLineEdit** — search box and form inputs
- **QMenuBar, QMenu** — menu styling matching theme
- **QStatusBar** — compact status bar
- **QDialog** — dialog backgrounds and spacing
- **QTabWidget** (if used) — tab styling
- **QProgressBar** — sync progress styling
- **QScrollBar** — thin, themed scrollbars

### Color Palette

**Dark theme:**
- Background: `#1a1a2e` (window), `#1e1e32` (sidebar), `#22223a` (content), `#2a2a3e` (cards/inputs)
- Text: `#e0e0e0` (primary), `#bbb` (secondary), `#888` (muted)
- Accent: `#3a6bc5` (primary blue), `#4a7bd5` (hover)
- Borders: `#333` (primary), `#3a3a50` (cards)
- Danger: `#e74c3c`
- Success: `#28c840`

**Light theme:**
- Background: `#f5f5f5` (window), `#eaeaea` (sidebar), `#ffffff` (content/cards)
- Text: `#333` (primary), `#444` (secondary), `#666`/`#888` (muted)
- Accent: `#3a6bc5` (same blue)
- Borders: `#ccc` (primary), `#ddd` (cards)
- Danger: `#c0392b`
- Success: `#28c840`

### Provider Icons

- Location: `mailstore/ui/assets/providers/{provider_id}.png` (64x64 or 128x128)
- Source: download real logos for each provider (Tiscali, Libero, Virgilio, Alice/TIM, Outlook, Yahoo, Gmail)
- Generic IMAP: a styled "+" or envelope icon
- `ProviderCard` already loads from this path; just needs assets populated
- Each provider in `providers.py` already has a `brand_color` field (currently unused) — populate it for card border/accent on hover

## Component Changes

### 1. MainWindow (`main_window.py`)

- Apply theme on startup via `ThemeManager`
- Add theme toggle to Help menu ("Cambia tema") or status bar icon
- Remove any inline `setStyleSheet()` calls — let QSS handle it

### 2. NavigatorWidget (`navigator_widget.py`)

- No code changes needed if QSS handles styling
- Search box styled via QSS (`QLineEdit` in navigator)

### 3. ArchiveEmailPage (`archive_email_page.py`)

- `QGroupBox` titles styled via QSS (uppercase, accent color, compact)
- Provider cards get hover effect from QSS on `QToolButton`
- Table action buttons: add icons to "Sincronizza ora" and "Rimuovi" buttons using `setIcon()` with `QStyle.StandardPixmap` or custom icons
- Format `last_sync_at` as human-readable date instead of raw timestamp

### 4. ProviderCard (`provider_card.py`)

- Increase card size slightly for visual balance
- Use `brand_color` from provider for a subtle accent (left border or hover tint)
- Card styling (border, border-radius, hover) handled by QSS

### 5. StartPage (`start_page.py`)

- Quick access tiles styled as cards via QSS
- Dashboard info panel styled as a grouped section

### 6. SearchPage (`search_page.py`)

- Remove inline `"color: red;"` stylesheet — use QSS class
- Form inputs and buttons styled consistently via QSS

### 7. AdminToolsPage (`admin_tools_page.py`)

- Section groupboxes styled via QSS
- Buttons get consistent styling

### 8. AboutPage (`about_page.py`)

- Minimal changes — styled by global QSS

### 9. Dialogs

- **BrandedAccountWizard**: keep brand color header, remove inline stylesheets that conflict with QSS
- **UnlockDialog**: remove inline font-size stylesheet, let QSS handle
- **SyncProgressDialog**: progress bar styled via QSS
- **ChangeMasterDialog**: styled by global QSS

### 10. Widgets

- **FolderTreeView**: tree indentation, hover, selected — all QSS
- **MessageListView**: table header, row hover, alternating rows — QSS
- **MessagePreview**: headers section uses inline style for `#f4f4f4` background — remove and use QSS class or let theme handle

## New Files

| File | Purpose |
|------|---------|
| `mailstore/ui/themes/light.qss` | Light theme stylesheet |
| `mailstore/ui/themes/dark.qss` | Dark theme stylesheet |
| `mailstore/ui/theme_manager.py` | Theme loading, applying, toggling, persistence |
| `mailstore/ui/assets/providers/*.png` | Real provider logo images (8 files) |

## Modified Files

| File | Changes |
|------|---------|
| `mailstore/ui/main_window.py` | Initialize ThemeManager, add theme toggle menu item |
| `mailstore/ui/pages/archive_email_page.py` | Add icons to action buttons, format dates |
| `mailstore/ui/widgets/provider_card.py` | Use brand_color accent, adjust sizing |
| `mailstore/imap/providers.py` | Populate `brand_color` for all providers |
| `mailstore/ui/pages/search_page.py` | Remove inline stylesheet |
| `mailstore/ui/widgets/message_preview.py` | Remove inline stylesheet |
| `mailstore/ui/dialogs/branded_account_wizard.py` | Remove conflicting inline stylesheets |
| `mailstore/ui/dialogs/unlock_dialog.py` | Remove inline stylesheet |

## Button Variants

Buttons use a `cssClass` property to select variant styling in QSS:

- **default**: neutral background, standard border
- **primary**: accent blue background, white text (e.g., "Sincronizza tutti")
- **danger**: red outline, red text; red fill on hover (e.g., "Rimuovi")

Implementation: `button.setProperty("cssClass", "primary")` then QSS selects via `QPushButton[cssClass="primary"]`.

## Testing

- Visual inspection of both themes on all pages
- Verify theme toggle persists across app restart
- Verify provider logos load correctly
- Verify no inline stylesheets override QSS unintentionally
- Existing unit tests should continue to pass (no behavioral changes)
