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
    e.preventDefault();
    if (!query.trim()) return;
    const res = await search(query.trim());
    setResults(res);
    setSelectedMessageId(null);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 48px)' }}>
      <form onSubmit={handleSearch} style={{ padding: '12px 0', display: 'flex', gap: 8 }}>
        <input value={query} onChange={(e) => setQuery(e.target.value)}
          placeholder="Cerca nell'archivio... (es. riunione AND mario)"
          style={{ flex: 1, padding: 8, background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text-primary)' }} />
        <button type="submit" className="btn btn-primary" disabled={loading}>{loading ? 'Cercando...' : 'Cerca'}</button>
      </form>
      <div style={{ display: 'flex', flex: 1, gap: 0 }}>
        <div style={{ width: 450, minWidth: 300, borderRight: '1px solid var(--border)', overflowY: 'auto' }}>
          {results.length === 0 ? (
            <div style={{ padding: 16, color: 'var(--text-muted)' }}>{query ? 'Nessun risultato' : 'Inserisci un termine di ricerca'}</div>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
              <tbody>
                {results.map((msg: any) => (
                  <tr key={msg.id} onClick={() => setSelectedMessageId(msg.id)}
                    style={{ cursor: 'pointer', borderBottom: '1px solid var(--border)',
                      background: msg.id === selectedMessageId ? 'var(--bg-selected)' : 'transparent' }}>
                    <td style={{ padding: '6px 8px' }}>
                      <div style={{ fontWeight: 500 }}>{msg.subject ?? '(senza oggetto)'}</div>
                      <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                        {msg.from_addr} — {msg.date_sent ? new Date(msg.date_sent * 1000).toLocaleDateString('it-IT') : ''}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
        <div style={{ flex: 1, minWidth: 300 }}><MessagePreview ref={previewRef} messageId={selectedMessageId} /></div>
      </div>
    </div>
  );
}
