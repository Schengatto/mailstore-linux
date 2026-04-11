# Dockable Browser Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the fixed three-column layout of `BrowserPage` with a persistable IDE-style dock (dockview-react), and allow the preview to be detached into a separate Electron window.

**Architecture:** A new `DockviewContainer` hosts three panels (`folders`, `messages`, `preview`) wrapping existing components. A `BrowserContext` provides shared selection state to the panels. A main-process `PreviewWindowManager` creates/focuses detached `BrowserWindow`s keyed by messageId. Layout JSON is persisted to `localStorage` under `mailstore:browser-layout:v1`. Detached windows are pinned to a single messageId and do not follow main-window selection.

**Tech Stack:** React 18 + TypeScript, dockview-react, Electron 33, Vitest for tests.

**Spec:** `docs/superpowers/specs/2026-04-11-dockable-browser-layout-design.md`

---

## File Structure

**New files (renderer):**
- `mailstore-electron/src/renderer/pages/browser/BrowserContext.tsx` — shared selection state + actions.
- `mailstore-electron/src/renderer/pages/browser/DockviewContainer.tsx` — dockview wrapper, persistence, imperative API.
- `mailstore-electron/src/renderer/pages/browser/DEFAULT_LAYOUT.ts` — default dockview JSON constant.
- `mailstore-electron/src/renderer/pages/browser/panels/FoldersPanel.tsx`
- `mailstore-electron/src/renderer/pages/browser/panels/MessagesPanel.tsx`
- `mailstore-electron/src/renderer/pages/browser/panels/PreviewPanel.tsx`
- `mailstore-electron/src/renderer/pages/browser/ViewMenu.tsx` — dock control menu.
- `mailstore-electron/src/renderer/preview-window/PreviewWindowApp.tsx` — detached window root.
- `mailstore-electron/src/renderer/preview-window/index.tsx` — entry bootstrap for detached window.

**New files (main):**
- `mailstore-electron/src/main/windows/preview-window-manager.ts` — detached `BrowserWindow` manager.

**New test files:**
- `mailstore-electron/tests/unit/dockview-container.test.tsx`
- `mailstore-electron/tests/unit/preview-window-manager.test.ts`
- `mailstore-electron/tests/unit/browser-context.test.tsx`

**Modified files:**
- `mailstore-electron/src/renderer/pages/BrowserPage.tsx` — reduced to provider + container mount.
- `mailstore-electron/src/renderer/main.tsx` — detects `?mode=preview`, mounts alternate root.
- `mailstore-electron/src/renderer/components/MessagePreview.tsx` — pop-out button, hidden in detached mode.
- `mailstore-electron/src/renderer/components/MessageList.tsx` — right-click context menu.
- `mailstore-electron/src/main/ipc.ts` — new `preview:*` handlers.
- `mailstore-electron/src/main/index.ts` — wire `PreviewWindowManager`, `before-quit` handler.
- `mailstore-electron/package.json` — add `dockview-react` dependency.

---

## Task 1: Install dockview-react

**Files:**
- Modify: `mailstore-electron/package.json`

- [ ] **Step 1: Add dependency**

Run from `mailstore-electron/`:
```bash
npm install dockview-react@^4
```
Expected: `dockview-react` appears in `dependencies` of `package.json`.

- [ ] **Step 2: Verify install**

Run:
```bash
npm ls dockview-react
```
Expected: shows dockview-react version without UNMET errors.

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/package.json mailstore-electron/package-lock.json
git commit -m "chore: add dockview-react dependency"
```

---

## Task 2: Create BrowserContext

**Files:**
- Create: `mailstore-electron/src/renderer/pages/browser/BrowserContext.tsx`
- Test: `mailstore-electron/tests/unit/browser-context.test.tsx`

- [ ] **Step 1: Write the failing test**

Create `mailstore-electron/tests/unit/browser-context.test.tsx`:

```tsx
import { describe, it, expect } from 'vitest';
import { render, screen, act } from '@testing-library/react';
import React from 'react';
import { BrowserProvider, useBrowserContext } from '../../src/renderer/pages/browser/BrowserContext';

function Probe(): React.ReactElement {
  const ctx = useBrowserContext();
  return (
    <div>
      <span data-testid="folder">{String(ctx.selectedFolderId)}</span>
      <span data-testid="message">{String(ctx.selectedMessageId)}</span>
      <button onClick={() => ctx.setSelectedFolderId(42)}>set-folder</button>
      <button onClick={() => ctx.setSelectedMessageId(7)}>set-message</button>
    </div>
  );
}

describe('BrowserContext', () => {
  it('exposes null selection by default and updates via setters', () => {
    render(
      <BrowserProvider>
        <Probe />
      </BrowserProvider>,
    );
    expect(screen.getByTestId('folder').textContent).toBe('null');
    expect(screen.getByTestId('message').textContent).toBe('null');

    act(() => { screen.getByText('set-folder').click(); });
    expect(screen.getByTestId('folder').textContent).toBe('42');

    act(() => { screen.getByText('set-message').click(); });
    expect(screen.getByTestId('message').textContent).toBe('7');
  });

  it('throws if useBrowserContext is used outside provider', () => {
    const orig = console.error;
    console.error = () => {};
    try {
      expect(() => render(<Probe />)).toThrow(/BrowserProvider/);
    } finally {
      console.error = orig;
    }
  });
});
```

- [ ] **Step 2: Run test, verify failure**

Run from `mailstore-electron/`:
```bash
npx vitest run tests/unit/browser-context.test.tsx
```
Expected: FAIL — module `BrowserContext` not found.

- [ ] **Step 3: Implement BrowserContext**

Create `mailstore-electron/src/renderer/pages/browser/BrowserContext.tsx`:

```tsx
import React, { createContext, useContext, useMemo, useState } from 'react';

