# Dockable Browser Layout — Design Spec

**Date:** 2026-04-11
**Scope:** `mailstore-electron` renderer — `BrowserPage` only
**Status:** Draft

## Motivation

The "Sfoglia Archivio" page currently uses a fixed three-column flex layout
(folders / message list / preview) with hardcoded widths. Users have asked
for the ability to rearrange, resize, hide, and detach these panels, similar
to IDE-style dockable layouts. The preview panel specifically should also be
openable in a separate OS window, matching the behavior of traditional mail
clients like Thunderbird.

## Goals

- Replace the fixed three-column layout in `BrowserPage` with a fully
  dockable workspace where folders, message list, and preview can be
  resized, rearranged, hidden, and re-tabbed.
- Persist the user's layout across app restarts in `localStorage`.
- Provide a "Reset to default layout" command.
- Allow the preview to be detached into a separate Electron `BrowserWindow`
  while keeping the inline preview panel active in parallel.
- Leave all other pages (Home, Archivia Email, Cerca, Strumenti, Guida,
  Info) unchanged.

## Non-Goals

- No docking for pages other than `BrowserPage`.
- No persistence of detached preview windows across restarts (position,
  size, or content) — detached windows close with the app and do not
  reopen.
- No cross-window state synchronization: detached windows are "pinned" to
  the `messageId` they were opened with and do not follow selection changes
  in the main window.
- No migration of existing (non-existent) saved layouts; the feature ships
  fresh.

## Architecture

### Library choice

`dockview-react` (MIT). Chosen for:
- TypeScript-first API aligned with our stack.
- JSON serialization of layout state via `toJSON()` / `fromJSON()`.
- CSS-variable theming compatible with the existing `dark.qss`/`light.qss`
  equivalents in the Electron renderer.
- Native support for floating groups and tabs.

### High-level layout

`BrowserPage` no longer owns CSS layout. It mounts a new
`DockviewContainer` component that registers three panel components:

| Panel id   | Component         | Wraps           |
|------------|-------------------|-----------------|
| `folders`  | `FoldersPanel`    | `FolderTree`    |
| `messages` | `MessagesPanel`   | `MessageList`   |
| `preview`  | `PreviewPanel`    | `MessagePreview`|

Shared state (`selectedFolderId`, `selectedMessageId`, refresh tokens,
folder actions) moves from `BrowserPage` local state into a new
`BrowserContext` consumed by the three panels. This avoids prop drilling
through dockview's component factory.

### Default layout

Three panels side-by-side horizontally with proportions **20% / 35% / 45%**,
all visible, no tabs. Exported as a `DEFAULT_LAYOUT` constant from
`DockviewContainer.tsx`.

### Detached preview windows

A new `PreviewWindowManager` in the Electron main process manages
`BrowserWindow` instances keyed by `messageId`:

- `open(messageId)` creates a new window if none exists for that id, or
  focuses the existing one.
- `closeAll()` closes every open preview window.
- On `app.before-quit`, all preview windows are closed explicitly.

Each detached window loads the same renderer bundle with a query
parameter:

```
file:///.../renderer/index.html?mode=preview&messageId=42
# dev:
http://localhost:5173/?mode=preview&messageId=42
```

`main.tsx` inspects `location.search` and mounts either the full app or
`PreviewWindowApp`, a lightweight React root that renders `MessagePreview`
full-screen with the same Stampa/Elimina toolbar.

Detached windows have **no access to `BrowserContext`**. They are
autonomous React apps that share only the IPC layer. This is intentional:
no cross-window state bridge.

## Components

### New files

- `src/renderer/pages/browser/BrowserContext.tsx` — React context + provider
  exposing selection state and folder actions.
- `src/renderer/pages/browser/DockviewContainer.tsx` — wrapper around
  `DockviewReact`. Owns layout load/save/reset and exposes an imperative
  handle (`resetLayout`, `togglePanel`, `focusPanel`).
- `src/renderer/pages/browser/panels/FoldersPanel.tsx`
- `src/renderer/pages/browser/panels/MessagesPanel.tsx`
- `src/renderer/pages/browser/panels/PreviewPanel.tsx`
- `src/renderer/preview-window/PreviewWindowApp.tsx` — entry point for
  detached preview windows.
- `src/renderer/components/ViewMenu.tsx` — menu exposing the commands
  listed below.
- `src/main/windows/preview-window-manager.ts` — main-process manager.

### Modified files

- `src/renderer/pages/BrowserPage.tsx` — reduced to provider + container
  mount; shared state moves to `BrowserContext`.
- `src/renderer/main.tsx` — detects `?mode=preview` and mounts either the
  full app or `PreviewWindowApp`.
- `src/renderer/components/MessagePreview.tsx` — adds a "pop-out" icon
  button next to Stampa/Elimina that calls the IPC to open a detached
  window (only in the main-window instance; hidden inside detached
  windows).
- `src/renderer/components/MessageList.tsx` — adds a context-menu entry
  "Apri in finestra separata" on right-click of a message row.
- `src/main/ipc.ts` — registers handlers for the new IPC channels.
- `src/main/index.ts` — wires `PreviewWindowManager` into the app
  lifecycle (`before-quit` → `closeAll`).

