import React from 'react';
import type { Provider } from '@shared/types';

interface Props {
  provider: Provider;
  onClick: () => void;
}

export function ProviderCard({ provider, onClick }: Props): React.ReactElement {
  return (
    <div onClick={onClick}
      style={{ padding: 16, background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 8,
        borderTop: `4px solid ${provider.brandColor ?? 'var(--accent)'}`, cursor: 'pointer', textAlign: 'center', minWidth: 140 }}>
      <div style={{ fontWeight: 600, fontSize: 15 }}>{provider.displayName}</div>
      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>
        {provider.authType === 'app_password' ? 'App Password' : 'Password'}
      </div>
    </div>
  );
}
