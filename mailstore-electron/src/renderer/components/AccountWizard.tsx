import React, { useState, useEffect } from 'react';
import type { Provider } from '@shared/types';
import { useIpcMutation } from '../hooks/useIpc';

interface Props {
  provider: Provider;
  editAccountId?: number;
  onClose: () => void;
  onSaved: () => void;
}

export function AccountWizard({ provider, editAccountId, onClose, onSaved }: Props): React.ReactElement {
  const [displayName, setDisplayName] = useState(provider.displayName);
  // Pre-fill with provider preset but keep the field fully editable so the
  // user can override it (e.g. when the preset is wrong for their account).
  const [host, setHost] = useState(provider.imapHost ?? '');
  const [port, setPort] = useState(provider.imapPort);
  const [useSsl, setUseSsl] = useState(provider.useSsl);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const { mutate: createAccount } = useIpcMutation('accounts:create');
  const { mutate: updateAccount } = useIpcMutation('accounts:update');

  useEffect(() => {
    if (editAccountId) {
      window.api.invoke('accounts:get', editAccountId).then((account: any) => {
        if (account) {
          setDisplayName(account.display_name);
          setHost(account.host);
          setPort(account.port);
          setUseSsl(!!account.use_ssl);
          setUsername(account.username);
        }
      });
    }
  }, [editAccountId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      if (editAccountId) {
        await updateAccount(editAccountId, { displayName, host, port, useSsl, username });
      } else {
        await createAccount({ providerId: provider.id, displayName, host, port, useSsl, username, password });
      }
      onSaved();
    } catch (err: unknown) { setError(String(err)); }
  };

  const inputStyle = { width: '100%', padding: 8, marginTop: 4, background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text-primary)' };

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000 }}>
      <div style={{ background: 'var(--bg-primary)', borderRadius: 8, padding: 24, width: 420, maxHeight: '80vh', overflow: 'auto', border: '1px solid var(--border)' }}>
        <div style={{ background: provider.brandColor ?? 'var(--accent)', margin: '-24px -24px 16px', padding: 16, borderRadius: '8px 8px 0 0', color: '#fff', fontWeight: 600, fontSize: 16 }}>
          {editAccountId ? 'Modifica' : 'Nuovo'} Account — {provider.displayName}
        </div>
        <form onSubmit={handleSubmit}>
          <label style={{ display: 'block', marginBottom: 12 }}>
            <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Nome visualizzato</span>
            <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} style={inputStyle} />
          </label>
          <label style={{ display: 'block', marginBottom: 12 }}>
            <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Server IMAP</span>
            <input
              value={host}
              onChange={(e) => setHost(e.target.value)}
              required
              style={inputStyle}
            />
          </label>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
            <label style={{ flex: 1 }}>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Porta</span>
              <input
                type="number"
                value={port}
                onChange={(e) => setPort(Number(e.target.value))}
                required
                style={inputStyle}
              />
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, paddingTop: 18 }}>
              <input type="checkbox" checked={useSsl} onChange={(e) => setUseSsl(e.target.checked)} />
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>SSL/TLS</span>
            </label>
          </div>
          <label style={{ display: 'block', marginBottom: 12 }}>
            <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{provider.authType === 'app_password' ? 'Email' : 'Username'}</span>
            <input value={username} onChange={(e) => setUsername(e.target.value)} required style={inputStyle} />
          </label>
          {!editAccountId && (
            <label style={{ display: 'block', marginBottom: 12 }}>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{provider.authType === 'app_password' ? 'App Password' : 'Password'}</span>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required style={inputStyle} />
            </label>
          )}
          {error && <div style={{ color: 'var(--danger)', marginBottom: 12, fontSize: 13 }}>{error}</div>}
          <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
            <button type="button" className="btn" onClick={onClose}>Annulla</button>
            <button type="submit" className="btn btn-primary">{editAccountId ? 'Salva' : 'Aggiungi'}</button>
          </div>
        </form>
      </div>
    </div>
  );
}