export interface BrowserContextValue {
  selectedFolderId: number | null;
  selectedMessageId: number | null;
  foldersRefreshToken: number;
  setSelectedFolderId: (id: number | null) => void;
  setSelectedMessageId: (id: number | null) => void;
  bumpFoldersRefresh: () => void;
}

const Ctx = createContext<BrowserContextValue | null>(null);

export function BrowserProvider({ children }: { children: React.ReactNode }): React.ReactElement {
  const [selectedFolderId, setSelectedFolderId] = useState<number | null>(null);
  const [selectedMessageId, setSelectedMessageId] = useState<number | null>(null);
  const [foldersRefreshToken, setFoldersRefreshToken] = useState(0);

  const value = useMemo<BrowserContextValue>(() => ({
    selectedFolderId,
    selectedMessageId,
    foldersRefreshToken,
    setSelectedFolderId: (id) => {
      setSelectedFolderId(id);
      setSelectedMessageId(null);
    },
    setSelectedMessageId,
    bumpFoldersRefresh: () => setFoldersRefreshToken((t) => t + 1),
  }), [selectedFolderId, selectedMessageId, foldersRefreshToken]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useBrowserContext(): BrowserContextValue {
  const v = useContext(Ctx);
  if (!v) throw new Error('useBrowserContext must be used inside <BrowserProvider>');
  return v;
}
```

- [ ] **Step 4: Adjust test for folder setter clearing message**

The real setter clears message selection when folder changes. Update the test assertions for the folder click to also verify message resets:

Replace the "set-folder" act block with:
```tsx
act(() => { screen.getByText('set-message').click(); });
expect(screen.getByTestId('message').textContent).toBe('7');

act(() => { screen.getByText('set-folder').click(); });
expect(screen.getByTestId('folder').textContent).toBe('42');
expect(screen.getByTestId('message').textContent).toBe('null');
```

(Remove the earlier solo set-folder block so the sequence is message-first then folder.)

- [ ] **Step 5: Run tests, verify pass**

```bash
npx vitest run tests/unit/browser-context.test.tsx
```
Expected: both tests PASS.

- [ ] **Step 6: Commit**

```bash
git add mailstore-electron/src/renderer/pages/browser/BrowserContext.tsx \
        mailstore-electron/tests/unit/browser-context.test.tsx
git commit -m "feat(browser): add BrowserContext for shared selection state"
```

---

## Task 3: Define the default dockview layout

**Files:**
- Create: `mailstore-electron/src/renderer/pages/browser/DEFAULT_LAYOUT.ts`

- [ ] **Step 1: Create the constant**

Create `mailstore-electron/src/renderer/pages/browser/DEFAULT_LAYOUT.ts`:

```ts
// Serialized dockview layout: folders (20%) | messages (35%) | preview (45%),
// three panels in a single horizontal split, all visible, no tabs.
// Shape mirrors dockview's SerializedDockview (toJSON/fromJSON format).
export const LAYOUT_STORAGE_KEY = 'mailstore:browser-layout:v1';

export const DEFAULT_LAYOUT = {
  grid: {
    root: {
      type: 'branch',
      data: [
        { type: 'leaf', data: { views: ['folders'], activeView: 'folders', id: '1' }, size: 20 },
        { type: 'leaf', data: { views: ['messages'], activeView: 'messages', id: '2' }, size: 35 },
        { type: 'leaf', data: { views: ['preview'], activeView: 'preview', id: '3' }, size: 45 },
      ],
      size: 100,
    },
    width: 100,
    height: 100,
    orientation: 'HORIZONTAL',
  },
  panels: {
    folders: { id: 'folders', contentComponent: 'folders', title: 'Cartelle' },
    messages: { id: 'messages', contentComponent: 'messages', title: 'Messaggi' },
    preview: { id: 'preview', contentComponent: 'preview', title: 'Anteprima' },
  },
  activeGroup: '1',
} as const;
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/renderer/pages/browser/DEFAULT_LAYOUT.ts
git commit -m "feat(browser): add default dockview layout constant"
```

---

## Task 4: Create panel wrappers

**Files:**
- Create: `mailstore-electron/src/renderer/pages/browser/panels/FoldersPanel.tsx`
- Create: `mailstore-electron/src/renderer/pages/browser/panels/MessagesPanel.tsx`
- Create: `mailstore-electron/src/renderer/pages/browser/panels/PreviewPanel.tsx`

- [ ] **Step 1: Create FoldersPanel**

Create `mailstore-electron/src/renderer/pages/browser/panels/FoldersPanel.tsx`:

```tsx
import React from 'react';
import { FolderTree } from '../../../components/FolderTree';
import { useIpc, useIpcMutation } from '../../../hooks/useIpc';
import { useBrowserContext } from '../BrowserContext';
import type { Account } from '@shared/types';

export function FoldersPanel(): React.ReactElement {
  const { data: accounts } = useIpc<Account[]>('accounts:list');
  const ctx = useBrowserContext();
  const { mutate: deleteFolderContents } = useIpcMutation<number>('messages:delete-folder');
  const { mutate: deleteFolder } = useIpcMutation<number>('folders:delete');
  const { mutate: renameFolder } = useIpcMutation<void>('folders:rename');

  const handleEmptyFolder = async (folderId: number) => {
    await deleteFolderContents(folderId);
    ctx.bumpFoldersRefresh();
  };

  const handleDeleteFolder = async (folderId: number) => {
    await deleteFolder(folderId);
    if (ctx.selectedFolderId === folderId) {
      ctx.setSelectedFolderId(null);
    }
    ctx.bumpFoldersRefresh();
  };

  const handleRenameFolder = async (folderId: number, newPath: string) => {
    try {
      await renameFolder(folderId, newPath);
      ctx.bumpFoldersRefresh();
    } catch (err) {
      alert(`Impossibile rinominare la cartella: ${String(err)}`);
    }
  };

  return (
    <FolderTree
      accounts={(accounts ?? []) as any}
      selectedFolderId={ctx.selectedFolderId}
      onSelectFolder={(id) => ctx.setSelectedFolderId(id)}
      onDeleteFolderContents={handleEmptyFolder}
      onDeleteFolder={handleDeleteFolder}
      onRenameFolder={handleRenameFolder}
      refreshToken={ctx.foldersRefreshToken}
    />
  );
}
```

- [ ] **Step 2: Create MessagesPanel**

Create `mailstore-electron/src/renderer/pages/browser/panels/MessagesPanel.tsx`:

```tsx
import React from 'react';
import { MessageList } from '../../../components/MessageList';
import { useIpc } from '../../../hooks/useIpc';
import { useBrowserContext } from '../BrowserContext';
import type { Placement } from '@shared/types';

export function MessagesPanel(): React.ReactElement {
  const ctx = useBrowserContext();
  const { data: placements } = useIpc<Placement[]>('messages:list-by-folder', ctx.selectedFolderId ?? -1);

  if (!ctx.selectedFolderId) {
    return <div style={{ padding: 16, color: 'var(--text-muted)' }}>Seleziona una cartella</div>;
  }

  const handleOpenInWindow = (messageId: number) => {
    window.api.invoke('preview:open-window', messageId);
  };

  return (
    <MessageList
      placements={(placements ?? []) as any}
      selectedMessageId={ctx.selectedMessageId}
      onSelectMessage={(id) => ctx.setSelectedMessageId(id)}
      onOpenInWindow={handleOpenInWindow}
    />
  );
}
```

- [ ] **Step 3: Create PreviewPanel**

Create `mailstore-electron/src/renderer/pages/browser/panels/PreviewPanel.tsx`:

```tsx
import React from 'react';
import { MessagePreview } from '../../../components/MessagePreview';
import { useIpcMutation } from '../../../hooks/useIpc';
import { useBrowserContext } from '../BrowserContext';

export function PreviewPanel(): React.ReactElement {
  const ctx = useBrowserContext();
  // Force list refresh after delete by bumping the folders refresh token
  // (the current placements query will re-run when the selected folder changes
  //  or the token changes via re-mount).
  return (
    <MessagePreview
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

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/src/renderer/pages/browser/panels/
git commit -m "feat(browser): add panel wrapper components"
```

---

## Task 5: DockviewContainer — failing test for layout persistence

**Files:**
- Test: `mailstore-electron/tests/unit/dockview-container.test.tsx`

- [ ] **Step 1: Write the failing test**

Create `mailstore-electron/tests/unit/dockview-container.test.tsx`:

```tsx
import { describe, it, expect, beforeEach, vi } from 'vitest';
import React from 'react';
import { render } from '@testing-library/react';

// Mock dockview-react: capture onReady so the test can drive the API.
const capturedOnReady: { fn: ((e: any) => void) | null } = { fn: null };
const mockApi = {
  fromJSON: vi.fn(),
  toJSON: vi.fn(() => ({ mock: true, ts: Date.now() })),
  onDidLayoutChange: vi.fn((cb: () => void) => {
    (mockApi as any)._layoutCb = cb;
    return { dispose: vi.fn() };
  }),
  getPanel: vi.fn(),
  addPanel: vi.fn(),
};
vi.mock('dockview-react', () => ({
  DockviewReact: (props: any) => {
    capturedOnReady.fn = props.onReady;
    return <div data-testid="dockview-mock" />;
  },
  themeAbyss: 'themeAbyss',
  themeLight: 'themeLight',
}));

import { DockviewContainer } from '../../src/renderer/pages/browser/DockviewContainer';
import { LAYOUT_STORAGE_KEY, DEFAULT_LAYOUT } from '../../src/renderer/pages/browser/DEFAULT_LAYOUT';

describe('DockviewContainer', () => {
  beforeEach(() => {
    localStorage.clear();
    capturedOnReady.fn = null;
    mockApi.fromJSON.mockClear();
    mockApi.toJSON.mockClear();
    mockApi.onDidLayoutChange.mockClear();
  });

  it('applies DEFAULT_LAYOUT when localStorage is empty', () => {
    render(<DockviewContainer />);
    capturedOnReady.fn!({ api: mockApi });
    expect(mockApi.fromJSON).toHaveBeenCalledWith(DEFAULT_LAYOUT);
  });

  it('applies saved layout from localStorage when present', () => {
    const saved = { foo: 'bar' };
    localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify(saved));
    render(<DockviewContainer />);
    capturedOnReady.fn!({ api: mockApi });
    expect(mockApi.fromJSON).toHaveBeenCalledWith(saved);
  });

  it('falls back to DEFAULT_LAYOUT when saved JSON is corrupt', () => {
    localStorage.setItem(LAYOUT_STORAGE_KEY, '{not json');
    render(<DockviewContainer />);
    capturedOnReady.fn!({ api: mockApi });
    expect(mockApi.fromJSON).toHaveBeenCalledWith(DEFAULT_LAYOUT);
    expect(localStorage.getItem(LAYOUT_STORAGE_KEY)).toBeNull();
  });

  it('persists layout on change (debounced)', async () => {
    vi.useFakeTimers();
    render(<DockviewContainer />);
    capturedOnReady.fn!({ api: mockApi });
    // Invoke the captured layout-change callback
    (mockApi as any)._layoutCb();
    (mockApi as any)._layoutCb();
    vi.advanceTimersByTime(350);
    expect(localStorage.getItem(LAYOUT_STORAGE_KEY)).not.toBeNull();
    expect(mockApi.toJSON).toHaveBeenCalled();
    vi.useRealTimers();
  });
});
```

- [ ] **Step 2: Run test, verify failure**

```bash
npx vitest run tests/unit/dockview-container.test.tsx
```
Expected: FAIL — module `DockviewContainer` not found.

---

## Task 6: Implement DockviewContainer

**Files:**
- Create: `mailstore-electron/src/renderer/pages/browser/DockviewContainer.tsx`

- [ ] **Step 1: Implement the component**

Create `mailstore-electron/src/renderer/pages/browser/DockviewContainer.tsx`:

```tsx
import React, { forwardRef, useImperativeHandle, useRef } from 'react';
import { DockviewReact, themeAbyss } from 'dockview-react';
import type { DockviewApi, DockviewReadyEvent } from 'dockview-react';
import { FoldersPanel } from './panels/FoldersPanel';
import { MessagesPanel } from './panels/MessagesPanel';
import { PreviewPanel } from './panels/PreviewPanel';
import { DEFAULT_LAYOUT, LAYOUT_STORAGE_KEY } from './DEFAULT_LAYOUT';

export type PanelId = 'folders' | 'messages' | 'preview';

const PANEL_TITLES: Record<PanelId, string> = {
  folders: 'Cartelle',
  messages: 'Messaggi',
  preview: 'Anteprima',
};

export interface DockviewContainerHandle {
  resetLayout: () => void;
  togglePanel: (id: PanelId) => void;
  focusPanel: (id: PanelId) => void;
}

const components = {
  folders: FoldersPanel,
  messages: MessagesPanel,
  preview: PreviewPanel,
};

function loadSavedLayout(): unknown {
  const raw = localStorage.getItem(LAYOUT_STORAGE_KEY);
  if (!raw) return DEFAULT_LAYOUT;
  try {
    return JSON.parse(raw);
  } catch {
    localStorage.removeItem(LAYOUT_STORAGE_KEY);
    return DEFAULT_LAYOUT;
  }
}

export const DockviewContainer = forwardRef<DockviewContainerHandle>((_props, ref) => {
  const apiRef = useRef<DockviewApi | null>(null);
  const saveTimer = useRef<number | null>(null);

  const scheduleSave = () => {
    if (saveTimer.current !== null) window.clearTimeout(saveTimer.current);
    saveTimer.current = window.setTimeout(() => {
      const api = apiRef.current;
      if (!api) return;
      try {
        localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify(api.toJSON()));
      } catch (err) {
        console.warn('Failed to persist dock layout', err);
      }
    }, 300);
  };

  const handleReady = (event: DockviewReadyEvent) => {
    apiRef.current = event.api;
    const layout = loadSavedLayout();
    try {
      event.api.fromJSON(layout as any);
    } catch (err) {
      console.warn('Failed to apply saved layout; restoring default', err);
      localStorage.removeItem(LAYOUT_STORAGE_KEY);
      event.api.fromJSON(DEFAULT_LAYOUT as any);
    }
    event.api.onDidLayoutChange(scheduleSave);
  };

  useImperativeHandle(ref, () => ({
    resetLayout: () => {
      localStorage.removeItem(LAYOUT_STORAGE_KEY);
      apiRef.current?.fromJSON(DEFAULT_LAYOUT as any);
    },
    togglePanel: (id) => {
      const api = apiRef.current;
      if (!api) return;
      const existing = api.getPanel(id);
      if (existing) {
        existing.api.close();
      } else {
        api.addPanel({
          id,
          component: id,
          title: PANEL_TITLES[id],
        });
      }
    },
    focusPanel: (id) => {
      apiRef.current?.getPanel(id)?.api.setActive();
    },
  }), []);

  return (
    <DockviewReact
      components={components as any}
      onReady={handleReady}
      theme={themeAbyss}
    />
  );
});

DockviewContainer.displayName = 'DockviewContainer';
```

- [ ] **Step 2: Run test, verify pass**

```bash
npx vitest run tests/unit/dockview-container.test.tsx
```
Expected: all four tests PASS.

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/renderer/pages/browser/DockviewContainer.tsx \
        mailstore-electron/tests/unit/dockview-container.test.tsx
git commit -m "feat(browser): add DockviewContainer with layout persistence"
```

---

## Task 7: Add ViewMenu

**Files:**
- Create: `mailstore-electron/src/renderer/pages/browser/ViewMenu.tsx`

- [ ] **Step 1: Create the menu component**

Create `mailstore-electron/src/renderer/pages/browser/ViewMenu.tsx`:

```tsx
import React, { useState } from 'react';
import type { DockviewContainerHandle, PanelId } from './DockviewContainer';
import { useBrowserContext } from './BrowserContext';

interface Props {
  dockRef: React.RefObject<DockviewContainerHandle>;
}

export function ViewMenu({ dockRef }: Props): React.ReactElement {
  const [open, setOpen] = useState(false);
  const ctx = useBrowserContext();

  const toggle = (id: PanelId) => { dockRef.current?.togglePanel(id); setOpen(false); };
  const reset = () => { dockRef.current?.resetLayout(); setOpen(false); };
  const popOut = () => {
    if (ctx.selectedMessageId) {
      window.api.invoke('preview:open-window', ctx.selectedMessageId);
    }
    setOpen(false);
  };
  const closeAll = () => { window.api.invoke('preview:close-all-windows'); setOpen(false); };

  return (
    <div style={{ position: 'relative', display: 'inline-block' }}>
      <button className="btn" onClick={() => setOpen((v) => !v)}>Visualizza ▾</button>
      {open && (
        <div style={{
          position: 'absolute', top: '100%', left: 0, minWidth: 260,
          background: 'var(--bg-primary)', border: '1px solid var(--border)',
          boxShadow: '0 4px 12px rgba(0,0,0,0.25)', zIndex: 1000,
          display: 'flex', flexDirection: 'column',
        }}>
          <button className="menu-item" onClick={reset}>Ripristina layout predefinito</button>
          <div style={{ borderTop: '1px solid var(--border)' }} />
          <button className="menu-item" onClick={() => toggle('folders')}>Mostra/Nascondi Cartelle</button>
          <button className="menu-item" onClick={() => toggle('messages')}>Mostra/Nascondi Lista</button>
          <button className="menu-item" onClick={() => toggle('preview')}>Mostra/Nascondi Anteprima</button>
          <div style={{ borderTop: '1px solid var(--border)' }} />
          <button className="menu-item" disabled={!ctx.selectedMessageId} onClick={popOut}>
            Apri anteprima in finestra separata
          </button>
          <button className="menu-item" onClick={closeAll}>Chiudi tutte le finestre staccate</button>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/renderer/pages/browser/ViewMenu.tsx
git commit -m "feat(browser): add ViewMenu for dock controls"
```

---

## Task 8: Rewrite BrowserPage using the new infrastructure

**Files:**
- Modify: `mailstore-electron/src/renderer/pages/BrowserPage.tsx`

- [ ] **Step 1: Rewrite the file**

Replace the entire contents of `mailstore-electron/src/renderer/pages/BrowserPage.tsx` with:

```tsx
import React, { useRef } from 'react';
import { BrowserProvider } from './browser/BrowserContext';
import { DockviewContainer, DockviewContainerHandle } from './browser/DockviewContainer';
import { ViewMenu } from './browser/ViewMenu';

export function BrowserPage(): React.ReactElement {
  const dockRef = useRef<DockviewContainerHandle>(null);

  return (
    <BrowserProvider>
      <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 48px)' }}>
        <div style={{ padding: '4px 8px', borderBottom: '1px solid var(--border)' }}>
          <ViewMenu dockRef={dockRef} />
        </div>
        <div style={{ flex: 1, minHeight: 0 }}>
          <DockviewContainer ref={dockRef} />
        </div>
      </div>
    </BrowserProvider>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/renderer/pages/BrowserPage.tsx
git commit -m "refactor(browser): mount DockviewContainer in BrowserPage"
```

---

## Task 9: Add pop-out button to MessagePreview

**Files:**
- Modify: `mailstore-electron/src/renderer/components/MessagePreview.tsx`

- [ ] **Step 1: Update props and toolbar**

Edit `mailstore-electron/src/renderer/components/MessagePreview.tsx`. Change the `Props` interface to:

```tsx
interface Props {
  messageId: number | null;
  onDeleted?: () => void;
  canPopOut?: boolean;
}
```

Update the function signature to destructure `canPopOut`:

```tsx
export function MessagePreview({ messageId, onDeleted, canPopOut }: Props): React.ReactElement {
```

Add the handler below `handleDelete`:

```tsx
const handlePopOut = () => {
  if (messageId) window.api.invoke('preview:open-window', messageId);
};
```

Replace the toolbar `<div>` (the one containing the Stampa and Elimina buttons) with:

```tsx
<div style={{ padding: '6px 12px', borderBottom: '1px solid var(--border)', display: 'flex', gap: 6 }}>
  <button className="btn" onClick={handlePrint}>Stampa</button>
  <button className="btn btn-danger" onClick={handleDelete}>Elimina</button>
  {canPopOut && (
    <button className="btn" title="Apri in finestra separata" onClick={handlePopOut}>↗</button>
  )}
</div>
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/renderer/components/MessagePreview.tsx
git commit -m "feat(preview): add pop-out button to preview toolbar"
```

---

## Task 10: Add context menu to MessageList

**Files:**
- Modify: `mailstore-electron/src/renderer/components/MessageList.tsx`

- [ ] **Step 1: Update props**

Edit the `Props` interface at the top of `MessageList.tsx`:

```tsx
interface Props {
  placements: Placement[];
  selectedMessageId: number | null;
  onSelectMessage: (messageId: number) => void;
  onOpenInWindow?: (messageId: number) => void;
}
```

Update the function signature:

```tsx
export function MessageList({ placements, selectedMessageId, onSelectMessage, onOpenInWindow }: Props): React.ReactElement {
```

- [ ] **Step 2: Add context-menu state and handler**

Immediately inside the function, before the `return`, add:

```tsx
const [menu, setMenu] = React.useState<{ x: number; y: number; messageId: number } | null>(null);

React.useEffect(() => {
  if (!menu) return;
  const close = () => setMenu(null);
  window.addEventListener('click', close);
  return () => window.removeEventListener('click', close);
}, [menu]);

const handleContext = (e: React.MouseEvent, messageId: number) => {
  e.preventDefault();
  setMenu({ x: e.clientX, y: e.clientY, messageId });
};
```

- [ ] **Step 3: Wire the row handler and render the menu**

Add `onContextMenu={(e) => handleContext(e, p.message_id)}` to the `<tr>` element.

Just before the closing `</div>` at the end of the return, add:

```tsx
{menu && (
  <div style={{
    position: 'fixed', top: menu.y, left: menu.x, zIndex: 2000,
    background: 'var(--bg-primary)', border: '1px solid var(--border)',
    boxShadow: '0 4px 12px rgba(0,0,0,0.25)', minWidth: 220,
  }}>
    <button className="menu-item" onClick={() => {
      onOpenInWindow?.(menu.messageId);
      setMenu(null);
    }}>Apri in finestra separata</button>
  </div>
)}
```

Wrap the top-level `<div>` if needed so both the table and the menu live under one parent.

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/src/renderer/components/MessageList.tsx
git commit -m "feat(browser): add context menu for pop-out on message list"
```

---

## Task 11: PreviewWindowManager — failing test

**Files:**
- Test: `mailstore-electron/tests/unit/preview-window-manager.test.ts`

- [ ] **Step 1: Write the failing test**

Create `mailstore-electron/tests/unit/preview-window-manager.test.ts`:

```ts
import { describe, it, expect, beforeEach, vi } from 'vitest';

const created: any[] = [];
class FakeBrowserWindow {
  public isDestroyed = false;
  public shownTimes = 0;
  public focusedTimes = 0;
  public closedTimes = 0;
  public listeners: Record<string, Array<() => void>> = {};
  public webContents = { on: vi.fn() };
  constructor(public opts: any) { created.push(this); }
  loadURL = vi.fn(async () => {});
  loadFile = vi.fn(async () => {});
  show() { this.shownTimes++; }
  focus() { this.focusedTimes++; }
  close() { this.closedTimes++; this.isDestroyed = true; (this.listeners['closed'] ?? []).forEach((fn) => fn()); }
  on(event: string, fn: () => void) { (this.listeners[event] ??= []).push(fn); }
}

vi.mock('electron', () => ({
  BrowserWindow: FakeBrowserWindow,
  app: { getAppPath: () => '/app' },
}));

import { PreviewWindowManager } from '../../src/main/windows/preview-window-manager';

describe('PreviewWindowManager', () => {
  beforeEach(() => {
    created.length = 0;
    delete process.env.VITE_DEV_SERVER_URL;
  });

  it('open() creates a new window for a new messageId', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    expect(created).toHaveLength(1);
    expect(created[0].loadFile).toHaveBeenCalled();
  });

  it('open() focuses existing window when called twice with same messageId', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    mgr.open(42);
    expect(created).toHaveLength(1);
    expect(created[0].focusedTimes).toBe(1);
    expect(created[0].shownTimes).toBe(1);
  });

  it('open() creates separate windows for different messageIds', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(1);
    mgr.open(2);
    expect(created).toHaveLength(2);
  });

  it('closeAll() closes every window and empties the map', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(1);
    mgr.open(2);
    mgr.closeAll();
    expect(created[0].closedTimes).toBe(1);
    expect(created[1].closedTimes).toBe(1);
    expect(mgr.count()).toBe(0);
  });

  it('uses dev URL when VITE_DEV_SERVER_URL is set', () => {
    process.env.VITE_DEV_SERVER_URL = 'http://localhost:5173';
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    expect(created[0].loadURL).toHaveBeenCalledWith(
      expect.stringContaining('mode=preview&messageId=42'),
    );
  });
});
```

- [ ] **Step 2: Run test, verify failure**

```bash
npx vitest run tests/unit/preview-window-manager.test.ts
```
Expected: FAIL — module `preview-window-manager` not found.

---

## Task 12: Implement PreviewWindowManager

**Files:**
- Create: `mailstore-electron/src/main/windows/preview-window-manager.ts`

- [ ] **Step 1: Implement the manager**

Create `mailstore-electron/src/main/windows/preview-window-manager.ts`:

```ts
import { BrowserWindow } from 'electron';
import path from 'path';

