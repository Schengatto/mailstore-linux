# Electron App Menu Bar — Design

**Date:** 2026-04-11
**Status:** Approved for planning
**Scope:** `mailstore-electron/`

## Problem

The Electron renderer currently shows Electron's default application menu (File / Edit / View / Window / Help), which is irrelevant to MailStore and inconsistent with the Python/Qt reference application. The Python app exposes a focused, Italian-language menu bar built with `QMenuBar`:

- **File** → Stampa (Ctrl+P, enabled only when a printable preview is active), Esci (Ctrl+Q)
- **Aiuto** → Guida utente (F1), Informazioni, Cambia tema (Ctrl+T)

We need the Electron app to replace the default menu with a custom in-renderer menu bar that mirrors this structure.

## Decision

Build an **HTML menu bar in the renderer** (not a native Electron `Menu`) and fully remove Electron's default application menu via `Menu.setApplicationMenu(null)` in the main process.

**Why HTML over native:** the user explicitly chose this approach for visual consistency with the app theme. A native menu would be simpler but would not pick up our CSS variables and would render with OS chrome that differs across platforms.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│ AppMenuBar (full-width, ~28px)                      │  ← new
├──────────┬──────────────────────────────────────────┤
│ Navigator│ <main>                                   │  ← existing AppShell
│          │   <Routes>...                            │
│          │                                          │
└──────────┴──────────────────────────────────────────┘
```

`App.tsx` changes from a flex row to a flex column:

```tsx
<PrintRegistryProvider>
  <HashRouter>
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <AppMenuBar ... />
      <div style={{ display: 'flex', flex: 1, minHeight: 0 }}>
        <Navigator /> <main />
      </div>
    </div>
  </HashRouter>
</PrintRegistryProvider>
```

## Components

### `AppMenuBar` (`src/renderer/components/AppMenuBar.tsx`)

Stateless w.r.t. the app; owns only its own open-dropdown state.

**Props:**
```ts
interface AppMenuBarProps {
  printEnabled: boolean;
  onPrint: () => void;
  onQuit: () => void;
  onNavigate: (path: string) => void;
  onToggleTheme: () => void;
}
```

**Menu structure:**

| Top-level | Item           | Shortcut | Action                         | Enabled when |
|-----------|----------------|----------|--------------------------------|--------------|
| File      | Stampa         | Ctrl+P   | `onPrint()`                    | `printEnabled` |
| File      | — separator —  |          |                                |              |
| File      | Esci           | Ctrl+Q   | `onQuit()`                     | always       |
| Aiuto     | Guida utente   | F1       | `onNavigate('/guida')`         | always       |
| Aiuto     | — separator —  |          |                                |              |
| Aiuto     | Informazioni   |          | `onNavigate('/about')`         | always       |
| Aiuto     | Cambia tema    | Ctrl+T   | `onToggleTheme()`              | always       |

**Internal state:** `openMenu: 'file' | 'aiuto' | null`.

**Interaction:**
- Click on a top-level label toggles its dropdown.
- While one dropdown is open, hovering another top-level label switches to it (native-menu feel).
- Clicking outside the menu bar closes the open dropdown. Implemented with a `document` `mousedown` listener, same pattern as `ViewMenu.tsx:1`.
- `Escape` closes the open dropdown.
- Disabled items (Stampa when `!printEnabled`) are non-clickable, rendered with reduced opacity, and carry `aria-disabled="true"`.

**Shortcut display:** each menu item renders its accelerator text right-aligned inside the item. The actual key handling lives in `App.tsx`'s global keydown listener — the menu bar itself does not own accelerator logic.

**Accessibility:**
- Root element has `role="menubar"`.
- Top-level labels have `role="menuitem"` with `aria-haspopup="menu"` and `aria-expanded`.
- Dropdown containers have `role="menu"`; items have `role="menuitem"`.
- Disabled items carry `aria-disabled="true"`.
- Keyboard navigation within a dropdown (arrow keys) is **out of scope** for this iteration — click + Escape only.

**Styling:** `src/renderer/themes/app-menu-bar.css`, using existing theme variables (`--bg-secondary`, `--bg-selected`, `--text-primary`, `--text-secondary`, `--border`). Bar has `border-bottom: 1px solid var(--border)`. Dropdown uses `position: absolute`, `z-index: 1000`, subtle shadow.

### `PrintRegistry` (`src/renderer/components/PrintRegistry.tsx`)

React Context + Provider that lets pages register a print handler and advertise print availability to `App.tsx`, which in turn passes it to `AppMenuBar`.

**API:**
```ts
interface PrintRegistry {
  printAvailable: boolean;
  setAvailable: (available: boolean) => void;
  registerHandler: (handler: (() => void) | null) => void;
  invokePrint: () => void;  // used by App.tsx
}

