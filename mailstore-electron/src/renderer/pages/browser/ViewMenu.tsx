import React, { useState, useRef, useEffect } from 'react';
import type { DockviewContainerHandle, PanelId } from './DockviewContainer';
import { useBrowserContext } from './BrowserContext';

interface Props {
  dockRef: React.RefObject<DockviewContainerHandle>;
}

export function ViewMenu({ dockRef }: Props): React.ReactElement {
  const [open, setOpen] = useState(false);
  const ctx = useBrowserContext();
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handler = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [open]);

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
    <div ref={rootRef} style={{ position: 'relative', display: 'inline-block' }}>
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
