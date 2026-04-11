# Browser Dockview — theme support and layout refinements

**Date:** 2026-04-11
**Area:** `mailstore-electron/src/renderer/pages/browser/`

## Problem

The "Sfoglia Archivio" page uses `dockview-react` with a hard-coded `themeAbyss`
theme, so panels are unreadable in the light theme. The folders panel is also
wider than needed, panels can be closed accidentally, and the preview lives to
the right of messages rather than below the folders+messages row.

## Goals

1. Dockview follows the app theme (`data-theme="light"` / `"dark"` on `<html>`).
2. Panels are **not closable** — only movable and resizable.
3. Default layout: folders and messages stacked horizontally on top; preview
   spanning both below, occupying ≥ 50% of the available height.
4. Folders column noticeably narrower than messages column.
5. ViewMenu drops the show/hide toggles (they no longer make sense).

Non-goals: redesigning panel contents, changing popout-window behavior,
theming the detached preview window (already handled elsewhere).

## Design

### Theme sync

`DockviewContainer` reads `document.documentElement.getAttribute('data-theme')`
on mount and subscribes via `MutationObserver` to attribute changes on `<html>`.
It maps `light` → `themeLight`, anything else → `themeDark` (both from
`dockview-react`), and passes the resolved theme to `<DockviewReact theme={...}>`.
React re-renders when the `data-theme` attribute changes, so users toggling
light/dark from the app's theme switch see dockview update live.

### Non-closable panels

Dockview's default tab renders a close button (`.dv-default-tab-action`). We
hide it for the browser dockview via a CSS rule scoped to the browser page,
e.g. `.browser-dock .dv-default-tab-action { display: none; }`. The outer
container in `BrowserPage` gets the `browser-dock` class. Drag/drop and
resize remain fully enabled.

### New default layout

```
VERTICAL (root)
├── HORIZONTAL  (top row, size ≈ 45)
│   ├── folders  (size ≈ 22)
│   └── messages (size ≈ 78)
└── preview      (bottom row, size ≈ 55)
```

Implemented in `DEFAULT_LAYOUT.ts` as nested `branch` nodes. The storage key
is bumped from `mailstore:browser-layout:v1` to `:v2` so existing users drop
their stale `v1` layout and pick up the new default once.

### ViewMenu cleanup

Remove the three "Mostra/Nascondi" items and the separator that precedes them.
Keep: "Ripristina layout predefinito", "Apri anteprima in finestra separata",
"Chiudi tutte le finestre staccate". The `togglePanel` imperative handle stays
on `DockviewContainerHandle` (still used by existing unit tests) but is no
longer wired into the UI.

## Files touched

- `mailstore-electron/src/renderer/pages/browser/DockviewContainer.tsx`
- `mailstore-electron/src/renderer/pages/browser/DEFAULT_LAYOUT.ts`
- `mailstore-electron/src/renderer/pages/browser/ViewMenu.tsx`
- `mailstore-electron/src/renderer/pages/BrowserPage.tsx` (add wrapper class)
- `mailstore-electron/src/renderer/themes/themes.css` (hide close button)

## Testing

- Update / extend `DockviewContainer` unit tests so the theme switches when
  `data-theme` changes on `<html>`.
- Existing `resetLayout` / `togglePanel` tests keep passing against the new
  default layout.
- Manual: open "Sfoglia Archivio" in light and dark themes, verify readable
  tabs and correct layout; verify tabs have no X button; verify preview
  spans the bottom.