export function usePrintRegistry(): PrintRegistry;
export function PrintRegistryProvider({ children }): JSX.Element;
```

The provider stores `available` in `useState` and the current handler in `useRef`. `invokePrint()` calls the handler if present and `available` is true; otherwise no-op.

## Data flow

### Print enable/disable

Mirrors the Python pattern (`main_window.py:205` `_update_print_action`), but instead of polling the active page, pages self-register on mount/unmount.

- `BrowserPage` and `SearchPage` each have a `MessagePreview` instance (confirmed by `main_window.py:115-120`; Electron versions have equivalent components).
- On mount:
  ```ts
  const { setAvailable, registerHandler } = usePrintRegistry();
  useEffect(() => {
    const off = preview.onPrintAvailableChanged(setAvailable);
    registerHandler(() => preview.printMessage());
    return () => {
      off();
      registerHandler(null);
      setAvailable(false);
    };
  }, []);
  ```
- On unmount (page change), availability resets to `false` and the handler clears — so switching to e.g. `AdminPage` automatically disables Stampa.

If `BrowserPage` or `SearchPage` don't currently expose `preview.onPrintAvailableChanged`, the planning phase will add the minimal hook needed. The design assumes an event-style subscription already exists in the current `MessagePreview` React component; if it does not, the plan will add it.

### Quit

Renderer calls `window.api.invoke('app:quit')`. Main process registers the handler in `src/main/ipc.ts`:

```ts
ipcMain.handle('app:quit', () => {
  app.quit();
});
```

This is the only new IPC channel for this feature.

### Navigate / toggle theme

Both already exist inside the renderer (`useNavigate()` and the existing `setTheme` logic in `App.tsx:86-100`). They are passed as callbacks into `AppMenuBar`.

### Global shortcuts

`App.tsx` already has a `keydown` listener for `Ctrl+T`. It will be extended to also handle:
- `Ctrl+P` → `printRegistry.invokePrint()`
- `Ctrl+Q` → `window.api.invoke('app:quit')`
- `F1` → `navigate('/guida')`

`event.preventDefault()` is called only when we actually handle the key, to avoid interfering with typing in inputs. The existing `Ctrl+T` branch already does this correctly.

## Main process changes

`src/main/index.ts`:
- Import `Menu` from `electron`.
- After `new BrowserWindow(...)`, call `Menu.setApplicationMenu(null)` to remove the default menu completely (affects all platforms, including GNOME AppIndicator on Linux).

`src/main/ipc.ts`:
- Register `app:quit` handler calling `app.quit()`.

No changes to `preload/index.ts` — `invoke` is already exposed via the existing `window.api.invoke` bridge.

## Testing

New file: `mailstore-electron/tests/unit/app-menu-bar.test.tsx` (Vitest + React Testing Library, following the pattern of existing tests like `tests/unit/dockview-container.test.tsx`).

**Cases:**
1. Renders "File" and "Aiuto" top-level items; no dropdowns visible initially.
2. Clicking "File" opens its dropdown; clicking it again closes it.
3. Clicking outside the menu bar closes an open dropdown.
4. Pressing `Escape` closes an open dropdown.
5. "Stampa" is rendered with `aria-disabled="true"` when `printEnabled={false}`; click does not call `onPrint`.
6. With `printEnabled={true}`, clicking "Stampa" calls `onPrint` once and closes the dropdown.
7. Clicking "Esci" calls `onQuit`.
8. Clicking "Guida utente" calls `onNavigate('/guida')`.
9. Clicking "Informazioni" calls `onNavigate('/about')`.
10. Clicking "Cambia tema" calls `onToggleTheme`.
11. Opening "Aiuto" while "File" is open closes "File" first.

Existing tests for `BrowserPage`, `SearchPage`, and `App` are updated only if they break due to the layout change; no new behavioral tests are added for the print-registry integration in this iteration (covered manually + by the per-page component tests that already exist).

## Edge cases

- **Typing in an input:** global shortcuts call `preventDefault` only when handled, and we do not intercept plain characters — only modifier combinations and `F1`. Typing "p" into a search box is unaffected.
- **Dropdown open during page change:** the dropdown stays open (it is a sibling of `<Routes>`, not a child). Acceptable; user can click away or press Escape.
- **`Ctrl+P` with no printable message:** `invokePrint()` is a no-op. No error, no UI feedback.
- **Linux GNOME AppIndicator:** `Menu.setApplicationMenu(null)` removes the app menu fully on all supported DEs.
- **Window controls:** the custom menu bar does NOT replace the window titlebar (no `frame: false`). The OS window chrome remains intact.

## Out of scope (YAGNI)

- Native Electron `Menu` as an alternative code path.
- Arrow-key navigation inside dropdowns.
- Submenus / nested menus.
- Alt-mnemonics (e.g. `Alt+F` to open File). The Python app defines them via `&File` but reimplementing in HTML requires custom state; deferred unless requested.
- Platform-specific menu placement (e.g. macOS global menu bar). Linux is the primary target.
- Dynamic menu item addition from plugins or pages beyond Stampa.

## Files touched

**New:**
- `mailstore-electron/src/renderer/components/AppMenuBar.tsx`
- `mailstore-electron/src/renderer/components/PrintRegistry.tsx`
- `mailstore-electron/src/renderer/themes/app-menu-bar.css`
- `mailstore-electron/tests/unit/app-menu-bar.test.tsx`

**Modified:**
- `mailstore-electron/src/main/index.ts` — remove default menu
- `mailstore-electron/src/main/ipc.ts` — add `app:quit` handler
- `mailstore-electron/src/renderer/App.tsx` — layout, provider wrap, menu bar render, extended global shortcuts
- `mailstore-electron/src/renderer/pages/BrowserPage.tsx` — register with PrintRegistry
- `mailstore-electron/src/renderer/pages/SearchPage.tsx` — register with PrintRegistry