export class PreviewWindowManager {
  private windows = new Map<number, BrowserWindow>();

  constructor(private preloadPath: string) {}

  open(messageId: number): void {
    const existing = this.windows.get(messageId);
    if (existing && !existing.isDestroyed()) {
      existing.show();
      existing.focus();
      return;
    }

    const win = new BrowserWindow({
      width: 900,
      height: 700,
      title: 'Anteprima messaggio',
      webPreferences: {
        preload: this.preloadPath,
        contextIsolation: true,
        nodeIntegration: false,
      },
    });

    win.on('closed', () => { this.windows.delete(messageId); });

    const devUrl = process.env.VITE_DEV_SERVER_URL;
    if (devUrl) {
      void win.loadURL(`${devUrl}?mode=preview&messageId=${messageId}`);
    } else {
      void win.loadFile(
        path.join(__dirname, '../../renderer/index.html'),
        { search: `mode=preview&messageId=${messageId}` },
      );
    }

    this.windows.set(messageId, win);
  }

  closeAll(): void {
    for (const win of this.windows.values()) {
      if (!win.isDestroyed()) win.close();
    }
    this.windows.clear();
  }

  count(): number {
    return this.windows.size;
  }
}
```

- [ ] **Step 2: Run test, verify pass**

```bash
npx vitest run tests/unit/preview-window-manager.test.ts
```
Expected: all five tests PASS.

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/main/windows/preview-window-manager.ts \
        mailstore-electron/tests/unit/preview-window-manager.test.ts
git commit -m "feat(main): add PreviewWindowManager for detached preview windows"
```

