import React, { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';
import { DockviewReact, themeAbyss } from 'dockview-react';
import type { DockviewApi, DockviewReadyEvent, IDockviewPanelProps, SerializedDockview } from 'dockview-react';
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
  const layoutSubRef = useRef<{ dispose: () => void } | null>(null);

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
      event.api.fromJSON(layout as SerializedDockview);
    } catch (err) {
      console.warn('Failed to apply saved layout; restoring default', err);
      localStorage.removeItem(LAYOUT_STORAGE_KEY);
      event.api.fromJSON(DEFAULT_LAYOUT);
    }
    layoutSubRef.current = event.api.onDidLayoutChange(scheduleSave);
  };

  useEffect(() => () => {
    layoutSubRef.current?.dispose();
    if (saveTimer.current !== null) window.clearTimeout(saveTimer.current);
  }, []);

  useImperativeHandle(ref, () => ({
    resetLayout: () => {
      localStorage.removeItem(LAYOUT_STORAGE_KEY);
      apiRef.current?.fromJSON(DEFAULT_LAYOUT);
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
      components={components as unknown as Record<string, React.FunctionComponent<IDockviewPanelProps>>}
      onReady={handleReady}
      theme={themeAbyss}
    />
  );
});

DockviewContainer.displayName = 'DockviewContainer';
