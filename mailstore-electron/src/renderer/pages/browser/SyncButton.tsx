import React, { useEffect, useRef, useState } from 'react';
import { useIpc } from '../../hooks/useIpc';
import { SyncProgressDialog } from '../../components/SyncProgressDialog';
import { useBrowserContext } from './BrowserContext';
import type { Account } from '@shared/types';

export function SyncButton(): React.ReactElement {
  const { data: accounts } = useIpc<Account[]>('accounts:list');
  const ctx = useBrowserContext();
  const [menuOpen, setMenuOpen] = useState(false);
  const [syncingAccountId, setSyncingAccountId] = useState<number | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const handler = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [menuOpen]);

  const startSync = (accountId: number) => {
    setMenuOpen(false);
    setSyncingAccountId(accountId);
  };

  const handleClick = () => {
    if (!accounts || accounts.length === 0) return;
    if (accounts.length === 1) {
      startSync(accounts[0].id);
    } else {
      setMenuOpen((v) => !v);
    }
  };

  const handleSyncClose = () => {
    setSyncingAccountId(null);
    ctx.bumpFoldersRefresh();
    ctx.bumpMessagesRefresh();
  };

  return (
    <>
      <div ref={rootRef} style={{ position: 'relative', display: 'inline-block' }}>
        <button
          className="btn"
          onClick={handleClick}
          disabled={!accounts || accounts.length === 0 || syncingAccountId !== null}
        >
          Sincronizza
        </button>
        {menuOpen && accounts && accounts.length > 1 && (
          <div style={{
            position: 'absolute', top: '100%', left: 0, minWidth: 220,
            background: 'var(--bg-primary)', border: '1px solid var(--border)',
            boxShadow: '0 4px 12px rgba(0,0,0,0.25)', zIndex: 1000,
            display: 'flex', flexDirection: 'column',
          }}>
            {accounts.map((a) => (
              <button key={a.id} className="menu-item" onClick={() => startSync(a.id)}>
                {a.displayName}
              </button>
            ))}
          </div>
        )}
      </div>
      {syncingAccountId !== null && (
        <SyncProgressDialog accountId={syncingAccountId} onClose={handleSyncClose} />
      )}
    </>
  );
}
