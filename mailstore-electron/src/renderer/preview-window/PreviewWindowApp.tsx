import React, { useEffect } from 'react';
import { MessagePreview } from '../components/MessagePreview';

function getMessageIdFromSearch(): number | null {
  const params = new URLSearchParams(window.location.search);
  const raw = params.get('messageId');
  if (!raw) return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

export function PreviewWindowApp(): React.ReactElement {
  useEffect(() => {
    window.api?.invoke('settings:get', 'theme').then((saved: unknown) => {
      if (saved === 'light' || saved === 'dark') {
        document.documentElement.setAttribute('data-theme', saved);
      }
    }).catch(() => {});
  }, []);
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