---

## Task 13: Wire IPC handlers for preview windows

**Files:**
- Modify: `mailstore-electron/src/main/ipc.ts`

- [ ] **Step 1: Extend registerIpcHandlers signature**

At the top of `ipc.ts`, add the import:

```ts
import type { PreviewWindowManager } from './windows/preview-window-manager';
```

Change the signature of `registerIpcHandlers`:

```ts
export function registerIpcHandlers(
  archive: Archive,
  credentials: CredentialService,
  archiveService: ArchiveService,
  mainWindow: BrowserWindow,
  previewWindows: PreviewWindowManager,
): void {
```

- [ ] **Step 2: Add preview handlers**

Just before `void archiveService;` at the end of the function, add:

```ts
// ─── Preview Windows ───
ipcMain.handle('preview:open-window', (_e, messageId: number) => {
  previewWindows.open(messageId);
});
ipcMain.handle('preview:close-all-windows', () => {
  previewWindows.closeAll();
});
```

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/main/ipc.ts
git commit -m "feat(ipc): add preview window IPC handlers"
```

---

## Task 14: Wire PreviewWindowManager in main entry

**Files:**
- Modify: `mailstore-electron/src/main/index.ts`

- [ ] **Step 1: Update main/index.ts**

Replace the current contents of `mailstore-electron/src/main/index.ts` with:

```ts
import { app, BrowserWindow } from 'electron';
import path from 'path';
import { resolveDataDir } from './paths';
import { ArchiveService } from './services/archive-service';
import { CredentialService } from './services/credential-service';
import { registerIpcHandlers } from './ipc';
import { PreviewWindowManager } from './windows/preview-window-manager';

