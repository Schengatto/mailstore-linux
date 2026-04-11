import React, { useEffect, useState } from 'react';

export function GuidaPage(): React.ReactElement {
  const [html, setHtml] = useState('');

  useEffect(() => {
    import('marked').then(({ marked }) => {
      fetch('./GUIDA.md')
        .then((r) => r.text())
        .then((md) => setHtml(marked(md) as string))
        .catch(() => setHtml('<p>Guida non disponibile</p>'));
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
