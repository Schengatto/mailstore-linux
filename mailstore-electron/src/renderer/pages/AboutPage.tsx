import React from 'react';

export function AboutPage(): React.ReactElement {
  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Info</h2>
      <div style={{ padding: 16, background: 'var(--bg-secondary)', borderRadius: 8 }}>
        <h3>MailStore Linux</h3>
        <p style={{ marginTop: 8 }}>Versione 1.0.0</p>
        <p style={{ marginTop: 8, color: 'var(--text-secondary)' }}>
          Archiviatore email portatile per Linux. Sincronizza e conserva le tue email
          in un archivio locale, cercabile e sicuro.
        </p>
        <p style={{ marginTop: 16, fontSize: 12, color: 'var(--text-muted)' }}>Licenza: GPL-3.0-or-later</p>
      </div>
    </div>
  );
}
