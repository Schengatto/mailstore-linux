# Electron App Menu Bar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Electron's default application menu with a themed HTML menu bar that mirrors the Python app's `QMenuBar` (File / Aiuto), wiring Stampa to the currently-selected message preview and Esci to a new IPC-backed quit path.

**Architecture:** A new `AppMenuBar` React component renders as the first full-width row of the app shell. Electron's native menu is removed via `Menu.setApplicationMenu(null)`. A `PrintRegistry` React context lets whichever preview panel is mounted (inside `BrowserPage` or `SearchPage`) self-register a `print()` handler and an availability flag; `App.tsx` reads these and drives the menu's "Stampa" item and the `Ctrl+P` global shortcut.

**Tech Stack:** Electron (main), React 18 (renderer), TypeScript, Vitest + React Testing Library (tests), existing CSS variable theme system.

**Spec:** [docs/superpowers/specs/2026-04-11-electron-app-menu-bar-design.md](../specs/2026-04-11-electron-app-menu-bar-design.md)

**Spec deviation:** The spec described `preview.onPrintAvailableChanged` events mirroring the Python signal. The Electron `MessagePreview` has no such API — it holds `message` in local state and prints via an internal handler. This plan takes the simpler approach documented in the spec's contingency: expose `print()` imperatively via `forwardRef`, and derive availability from each page's existing `selectedMessageId` state. Net result is identical (Stampa enabled exactly when a message is loaded in the preview) with less new surface area.

---

## File Structure

**New files:**
- `mailstore-electron/src/renderer/components/PrintRegistry.tsx` — Context, provider, `usePrintRegistry` hook. Single responsibility: carry "is print available?" state and a "do the print" callback between page components and the menu bar.
- `mailstore-electron/src/renderer/components/AppMenuBar.tsx` — Dumb presentational component rendering File/Aiuto with dropdowns. All actions are props.
- `mailstore-electron/src/renderer/themes/app-menu-bar.css` — Styles for the menu bar and dropdowns, using existing theme variables.
- `mailstore-electron/tests/unit/app-menu-bar.test.tsx` — Unit tests for `AppMenuBar` behavior.

**Modified files:**
- `mailstore-electron/src/main/index.ts` — Remove the default application menu after window creation.
- `mailstore-electron/src/main/ipc.ts` — Register `app:quit` handler.
- `mailstore-electron/src/renderer/components/MessagePreview.tsx` — Convert to `forwardRef`, expose imperative `print()`.
- `mailstore-electron/src/renderer/pages/browser/panels/PreviewPanel.tsx` — Forward the ref to `MessagePreview`, register with `PrintRegistry` based on `BrowserContext.selectedMessageId`.
- `mailstore-electron/src/renderer/pages/SearchPage.tsx` — Same pattern: local ref + `PrintRegistry` registration on `selectedMessageId` changes.
- `mailstore-electron/src/renderer/App.tsx` — Wrap with `PrintRegistryProvider`, restructure layout as column, render `<AppMenuBar>`, extend global keydown (F1, Ctrl+P, Ctrl+Q).

---

## Task 1: Remove Electron's default menu and add `app:quit` IPC

**Files:**
- Modify: `mailstore-electron/src/main/index.ts`
- Modify: `mailstore-electron/src/main/ipc.ts`

- [ ] **Step 1: Add `app:quit` IPC handler**

Open `mailstore-electron/src/main/ipc.ts`. Find the existing `app:open-external` registration (around line 180). Add a new handler immediately above it:

```ts
  // ─── App lifecycle ───
  ipcMain.handle('app:quit', () => {
    app.quit();
  });

  ipcMain.handle('app:open-external', (_e, url: string) => shell.openExternal(url));
```

(The `app` import at the top of `ipc.ts` already exists — verify line 1 begins with `import { app, ipcMain, shell, dialog } from 'electron';`. No new imports needed.)

- [ ] **Step 2: Remove the default application menu in main**

Open `mailstore-electron/src/main/index.ts`. Update the imports and add a `Menu.setApplicationMenu(null)` call right after the `BrowserWindow` is constructed:

```ts
import { app, BrowserWindow, Menu } from 'electron';
```

Then inside `createWindow()`, immediately after the line `mainWindow = new BrowserWindow({ ... });` block closes, add:

```ts
  Menu.setApplicationMenu(null);
```

So the relevant section becomes:

```ts
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      preload: preloadPath,
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  Menu.setApplicationMenu(null);

  registerIpcHandlers(archive, credentials, archiveService, mainWindow, previewWindows);
```

- [ ] **Step 3: Type-check and build main**

Run: `cd mailstore-electron && npm run build:main`
Expected: build succeeds with no TypeScript errors.

If the project uses a different build script name, check `mailstore-electron/package.json` `scripts` section and use whichever builds the `src/main/` TypeScript.

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/src/main/index.ts mailstore-electron/src/main/ipc.ts
git commit -m "feat(electron): remove default menu and add app:quit IPC"
```

---

## Task 2: `PrintRegistry` context + provider + hook

**Files:**
- Create: `mailstore-electron/src/renderer/components/PrintRegistry.tsx`

- [ ] **Step 1: Write the context module**

Create `mailstore-electron/src/renderer/components/PrintRegistry.tsx` with the following content:

```tsx
import React, { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';

export interface PrintRegistry {
  /** True when the currently-mounted preview has a printable message. */
  printAvailable: boolean;
  /** Called by pages/panels to advertise whether their preview can print. */
  setAvailable: (available: boolean) => void;
  /** Called by pages/panels to register (or clear) the current print handler. */
  registerHandler: (handler: (() => void) | null) => void;
  /** Called by AppMenuBar and the global Ctrl+P shortcut. No-op when nothing is registered. */
  invokePrint: () => void;
}

const Ctx = createContext<PrintRegistry | null>(null);

export function PrintRegistryProvider({ children }: { children: React.ReactNode }): React.ReactElement {
  const [printAvailable, setPrintAvailable] = useState(false);
  const handlerRef = useRef<(() => void) | null>(null);

  const setAvailable = useCallback((available: boolean) => {
    setPrintAvailable(available);
  }, []);

  const registerHandler = useCallback((handler: (() => void) | null) => {
    handlerRef.current = handler;
  }, []);

  const invokePrint = useCallback(() => {
    const h = handlerRef.current;
    if (h) h();
  }, []);

  const value = useMemo<PrintRegistry>(
    () => ({ printAvailable, setAvailable, registerHandler, invokePrint }),
    [printAvailable, setAvailable, registerHandler, invokePrint],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePrintRegistry(): PrintRegistry {
  const v = useContext(Ctx);
  if (!v) throw new Error('usePrintRegistry must be used inside <PrintRegistryProvider>');
  return v;
}
```

- [ ] **Step 2: Type-check**

Run: `cd mailstore-electron && npm run typecheck` (or `npx tsc --noEmit` if no script — check `package.json`).
Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/renderer/components/PrintRegistry.tsx
git commit -m "feat(renderer): add PrintRegistry context for menu bar print wiring"
```

---

## Task 3: Convert `MessagePreview` to forwardRef with imperative `print()`

**Files:**
- Modify: `mailstore-electron/src/renderer/components/MessagePreview.tsx`

The current component is a plain function component. It already has a `handlePrint` that calls `window.print()` on the iframe content window. We convert it to `forwardRef` and expose `print()` via `useImperativeHandle` so parents can trigger print without rendering the internal button's state into the parent.

- [ ] **Step 1: Apply the conversion**

Replace the top of `mailstore-electron/src/renderer/components/MessagePreview.tsx` — specifically the imports line and the component signature — so it becomes:

```tsx
import React, { useEffect, useState, useRef, forwardRef, useImperativeHandle } from 'react';

interface MessageContent { bodyText: string; bodyHtml: string | null; attachments: Array<{ filename: string; contentType: string }>; }
interface Props {
  messageId: number | null;
  onDeleted?: () => void;
  canPopOut?: boolean;
}

export interface MessagePreviewHandle {
  print: () => void;
}

function escapeHtml(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

export const MessagePreview = forwardRef<MessagePreviewHandle, Props>(function MessagePreview(
  { messageId, onDeleted, canPopOut },
  ref,
): React.ReactElement {
  const [content, setContent] = useState<MessageContent | null>(null);
  const [message, setMessage] = useState<any>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);
```

Then, immediately after the existing `handlePrint` function definition (currently around line 46–50), add the imperative handle wiring:

```tsx
  useImperativeHandle(ref, () => ({
    print: () => handlePrint(),
  }), []);
```

Finally, the existing function body closes with `return ( ... );` followed by `}`. Because the component is now `forwardRef(function ...)`, the closing must become `});` (close the function + close the `forwardRef` call).

Full final structure:

```tsx
export const MessagePreview = forwardRef<MessagePreviewHandle, Props>(function MessagePreview(
  { messageId, onDeleted, canPopOut },
  ref,
): React.ReactElement {
  // ... existing state / effects / handlers unchanged ...

  useImperativeHandle(ref, () => ({
    print: () => handlePrint(),
  }), []);

  if (!messageId || !message) return <div style={{ padding: 16, color: 'var(--text-muted)' }}>Seleziona un messaggio</div>;

  return (
    // ... unchanged JSX ...
  );
});
```

Do not alter any other behavior — the internal "Stampa" button and its `handlePrint` stay exactly as they are.

- [ ] **Step 2: Type-check**

Run: `cd mailstore-electron && npm run typecheck`
Expected: no errors. `PreviewPanel` and `SearchPage` still render `<MessagePreview .../>` without a ref — that's legal for `forwardRef` components (ref is optional).

- [ ] **Step 3: Run existing tests**

Run: `cd mailstore-electron && npm test -- --run`
Expected: all existing tests still pass. If a test mocks or renders `MessagePreview` and fails due to the forwardRef change, update the mock signature; if the failure is not related, stop and investigate.

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/src/renderer/components/MessagePreview.tsx
git commit -m "refactor(preview): expose imperative print() via forwardRef"
```

---

## Task 4: `AppMenuBar` component — failing test first

**Files:**
- Create: `mailstore-electron/tests/unit/app-menu-bar.test.tsx`

- [ ] **Step 1: Write the failing test**

Create `mailstore-electron/tests/unit/app-menu-bar.test.tsx` with:

```tsx
// @vitest-environment jsdom
import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { AppMenuBar } from '../../src/renderer/components/AppMenuBar';

function renderBar(overrides: Partial<React.ComponentProps<typeof AppMenuBar>> = {}) {
  const props = {
    printEnabled: false,
    onPrint: vi.fn(),
    onQuit: vi.fn(),
    onNavigate: vi.fn(),
    onToggleTheme: vi.fn(),
    ...overrides,
  };
  const utils = render(<AppMenuBar {...props} />);
  return { ...utils, props };
}

describe('AppMenuBar', () => {
  it('renders File and Aiuto top-level items with no dropdowns visible', () => {
    renderBar();
    expect(screen.getByRole('menuitem', { name: /^File$/ })).toBeTruthy();
    expect(screen.getByRole('menuitem', { name: /^Aiuto$/ })).toBeTruthy();
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('opens the File dropdown on click and closes it on a second click', () => {
    renderBar();
    const file = screen.getByRole('menuitem', { name: /^File$/ });
    fireEvent.click(file);
    expect(screen.getByRole('menu', { name: /File/ })).toBeTruthy();
    fireEvent.click(file);
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('closes the open dropdown when clicking outside', () => {
    renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    expect(screen.getByRole('menu', { name: /File/ })).toBeTruthy();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('closes the open dropdown when pressing Escape', () => {
    renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('renders Stampa as aria-disabled when printEnabled is false and does not call onPrint', () => {
    const { props } = renderBar({ printEnabled: false });
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    const stampa = screen.getByRole('menuitem', { name: /Stampa/ });
    expect(stampa.getAttribute('aria-disabled')).toBe('true');
    fireEvent.click(stampa);
    expect(props.onPrint).not.toHaveBeenCalled();
  });

  it('calls onPrint and closes the dropdown when Stampa is clicked and enabled', () => {
    const { props } = renderBar({ printEnabled: true });
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Stampa/ }));
    expect(props.onPrint).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('calls onQuit when Esci is clicked', () => {
    const { props } = renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Esci/ }));
    expect(props.onQuit).toHaveBeenCalledTimes(1);
  });

  it('calls onNavigate("/guida") when Guida utente is clicked', () => {
    const { props } = renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^Aiuto$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Guida utente/ }));
    expect(props.onNavigate).toHaveBeenCalledWith('/guida');
  });

  it('calls onNavigate("/about") when Informazioni is clicked', () => {
    const { props } = renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^Aiuto$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Informazioni/ }));
    expect(props.onNavigate).toHaveBeenCalledWith('/about');
  });

  it('calls onToggleTheme when Cambia tema is clicked', () => {
    const { props } = renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^Aiuto$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Cambia tema/ }));
    expect(props.onToggleTheme).toHaveBeenCalledTimes(1);
  });

  it('switches dropdowns when opening Aiuto while File is open', () => {
    renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    expect(screen.getByRole('menu', { name: /File/ })).toBeTruthy();
    fireEvent.click(screen.getByRole('menuitem', { name: /^Aiuto$/ }));
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
    expect(screen.getByRole('menu', { name: /Aiuto/ })).toBeTruthy();
  });
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd mailstore-electron && npm test -- --run app-menu-bar`
Expected: FAIL — `Cannot find module '../../src/renderer/components/AppMenuBar'`.

---

## Task 5: Implement `AppMenuBar` to make tests pass

**Files:**
- Create: `mailstore-electron/src/renderer/components/AppMenuBar.tsx`
- Create: `mailstore-electron/src/renderer/themes/app-menu-bar.css`

- [ ] **Step 1: Write the component**

Create `mailstore-electron/src/renderer/components/AppMenuBar.tsx` with:

```tsx
import React, { useEffect, useRef, useState } from 'react';
import './../themes/app-menu-bar.css';

