import React, { useEffect, useState } from 'react';

export function GuidaPage(): React.ReactElement {
  const [html, setHtml] = useState('');

  useEffect(() => {
    import('marked').then(({ marked }) => {
      window.api.invoke('app:read-guide').then((result) => {
        const md = result as string | null;
        if (md) setHtml(marked(md) as string);
        else setHtml('<p>Guida non disponibile</p>');
      }).catch(() => setHtml('<p>Guida non disponibile</p>'));
    });
  }, []);

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Guida Utente</h2>
      <div style={{ padding: 16, background: 'var(--bg-secondary)', borderRadius: 8, lineHeight: 1.6 }}
        dangerouslySetInnerHTML={{ __html: html }} />
    </div>
  );
}