let mainWindow: BrowserWindow | null = null;
let previewWindows: PreviewWindowManager | null = null;

function createWindow(): void {
  const dataDir = resolveDataDir();
  const archiveService = new ArchiveService(dataDir);
  const credentials = new CredentialService(dataDir);

  const archive = archiveService.openOrCreate('default');

  const preloadPath = path.join(__dirname, '../preload/index.js');
  previewWindows = new PreviewWindowManager(preloadPath);

  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      preload: preloadPath,
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  registerIpcHandlers(archive, credentials, archiveService, mainWindow, previewWindows);

  if (process.env.NODE_ENV === 'development') {
    void mainWindow.loadURL('http://localhost:5173');
  } else {
    void mainWindow.loadFile(path.join(__dirname, '../../renderer/index.html'));
  }

  mainWindow.on('closed', () => {
    archive.close();
    mainWindow = null;
  });
}

app.whenReady().then(createWindow).catch((err) => {
  console.error('Failed to create window:', err);
  app.exit(1);
});

app.on('before-quit', () => {
  previewWindows?.closeAll();
});

app.on('window-all-closed', () => {
  app.quit();
});
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/main/index.ts
git commit -m "feat(main): wire PreviewWindowManager and before-quit cleanup"
```

---

## Task 15: Create PreviewWindowApp for detached windows

**Files:**
- Create: `mailstore-electron/src/renderer/preview-window/PreviewWindowApp.tsx`

- [ ] **Step 1: Implement the component**

Create `mailstore-electron/src/renderer/preview-window/PreviewWindowApp.tsx`:

```tsx
import React from 'react';
import { MessagePreview } from '../components/MessagePreview';

