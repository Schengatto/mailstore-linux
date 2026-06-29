import React, { useEffect, useState, useRef, forwardRef, useImperativeHandle } from 'react';
import { buildSafeEmailDocument } from '../lib/sanitize-email';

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

/** Parse a JSON array field that may be malformed/null without throwing. */
function safeParseArray(value: unknown): string[] {
  if (typeof value !== 'string' || value === '') return [];
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export const MessagePreview = forwardRef<MessagePreviewHandle, Props>(function MessagePreview(
  { messageId, onDeleted, canPopOut },
  ref,
): React.ReactElement {
  const [content, setContent] = useState<MessageContent | null>(null);
  const [message, setMessage] = useState<any>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);

  useEffect(() => {
    if (!messageId) { setContent(null); setMessage(null); return; }
    window.api.invoke('messages:get', messageId).then((msg: any) => setMessage(msg));
    window.api.invoke('messages:get-content', messageId).then((c: any) => setContent(c));
  }, [messageId]);

  useEffect(() => {
    if (!iframeRef.current || !content) return;
    const doc = iframeRef.current.contentDocument;
    if (!doc) return;
    if (content.bodyHtml) { doc.open(); doc.write(buildSafeEmailDocument(content.bodyHtml)); doc.close(); }
    else { doc.open(); doc.write(`<pre style="white-space:pre-wrap;font-family:sans-serif;font-size:14px;">${escapeHtml(content.bodyText)}</pre>`); doc.close(); }
    const handleClick = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      const anchor = target.closest('a');
      if (anchor?.href) { e.preventDefault(); window.api.invoke('app:open-external', anchor.href); }
    };
    doc.addEventListener('click', handleClick);
    return () => doc.removeEventListener('click', handleClick);
  }, [content]);

  const handleOpenAttachment = (filename: string) => {
    if (messageId) window.api.invoke('app:open-attachment', messageId, filename);
  };

  const handleSaveAttachment = (filename: string) => {
    if (messageId) window.api.invoke('app:save-attachment', messageId, filename);
  };

  const handlePrint = () => {
    const win = iframeRef.current?.contentWindow;
    if (!win) return;
    try { win.focus(); win.print(); } catch { /* no-op */ }
  };

  useImperativeHandle(ref, () => ({
    print: () => handlePrint(),
  }), []);

  const handleDelete = async () => {
    if (!message?.content_hash) return;
    if (!confirm('Eliminare questa email dall\'archivio?')) return;
    await window.api.invoke('messages:delete', message.content_hash);
    onDeleted?.();
  };

  const handlePopOut = () => {
    if (messageId) window.api.invoke('preview:open-window', messageId);
  };

  if (!messageId || !message) return <div style={{ padding: 16, color: 'var(--text-muted)' }}>Seleziona un messaggio</div>;

  const toAddrs = safeParseArray(message.to_addrs);
  const ccAddrs = safeParseArray(message.cc_addrs);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{ padding: '6px 12px', borderBottom: '1px solid var(--border)', display: 'flex', gap: 6 }}>
        <button className="btn" onClick={handlePrint}>Stampa</button>
        <button className="btn btn-danger" onClick={handleDelete}>Elimina</button>
        {canPopOut && (
          <button className="btn" title="Apri in finestra separata" onClick={handlePopOut}>Finestra</button>
        )}
      </div>
      <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border)', fontSize: 13 }}>
        <div><strong>Da:</strong> {message.from_addr}</div>
        <div><strong>A:</strong> {toAddrs.join(', ')}</div>
        {ccAddrs.length > 0 && <div><strong>Cc:</strong> {ccAddrs.join(', ')}</div>}
        <div><strong>Oggetto:</strong> {message.subject ?? '(senza oggetto)'}</div>
        <div><strong>Data:</strong> {message.date_sent ? new Date(message.date_sent * 1000).toLocaleString('it-IT') : ''}</div>
      </div>
      <iframe ref={iframeRef} sandbox="allow-same-origin allow-modals" style={{ flex: 1, border: 'none', background: '#fff' }} />
      {content && content.attachments.length > 0 && (
        <div style={{ padding: '8px 12px', borderTop: '1px solid var(--border)', fontSize: 13 }}>
          <strong>Allegati:</strong>
          {content.attachments.map((att) => (
            <span key={att.filename} style={{ marginLeft: 8 }}>
              <span onClick={() => handleOpenAttachment(att.filename)}
                style={{ color: 'var(--accent)', cursor: 'pointer', textDecoration: 'underline' }}>{att.filename}</span>
              <button className="btn" style={{ marginLeft: 4, padding: '2px 6px', fontSize: 11 }}
                onClick={() => handleSaveAttachment(att.filename)}>Salva</button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
});
