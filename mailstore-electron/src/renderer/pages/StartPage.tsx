import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useIpc } from '../hooks/useIpc';
import type { Account } from '@shared/types';

const browseTile = { path: '/browser', label: 'Sfoglia Archivio', icon: '📂', description: 'Esplora cartelle e messaggi' };
const baseTiles = [
  { path: '/archive', label: 'Archivia Email', icon: '📥', description: 'Aggiungi account e sincronizza' },
  { path: '/search', label: 'Cerca', icon: '🔍', description: 'Ricerca full-text nell\'archivio' },
  { path: '/admin', label: 'Strumenti', icon: '⚙️', description: 'Manutenzione e sicurezza' },
  { path: '/guida', label: 'Guida', icon: '📖', description: 'Guida utente' },
  { path: '/about', label: 'Info', icon: 'ℹ️', description: 'Informazioni sull\'app' },
];

export function StartPage(): React.ReactElement {
  const navigate = useNavigate();
  const { data: accounts } = useIpc<Account[]>('accounts:list');
  const hasArchive = (accounts ?? []).length > 0;
  const tiles = hasArchive ? [browseTile, ...baseTiles] : baseTiles;
  return (
    <div>
      <h1 style={{ marginBottom: 24 }}>MailStore Linux</h1>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 16 }}>
        {tiles.map((tile) => (
          <div key={tile.path} onClick={() => navigate(tile.path)}
            style={{ padding: 20, background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 8, cursor: 'pointer', textAlign: 'center' }}>
            <div style={{ fontSize: 32, marginBottom: 8 }}>{tile.icon}</div>
            <div style={{ fontWeight: 600, marginBottom: 4 }}>{tile.label}</div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{tile.description}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