function getMessageIdFromSearch(): number | null {
  const params = new URLSearchParams(window.location.search);
  const raw = params.get('messageId');
  if (!raw) return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

export function PreviewWindowApp(): React.ReactElement {
  const messageId = getMessageIdFromSearch();

  if (messageId === null) {
    return (
      <div style={{ padding: 24, fontFamily: 'sans-serif' }}>
        Nessun messaggio da visualizzare.
      </div>
    );
  }

  return (
    <div style={{ height: '100vh', width: '100vw' }}>
      <MessagePreview
        messageId={messageId}
        onDeleted={() => window.close()}
      />
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/renderer/preview-window/PreviewWindowApp.tsx
git commit -m "feat(preview-window): add standalone PreviewWindowApp"
```

---

## Task 16: Route main.tsx based on mode query param

**Files:**
- Modify: `mailstore-electron/src/renderer/main.tsx`

- [ ] **Step 1: Replace main.tsx**

Replace the contents of `mailstore-electron/src/renderer/main.tsx` with:

```tsx
import React from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { PreviewWindowApp } from './preview-window/PreviewWindowApp';

const params = new URLSearchParams(window.location.search);
const mode = params.get('mode');

const root = createRoot(document.getElementById('root')!);
if (mode === 'preview') {
  root.render(<PreviewWindowApp />);
} else {
  root.render(<App />);
}
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/renderer/main.tsx
git commit -m "feat(renderer): route to PreviewWindowApp when mode=preview"
```

---

## Task 17: Typecheck and full build

**Files:** (build verification, no code changes)

- [ ] **Step 1: Run typecheck + build**

From `mailstore-electron/`:

```bash
npm run build
```
Expected: exits 0, no TS errors, `dist/main/` and `dist/renderer/` populated.

- [ ] **Step 2: Run full test suite**

```bash
npm test
```
Expected: all tests pass, including new ones (`browser-context`, `dockview-container`, `preview-window-manager`).

- [ ] **Step 3: Run lint**

```bash
npm run lint
```
Expected: no errors (warnings tolerable if pre-existing).

- [ ] **Step 4: Commit any lint fixes**

If lint required fixes:
```bash
git add -u mailstore-electron/
git commit -m "chore: fix lint after dockable layout implementation"
```

---

## Task 18: Manual smoke test checklist

**Files:** (manual verification, no code changes)

- [ ] **Step 1: Start the app in dev mode**

```bash
cd mailstore-electron && npm run dev
```

In a second shell:
```bash
cd mailstore-electron && npm run start
```

- [ ] **Step 2: Verify the default layout**

Navigate to "Sfoglia Archivio". Confirm three panels are visible left-to-right (folders, list, preview) at ~20/35/45 proportions.

- [ ] **Step 3: Verify persistence**

Drag a panel splitter to resize. Close the app entirely. Relaunch. Confirm the new sizes are preserved.

- [ ] **Step 4: Verify reset**

Open the Visualizza menu → click "Ripristina layout predefinito". Confirm panels snap back to 20/35/45.

- [ ] **Step 5: Verify panel toggles**

Visualizza menu → hide each panel in turn, then restore each. Confirm toggling works and layout remains sane.

- [ ] **Step 6: Verify pop-out (toolbar)**

Select a message. Click the ↗ button in the preview toolbar. Confirm a new OS window opens showing the same email.

- [ ] **Step 7: Verify pop-out (context menu)**

Right-click a message row in the list. Click "Apri in finestra separata". Confirm a new window opens.

- [ ] **Step 8: Verify duplicate pop-out**

Pop out the same message twice. Confirm only one window exists (the second call focuses the first).

- [ ] **Step 9: Verify inline preview stays active**

With a detached window open, click a different message in the list. Confirm the inline preview updates while the detached window keeps its original message.

- [ ] **Step 10: Verify close-all**

Open 2+ detached windows. Visualizza menu → "Chiudi tutte le finestre staccate". Confirm all close.

- [ ] **Step 11: Verify quit-with-detached**

Open a detached window. Quit the main app via File → Exit (or window close). Confirm the app terminates cleanly with no orphaned processes (`ps aux | grep electron`).

- [ ] **Step 12: Verify corrupted-layout recovery**

In DevTools console of the main window:
```js
localStorage.setItem('mailstore:browser-layout:v1', '{broken');
location.reload();
```
Confirm the app loads with the default layout and the key is cleared.

- [ ] **Step 13: Commit the plan as done**

No code changes; nothing to commit here unless the manual steps revealed a bug that required a fix.

---

## Notes

- **No database migrations** required.
- **No IPC channel for dev/prod URL** needed beyond the env var already used for the main window.
- **dockview-react version** is pinned to `^4` (latest as of 2026-04). If the published `themeAbyss` import name or layout JSON shape differs when the task runs, consult the live docs via context7 before adapting.
- **Detached windows share the preload script** (contextBridge's `window.api`) so they can call the same IPC channels as the main window. No renderer-to-renderer bridge required.
- **The plan keeps detached-window state minimal** (domanda 4 scelta A): no persistence of detached windows across restarts. If requirements change later, add a new task that serializes `previewWindows.getOpenIds()` on quit and restores on ready.
