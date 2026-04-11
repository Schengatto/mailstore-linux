import React, { useState } from 'react';
import { useIpcMutation } from '../hooks/useIpc';

interface Props { onUnlocked: () => void; }

export function UnlockDialog({ onUnlocked }: Props): React.ReactElement {
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const { mutate: unlock } = useIpcMutation<boolean>('credentials:unlock');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const ok = await unlock(password);
    if (ok) { onUnlocked(); } else { setError('Password errata'); setPassword(''); }
  };

  return (
    <div style={{ position: 'fixed', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg-primary)', zIndex: 2000 }}>
      <div style={{ padding: 32, background: 'var(--bg-secondary)', borderRadius: 12, border: '1px solid var(--border)', width: 360, textAlign: 'center' }}>
        <div style={{ fontSize: 32, marginBottom: 16 }}>🔒</div>
        <h2 style={{ marginBottom: 16 }}>MailStore Linux</h2>
        <p style={{ marginBottom: 16, color: 'var(--text-secondary)', fontSize: 13 }}>Inserisci la master password per sbloccare le credenziali</p>
        <form onSubmit={handleSubmit}>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Master password" autoFocus
            style={{ width: '100%', padding: 10, marginBottom: 12, background: 'var(--bg-primary)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text-primary)', fontSize: 14 }} />
          {error && <div style={{ color: 'var(--danger)', marginBottom: 12, fontSize: 13 }}>{error}</div>}
          <button type="submit" className="btn btn-primary" style={{ width: '100%', padding: 10 }}>Sblocca</button>
        </form>
      </div>
    </div>
  );
}