export interface AppMenuBarProps {
  printEnabled: boolean;
  onPrint: () => void;
  onQuit: () => void;
  onNavigate: (path: string) => void;
  onToggleTheme: () => void;
}

type OpenMenu = 'file' | 'aiuto' | null;

interface MenuItemDef {
  label: string;
  shortcut?: string;
  disabled?: boolean;
  separator?: false;
  onSelect: () => void;
}

interface SeparatorDef {
  separator: true;
}

type Entry = MenuItemDef | SeparatorDef;

export function AppMenuBar(props: AppMenuBarProps): React.ReactElement {
  const { printEnabled, onPrint, onQuit, onNavigate, onToggleTheme } = props;
  const [openMenu, setOpenMenu] = useState<OpenMenu>(null);
  const barRef = useRef<HTMLDivElement>(null);

  // Close on outside click.
  useEffect(() => {
    if (openMenu === null) return;
    const onMouseDown = (e: MouseEvent) => {
      if (barRef.current && !barRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
      }
    };
    document.addEventListener('mousedown', onMouseDown);
    return () => document.removeEventListener('mousedown', onMouseDown);
  }, [openMenu]);

  // Close on Escape.
  useEffect(() => {
    if (openMenu === null) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpenMenu(null);
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [openMenu]);

  const fileItems: Entry[] = [
    {
      label: 'Stampa',
      shortcut: 'Ctrl+P',
      disabled: !printEnabled,
      onSelect: () => {
        onPrint();
        setOpenMenu(null);
      },
    },
    { separator: true },
    {
      label: 'Esci',
      shortcut: 'Ctrl+Q',
      onSelect: () => {
        onQuit();
        setOpenMenu(null);
      },
    },
  ];

  const aiutoItems: Entry[] = [
    {
      label: 'Guida utente',
      shortcut: 'F1',
      onSelect: () => {
        onNavigate('/guida');
        setOpenMenu(null);
      },
    },
    { separator: true },
    {
      label: 'Informazioni',
      onSelect: () => {
        onNavigate('/about');
        setOpenMenu(null);
      },
    },
    {
      label: 'Cambia tema',
      shortcut: 'Ctrl+T',
      onSelect: () => {
        onToggleTheme();
        setOpenMenu(null);
      },
    },
  ];

  const toggleMenu = (name: Exclude<OpenMenu, null>) => {
    setOpenMenu((curr) => (curr === name ? null : name));
  };

  const renderDropdown = (name: string, items: Entry[]): React.ReactElement => (
    <div className="app-menu-dropdown" role="menu" aria-label={name}>
      {items.map((entry, i) => {
        if ('separator' in entry && entry.separator) {
          return <div key={`sep-${i}`} className="app-menu-separator" role="separator" />;
        }
        const item = entry as MenuItemDef;
        return (
          <div
            key={item.label}
            role="menuitem"
            aria-disabled={item.disabled ? 'true' : undefined}
            className={`app-menu-item${item.disabled ? ' is-disabled' : ''}`}
            onClick={() => {
              if (item.disabled) return;
              item.onSelect();
            }}
          >
            <span className="app-menu-item-label">{item.label}</span>
            {item.shortcut && <span className="app-menu-item-shortcut">{item.shortcut}</span>}
          </div>
        );
      })}
    </div>
  );

  return (
    <div ref={barRef} className="app-menu-bar" role="menubar">
      <div className="app-menu-top">
        <div
          role="menuitem"
          aria-haspopup="menu"
          aria-expanded={openMenu === 'file'}
          className={`app-menu-top-item${openMenu === 'file' ? ' is-open' : ''}`}
          onClick={() => toggleMenu('file')}
        >
          File
        </div>
        {openMenu === 'file' && renderDropdown('File', fileItems)}
      </div>
      <div className="app-menu-top">
        <div
          role="menuitem"
          aria-haspopup="menu"
          aria-expanded={openMenu === 'aiuto'}
          className={`app-menu-top-item${openMenu === 'aiuto' ? ' is-open' : ''}`}
          onClick={() => toggleMenu('aiuto')}
        >
          Aiuto
        </div>
        {openMenu === 'aiuto' && renderDropdown('Aiuto', aiutoItems)}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Write the CSS**

Create `mailstore-electron/src/renderer/themes/app-menu-bar.css` with:

```css
.app-menu-bar {
  display: flex;
  align-items: stretch;
  height: 28px;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border);
  font-size: 13px;
  user-select: none;
  flex-shrink: 0;
}

.app-menu-top {
  position: relative;
}

.app-menu-top-item {
  padding: 0 12px;
  line-height: 28px;
  color: var(--text-primary);
  cursor: pointer;
}

.app-menu-top-item:hover,
.app-menu-top-item.is-open {
  background: var(--bg-selected);
}

.app-menu-dropdown {
  position: absolute;
  top: 28px;
  left: 0;
  min-width: 200px;
  background: var(--bg-secondary);
  border: 1px solid var(--border);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
  z-index: 1000;
  padding: 4px 0;
}

.app-menu-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 4px 16px;
  color: var(--text-primary);
  cursor: pointer;
  gap: 24px;
}

.app-menu-item:hover:not(.is-disabled) {
  background: var(--bg-selected);
}

.app-menu-item.is-disabled {
  color: var(--text-muted, var(--text-secondary));
  opacity: 0.55;
  cursor: default;
}

.app-menu-item-shortcut {
  color: var(--text-secondary);
  font-size: 12px;
}

.app-menu-separator {
  height: 1px;
  background: var(--border);
  margin: 4px 0;
}
```

- [ ] **Step 3: Run the tests**

Run: `cd mailstore-electron && npm test -- --run app-menu-bar`
Expected: all 11 `AppMenuBar` tests PASS.

If a test about "closes on outside click" fails because `mousedown` on `document.body` is not caught, verify the effect uses `document.addEventListener('mousedown', ...)` (not `window`). If a test about "switches dropdowns" fails, verify that clicking a top-level item with `toggleMenu` correctly opens the new one when a different one is already open (the logic `curr === name ? null : name` handles this).

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/src/renderer/components/AppMenuBar.tsx \
        mailstore-electron/src/renderer/themes/app-menu-bar.css \
        mailstore-electron/tests/unit/app-menu-bar.test.tsx
git commit -m "feat(menu): add AppMenuBar component with File/Aiuto dropdowns"
```

---

## Task 6: Integrate `PrintRegistry` into `SearchPage`

**Files:**
- Modify: `mailstore-electron/src/renderer/pages/SearchPage.tsx`

- [ ] **Step 1: Update imports and add ref + registry wiring**

Open `mailstore-electron/src/renderer/pages/SearchPage.tsx`. Replace the top imports and the component body so it looks like:

```tsx
import React, { useEffect, useRef, useState } from 'react';
import { useIpcMutation } from '../hooks/useIpc';
import { MessagePreview, MessagePreviewHandle } from '../components/MessagePreview';
import { usePrintRegistry } from '../components/PrintRegistry';
import type { Message } from '@shared/types';

export function SearchPage(): React.ReactElement {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<Message[]>([]);
  const [selectedMessageId, setSelectedMessageId] = useState<number | null>(null);
  const { mutate: search, loading } = useIpcMutation<Message[]>('search:query');
  const previewRef = useRef<MessagePreviewHandle>(null);
  const { setAvailable, registerHandler } = usePrintRegistry();

  useEffect(() => {
    const hasMessage = selectedMessageId !== null;
    setAvailable(hasMessage);
    registerHandler(hasMessage ? () => previewRef.current?.print() : null);
    return () => {
      setAvailable(false);
      registerHandler(null);
    };
  }, [selectedMessageId, setAvailable, registerHandler]);

  const handleSearch = async (e: React.FormEvent) => {
    // ... unchanged ...
  };

  // ... unchanged JSX, except the MessagePreview line:
  // <div style={{ flex: 1, minWidth: 300 }}><MessagePreview ref={previewRef} messageId={selectedMessageId} /></div>
}
```

Concretely, leave everything else untouched and make two edits:
1. Add the `useEffect` block above `handleSearch`.
2. Change `<MessagePreview messageId={selectedMessageId} />` to `<MessagePreview ref={previewRef} messageId={selectedMessageId} />`.

- [ ] **Step 2: Type-check**

Run: `cd mailstore-electron && npm run typecheck`
Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/renderer/pages/SearchPage.tsx
git commit -m "feat(search): register preview print handler with PrintRegistry"
```

---

## Task 7: Integrate `PrintRegistry` into `PreviewPanel` (BrowserPage)

**Files:**
- Modify: `mailstore-electron/src/renderer/pages/browser/panels/PreviewPanel.tsx`

`BrowserPage` itself does not render `MessagePreview` — the dockview `PreviewPanel` does, inside a `BrowserProvider`. Since `PrintRegistryProvider` wraps the entire app in `App.tsx` (Task 8), `PreviewPanel` can use `usePrintRegistry` directly.

- [ ] **Step 1: Update PreviewPanel**

Replace `mailstore-electron/src/renderer/pages/browser/panels/PreviewPanel.tsx` with:

```tsx
import React, { useEffect, useRef } from 'react';
import { MessagePreview, MessagePreviewHandle } from '../../../components/MessagePreview';
import { usePrintRegistry } from '../../../components/PrintRegistry';
import { useBrowserContext } from '../BrowserContext';

export function PreviewPanel(): React.ReactElement {
  const ctx = useBrowserContext();
  const previewRef = useRef<MessagePreviewHandle>(null);
  const { setAvailable, registerHandler } = usePrintRegistry();

  useEffect(() => {
    const hasMessage = ctx.selectedMessageId !== null;
    setAvailable(hasMessage);
    registerHandler(hasMessage ? () => previewRef.current?.print() : null);
    return () => {
      setAvailable(false);
      registerHandler(null);
    };
  }, [ctx.selectedMessageId, setAvailable, registerHandler]);

  return (
    <MessagePreview
      ref={previewRef}
      messageId={ctx.selectedMessageId}
      onDeleted={() => {
        ctx.setSelectedMessageId(null);
        ctx.bumpFoldersRefresh();
      }}
      canPopOut
    />
  );
}
```

- [ ] **Step 2: Type-check**

Run: `cd mailstore-electron && npm run typecheck`
Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/renderer/pages/browser/panels/PreviewPanel.tsx
git commit -m "feat(browser): register preview print handler with PrintRegistry"
```

---

## Task 8: Wire `App.tsx` — layout, provider, menu bar, global shortcuts

**Files:**
- Modify: `mailstore-electron/src/renderer/App.tsx`

This task restructures `App.tsx` so that:
1. `PrintRegistryProvider` wraps everything that uses it.
2. An inner `AppShell` (which now also uses `usePrintRegistry`) renders a column layout: `<AppMenuBar>` on top, then the existing Navigator + `<main>` row.
3. Global shortcuts are extended to handle `Ctrl+P`, `Ctrl+Q`, `F1` in addition to the existing `Ctrl+T`.
4. The "Esci" path invokes `window.api.invoke('app:quit')`.

- [ ] **Step 1: Replace `App.tsx`**

Replace the entire contents of `mailstore-electron/src/renderer/App.tsx` with:

```tsx
import React, { useEffect, useState } from 'react';
import { HashRouter, Routes, Route, useNavigate, useLocation } from 'react-router-dom';
import './themes/themes.css';
import { StartPage } from './pages/StartPage';
import { ArchiveEmailPage } from './pages/ArchiveEmailPage';
import { BrowserPage } from './pages/BrowserPage';
import { SearchPage } from './pages/SearchPage';
import { AdminPage } from './pages/AdminPage';
import { GuidaPage } from './pages/GuidaPage';
import { AboutPage } from './pages/AboutPage';
import { UnlockDialog } from './components/MasterPasswordDialogs';
import { AppMenuBar } from './components/AppMenuBar';
import { PrintRegistryProvider, usePrintRegistry } from './components/PrintRegistry';

function Navigator({ onNavigate }: { onNavigate: (path: string) => void }) {
  const items = [
    { path: '/', label: 'Home' },
    { path: '/archive', label: 'Archivia Email' },
    { path: '/browser', label: 'Sfoglia Archivio' },
    { path: '/search', label: 'Cerca' },
    { path: '/admin', label: 'Strumenti' },
    { path: '/guida', label: 'Guida' },
    { path: '/about', label: 'Info' },
  ];
  const location = useLocation();

  return (
    <nav style={{
      width: 220, minWidth: 220, background: 'var(--bg-secondary)',
      borderRight: '1px solid var(--border)', padding: '8px 0', overflowY: 'auto',
    }}>
      {items.map((item) => (
        <div key={item.path} onClick={() => onNavigate(item.path)}
          style={{
            padding: '8px 16px', cursor: 'pointer',
            background: location.pathname === item.path ? 'var(--bg-selected)' : 'transparent',
            color: location.pathname === item.path ? 'var(--text-primary)' : 'var(--text-secondary)',
          }}>
          {item.label}
        </div>
      ))}
    </nav>
  );
}

interface AppShellProps {
  onToggleTheme: () => void;
}

function AppShell({ onToggleTheme }: AppShellProps): React.ReactElement {
  const navigate = useNavigate();
  const { printAvailable, invokePrint } = usePrintRegistry();

  const handleQuit = () => {
    window.api?.invoke('app:quit').catch(() => {});
  };

  useEffect(() => {
    const handleKeydown = (e: KeyboardEvent) => {
      if (e.ctrlKey && (e.key === 'p' || e.key === 'P')) {
        e.preventDefault();
        if (printAvailable) invokePrint();
        return;
      }
      if (e.ctrlKey && (e.key === 'q' || e.key === 'Q')) {
        e.preventDefault();
        handleQuit();
        return;
      }
      if (e.key === 'F1') {
        e.preventDefault();
        navigate('/guida');
        return;
      }
      if (e.ctrlKey && (e.key === 't' || e.key === 'T')) {
        e.preventDefault();
        onToggleTheme();
        return;
      }
    };
    window.addEventListener('keydown', handleKeydown);
    return () => window.removeEventListener('keydown', handleKeydown);
  }, [navigate, printAvailable, invokePrint, onToggleTheme]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <AppMenuBar
        printEnabled={printAvailable}
        onPrint={invokePrint}
        onQuit={handleQuit}
        onNavigate={navigate}
        onToggleTheme={onToggleTheme}
      />
      <div style={{ display: 'flex', flex: 1, minHeight: 0 }}>
        <Navigator onNavigate={navigate} />
        <main style={{ flex: 1, overflow: 'auto', padding: 16 }}>
          <Routes>
            <Route path="/" element={<StartPage />} />
            <Route path="/archive" element={<ArchiveEmailPage />} />
            <Route path="/browser" element={<BrowserPage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/admin" element={<AdminPage />} />
            <Route path="/guida" element={<GuidaPage />} />
            <Route path="/about" element={<AboutPage />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

export function App(): React.ReactElement {
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [locked, setLocked] = useState(true);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    window.api?.invoke('credentials:is-encrypted').then((encrypted) => {
      if (!encrypted) setLocked(false);
      setChecking(false);
    }).catch(() => setChecking(false));
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    window.api?.invoke('settings:get', 'theme').then((saved) => {
      if (saved === 'light' || saved === 'dark') {
        setTheme(saved as 'dark' | 'light');
        document.documentElement.setAttribute('data-theme', saved as string);
      }
    }).catch(() => {});
  }, []);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next = prev === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      window.api?.invoke('settings:set', 'theme', next).catch(() => {});
      return next;
    });
  };

  if (checking) return <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>Caricamento...</div>;
  if (locked) return <UnlockDialog onUnlocked={() => setLocked(false)} />;

  return (
    <PrintRegistryProvider>
      <HashRouter>
        <AppShell onToggleTheme={toggleTheme} />
      </HashRouter>
    </PrintRegistryProvider>
  );
}
```

Key changes vs. the original file:
- `PrintRegistryProvider` wraps `HashRouter`.
- The old inline `keydown` effect that only handled `Ctrl+T` is gone; `AppShell` owns all keybinds so it can reach `usePrintRegistry()`.
- Theme toggling is hoisted into a `toggleTheme` callback on `App` and passed down as a prop so that both the keybind and the menu use the same function.
- The layout is a column: menu bar on top, Navigator + main underneath.

- [ ] **Step 2: Type-check**

Run: `cd mailstore-electron && npm run typecheck`
Expected: no errors.

- [ ] **Step 3: Run the full test suite**

Run: `cd mailstore-electron && npm test -- --run`
Expected: all tests (including the new `app-menu-bar` suite and existing suites) pass.

If a pre-existing test that renders `<App>` fails because it doesn't mock `window.api` or `PrintRegistryProvider`, update that test minimally (mock `window.api.invoke` to return a resolved promise). Do not alter unrelated tests.

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/src/renderer/App.tsx
git commit -m "feat(app): render AppMenuBar and wire global menu shortcuts"
```

---

## Task 9: Manual smoke test and final verification

**Files:** (none modified — verification only)

- [ ] **Step 1: Start the dev environment**

In one terminal: `cd mailstore-electron && npm run dev:renderer` (starts Vite).
In another terminal: `cd mailstore-electron && npm run dev:main` (starts Electron).

Use whichever combined script exists if present (check `package.json` scripts).

- [ ] **Step 2: Verify default menu is gone**

The Electron window should NOT show File / Edit / View / Window / Help at the top (neither as a native window menu on Linux nor as an in-window row).

- [ ] **Step 3: Verify the custom bar renders**

A 28px-tall bar with "File" and "Aiuto" labels sits at the very top of the window. Clicking "File" shows Stampa (disabled at first), a separator, and Esci. Clicking "Aiuto" shows Guida utente, separator, Informazioni, Cambia tema.

- [ ] **Step 4: Test every action**

| Action | Expectation |
|---|---|
| Click Aiuto → Guida utente | Navigates to the Guida page |
| Click Aiuto → Informazioni | Navigates to the About page |
| Click Aiuto → Cambia tema | Theme toggles dark ↔ light |
| Press `F1` | Navigates to Guida |
| Press `Ctrl+T` | Toggles theme |
| Open Sfoglia Archivio, select a message, click File → Stampa | Print dialog for that message opens |
| With a message selected, press `Ctrl+P` | Same print dialog opens |
| Deselect or go to a page without a preview, open File | Stampa is greyed out; `Ctrl+P` is a no-op |
| Click File → Esci | Application quits |
| Press `Ctrl+Q` | Application quits |
| Open a dropdown and click outside | Dropdown closes |
| Open a dropdown and press Escape | Dropdown closes |

- [ ] **Step 5: Final build and test**

```bash
cd mailstore-electron
npm run build
npm test -- --run
```

Expected: build succeeds, all tests pass.

- [ ] **Step 6: Commit any fix-ups from smoke testing**

If the smoke tests reveal issues, fix them (following TDD: add a failing unit test first when possible) and commit each fix as its own commit with a descriptive message. If no issues, no commit is needed for this step.

---

## Self-Review Checklist (pre-execution)

**Spec coverage:** every spec section has a task:
- Remove default menu → Task 1
- Menu structure (File/Aiuto with exact items & shortcuts) → Task 4 (tests) + Task 5 (implementation)
- `AppMenuBar` component, styling, a11y → Task 5
- `PrintRegistry` context → Task 2
- Per-page registration → Tasks 6 (Search) + 7 (Preview panel)
- App layout restructure + global shortcuts + quit IPC → Tasks 1 + 8
- Testing (11 named cases) → Task 4
- Manual smoke + edge cases → Task 9

**Deviation logged:** The event-based `onPrintAvailableChanged` path is replaced with imperative `forwardRef` + page-local state, documented in the header of this plan.

**Type consistency:** `MessagePreviewHandle`, `AppMenuBarProps`, `PrintRegistry` names are consistent across Tasks 2–8. `invokePrint` / `setAvailable` / `registerHandler` names match between the context module and every consumer.

**Out of scope (YAGNI) — deliberately not implemented:**
- Arrow-key navigation inside dropdowns
- Alt mnemonics
- Submenus
- macOS-specific global menu bar placement
