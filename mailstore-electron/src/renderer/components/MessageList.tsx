import React from 'react';
import type { Placement } from '@shared/types';

interface Props {
  placements: Placement[];
  selectedMessageId: number | null;
  onSelectMessage: (messageId: number) => void;
  onOpenInWindow?: (messageId: number) => void;
}

function formatDate(ts: number | null): string {
  if (!ts) return '';
  return new Date(ts * 1000).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' });
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function MessageList({ placements, selectedMessageId, onSelectMessage, onOpenInWindow }: Props): React.ReactElement {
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

  return (
    <>
    <div style={{ overflowY: 'auto', height: '100%' }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
        <thead>
          <tr style={{ borderBottom: '1px solid var(--border)', position: 'sticky', top: 0, background: 'var(--bg-primary)' }}>
            <th style={{ padding: '6px 8px', textAlign: 'left' }}>Da</th>
            <th style={{ padding: '6px 8px', textAlign: 'left' }}>Oggetto</th>
            <th style={{ padding: '6px 8px', textAlign: 'left', width: 130 }}>Data</th>
            <th style={{ padding: '6px 8px', textAlign: 'right', width: 70 }}>Dim.</th>
          </tr>
        </thead>
        <tbody>
          {placements.map((p: any) => (
            <tr key={p.id} onClick={() => onSelectMessage(p.message_id)}
              onContextMenu={(e) => handleContext(e, p.message_id)}
              style={{ cursor: 'pointer', borderBottom: '1px solid var(--border)',
                background: p.message_id === selectedMessageId ? 'var(--bg-selected)' : 'transparent' }}>
              <td style={{ padding: '4px 8px', maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.from_addr ?? ''}</td>
              <td style={{ padding: '4px 8px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {p.has_attachments ? '📎 ' : ''}{p.subject ?? '(senza oggetto)'}
              </td>
              <td style={{ padding: '4px 8px' }}>{formatDate(p.date_sent)}</td>
              <td style={{ padding: '4px 8px', textAlign: 'right' }}>{formatSize(p.size_bytes)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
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
    </>
  );
}
