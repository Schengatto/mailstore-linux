import React, { useState } from 'react';
import { useIpc, useIpcMutation } from '../hooks/useIpc';
import { ProviderCard } from '../components/ProviderCard';
import { AccountWizard } from '../components/AccountWizard';
import { SyncProgressDialog } from '../components/SyncProgressDialog';
import type { Provider, Account } from '@shared/types';

export function ArchiveEmailPage(): React.ReactElement {
  const { data: providers } = useIpc<Provider[]>('providers:list');
  const { data: accounts, refetch: refetchAccounts } = useIpc<Account[]>('accounts:list');
  const { mutate: deleteAccount } = useIpcMutation('accounts:delete');

  const [wizardProvider, setWizardProvider] = useState<Provider | null>(null);
  const [editAccountId, setEditAccountId] = useState<number | undefined>();
  const [syncingAccountId, setSyncingAccountId] = useState<number | null>(null);

  const handleSync = (accountId: number) => {
    setSyncingAccountId(accountId);
  };

  const handleSyncDialogClose = () => {
    setSyncingAccountId(null);
    refetchAccounts();
  };

  const handleDelete = async (accountId: number) => {
    if (!confirm('Eliminare questo account?')) return;
    await deleteAccount(accountId);
    refetchAccounts();
  };

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Archivia Email</h2>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginBottom: 24 }}>
        {(providers ?? []).map((p) => (
          <ProviderCard key={p.id} provider={p} onClick={() => { setWizardProvider(p); setEditAccountId(undefined); }} />
        ))}
      </div>
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr style={{ borderBottom: '1px solid var(--border)', textAlign: 'left' }}>
            <th style={{ padding: 8 }}>Account</th>
            <th style={{ padding: 8 }}>Provider</th>
            <th style={{ padding: 8 }}>Username</th>
            <th style={{ padding: 8 }}>Ultima sincronizzazione</th>
            <th style={{ padding: 8 }}>Azioni</th>
          </tr>
        </thead>
        <tbody>
          {(accounts ?? []).map((a: any) => (
            <tr key={a.id} style={{ borderBottom: '1px solid var(--border)' }}>
              <td style={{ padding: 8 }}>{a.display_name}</td>
              <td style={{ padding: 8 }}>{a.provider_id}</td>
              <td style={{ padding: 8 }}>{a.username}</td>
              <td style={{ padding: 8 }}>{a.last_sync_at ? new Date(a.last_sync_at * 1000).toLocaleString('it-IT') : 'Mai'}</td>
              <td style={{ padding: 8, display: 'flex', gap: 4 }}>
                <button className="btn" onClick={() => handleSync(a.id)} disabled={syncingAccountId !== null}>{syncingAccountId === a.id ? 'Sincronizzando...' : 'Sincronizza'}</button>
                <button className="btn" onClick={() => { const provider = (providers ?? []).find((p) => p.id === a.provider_id); if (provider) { setWizardProvider(provider); setEditAccountId(a.id); } }}>Modifica</button>
                <button className="btn btn-danger" onClick={() => handleDelete(a.id)}>Elimina</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {syncingAccountId !== null && (
        <SyncProgressDialog accountId={syncingAccountId} onClose={handleSyncDialogClose} />
      )}
      {wizardProvider && (
        <AccountWizard provider={wizardProvider} editAccountId={editAccountId}
          onClose={() => setWizardProvider(null)} onSaved={() => { setWizardProvider(null); refetchAccounts(); }} />
      )}
    </div>
  );
}