## IPC channels

| Channel                      | Direction | Payload           | Returns            |
|------------------------------|-----------|-------------------|--------------------|
| `preview:open-window`        | r → m     | `messageId`       | `void`             |
| `preview:close-all-windows`  | r → m     | —                 | `void`             |

No renderer-to-renderer channels; detached windows load their own data via
existing channels (`messages:get`, `attachments:save`, etc.).

## View menu

The new `ViewMenu` exposes exactly these items (scope C of domanda 7):

1. **Ripristina layout predefinito** — calls `resetLayout()` on the dock.
2. **Mostra pannello Cartelle** — toggle.
3. **Mostra pannello Lista** — toggle.
4. **Mostra pannello Anteprima** — toggle.
5. **Apri anteprima in finestra separata** — enabled only when a message
   is selected; invokes `preview:open-window` for the current
   `selectedMessageId`.
6. **Chiudi tutte le finestre staccate** — invokes
   `preview:close-all-windows`.

The menu is rendered in the app bar of `BrowserPage` only (other pages
don't need it). Integration into the native Electron application menu is
out of scope for the first iteration but the same commands should be
reusable.

## Data flow & persistence

### Selection

`BrowserContext` holds `selectedFolderId` and `selectedMessageId`, exactly
as `BrowserPage` does today. Panels read from context; setters are exposed
by the provider. Changing folders in the `FoldersPanel` updates the
`MessagesPanel` and inline `PreviewPanel` through the context, as it does
today.

### Layout persistence

- Storage key: `mailstore:browser-layout:v1`.
- On every `onDidLayoutChange`, serialize via `dockviewApi.toJSON()` and
  write to `localStorage`, debounced at **300 ms** to avoid excessive
  writes during drag.
- On `BrowserPage` mount, read the key. If present and parseable, call
  `dockviewApi.fromJSON(saved)`. If parsing fails or the key is missing,
  apply `DEFAULT_LAYOUT`.
- `resetLayout()` removes the key from `localStorage` and calls
  `fromJSON(DEFAULT_LAYOUT)`.
- On key version bump (`v1` → future `v2`), old keys are ignored (no
  migration) and users restart from default.

### Panel visibility

Visibility is derived from dockview state, not duplicated. The toggle
commands call `dockviewApi.getPanel(id)?.api.close()` to hide and
`dockviewApi.addPanel({ id, component, ... })` to restore.

### Detached-window pinning

Detached preview windows are pinned to the `messageId` they were opened
with. Main-window selection changes do **not** propagate to them. To view
a different message in a detached window, the user closes it and pops out
another message.

## Error handling & edge cases

- **Corrupted localStorage layout** — `JSON.parse` wrapped in try/catch.
  On error: log to console, remove key, fall back to default. No user
  alert.
- **Incompatible layout version** — ignored; user restarts from default.
- **Panel closed with no way to reopen** — impossible: the View menu
  always lists all three toggles and a reset command regardless of dock
  state.
- **Duplicate pop-out** — if a detached window for the same `messageId`
  exists, `PreviewWindowManager.open()` focuses it instead of creating a
  new one.
- **Message deleted while detached window is open** — the detached window
  continues showing the already-loaded content. Subsequent actions (e.g.
  print) that hit the backend surface normal errors. Not intercepted.
- **App quit with detached windows open** — `before-quit` handler calls
  `PreviewWindowManager.closeAll()`.
- **Dev vs prod URLs** — `PreviewWindowManager` determines the URL the
  same way the main window does (dev server env var + `file://`
  fallback).
- **Concurrent folder delete** — unchanged from current behavior: context
  resets `selectedFolderId` to null.

## Testing

### Unit tests

- `DockviewContainer`
  - Default layout loads on first mount (no key in localStorage).
  - Saved layout is restored on subsequent mounts.
  - `resetLayout()` clears the key and applies default.
  - `togglePanel(id)` adds/removes the panel correctly.
  - Corrupted JSON in localStorage falls back to default without throwing.
  - Mock `localStorage`.
- `PreviewWindowManager`
  - `open(id)` creates a `BrowserWindow`.
  - `open(id)` twice focuses the existing window instead of creating a
    new one.
  - `closeAll()` closes all windows and empties the map.
  - Mock Electron `BrowserWindow`.

### Integration tests

- Existing `BrowserPage` tests (if any) updated: CSS layout assertions
  replaced with dockview panel `data-testid` assertions.
- New IPC round-trip test: `preview:open-window` → window opened →
  `preview:close-all-windows` → map empty.

### Manual smoke checklist

- Drag panels, restart app, verify persistence.
- Reset restores 20/35/45 proportions.
- Pop-out from preview toolbar.
- Pop-out from message-list context menu.
- Close detached window without crash.
- Quit app with detached window open; process terminates cleanly.
- Toggle each panel off and on via View menu.
- Corrupt localStorage key manually; app recovers on reload.

### Out of scope

- Testing dockview library internals.
- Pixel-perfect layout regression tests.

## Open questions

None at the time of writing.
