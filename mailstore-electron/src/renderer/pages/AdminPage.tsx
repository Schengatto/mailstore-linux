import React, { useState } from 'react';
import { useIpc, useIpcMutation } from '../hooks/useIpc';
import type { ArchiveStats } from '@shared/types';

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function AdminPage(): React.ReactElement {
  const { data: stats, refetch: refetchStats } = useIpc<ArchiveStats>('archive:stats');
  const { data: isEncrypted, refetch: refetchEncrypted } = useIpc<boolean>('credentials:is-encrypted');
  const { mutate: integrityCheck } = useIpcMutation<string[]>('archive:integrity-check');
  const { mutate: vacuum } = useIpcMutation('archive:vacuum');
  const { mutate: rebuildFts } = useIpcMutation('archive:rebuild-fts');
  const { mutate: setMaster } = useIpcMutation('credentials:set-master');
  const { mutate: changeMaster } = useIpcMutation('credentials:change-master');
  const { mutate: removeMaster } = useIpcMutation('credentials:remove-master');
  const [status, setStatus] = useState<string | null>(null);

  const handleIntegrity = async () => { setStatus('Verifica in corso...'); const result = await integrityCheck(); setStatus(result.every((r) => r === 'ok') ? 'Database integro' : `Problemi: ${result.join(', ')}`); };
  const handleVacuum = async () => { setStatus('Compattazione in corso...'); await vacuum(); setStatus('Compattazione completata'); refetchStats(); };
  const handleRebuildFts = async () => { setStatus('Ricostruzione indice in corso...'); await rebuildFts(); setStatus('Indice ricostruito'); };
  const handleSetMaster = async () => { const pw = prompt('Nuova master password:'); if (!pw) return; const c = prompt('Conferma master password:'); if (pw !== c) { alert('Le password non coincidono'); return; } await setMaster(pw); refetchEncrypted(); };
  const handleChangeMaster = async () => { const old = prompt('Master password attuale:'); if (!old) return; const pw = prompt('Nuova master password:'); if (!pw) return; await changeMaster(old, pw); alert('Master password cambiata'); };
  const handleRemoveMaster = async () => { const pw = prompt('Master password attuale:'); if (!pw) return; await removeMaster(pw); refetchEncrypted(); };

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Strumenti di Amministrazione</h2>
      {stats && (
        <div style={{ marginBottom: 24, padding: 16, background: 'var(--bg-secondary)', borderRadius: 8 }}>
          <h3 style={{ marginBottom: 8 }}>Statistiche Archivio</h3>
          <div>Account: {stats.totalAccounts}</div>
          <div>Cartelle: {stats.totalFolders}</div>
          <div>Messaggi: {stats.totalMessages}</div>
          <div>Posizionamenti: {stats.totalPlacements}</div>
          <div>Database: {formatBytes(stats.dbSizeBytes)}</div>
          <div>Blobs: {formatBytes(stats.blobsSizeBytes)}</div>
        </div>
      )}
      <div style={{ marginBottom: 24 }}>
        <h3 style={{ marginBottom: 8 }}>Manutenzione</h3>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button className="btn" onClick={handleIntegrity}>Verifica Integrità</button>
          <button className="btn" onClick={handleVacuum}>Compatta Database</button>
          <button className="btn" onClick={handleRebuildFts}>Ricostruisci Indice</button>
        </div>
        {status && <div style={{ marginTop: 8, fontSize: 13 }}>{status}</div>}
      </div>
      <div>
        <h3 style={{ marginBottom: 8 }}>Sicurezza</h3>
        <div style={{ marginBottom: 8 }}>Stato: {isEncrypted ? 'Credenziali crittografate' : 'Credenziali in chiaro'}</div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {!isEncrypted && <button className="btn btn-primary" onClick={handleSetMaster}>Imposta Master Password</button>}
          {isEncrypted && <button className="btn" onClick={handleChangeMaster}>Cambia Master Password</button>}
          {isEncrypted && <button className="btn btn-danger" onClick={handleRemoveMaster}>Rimuovi Master Password</button>}
        </div>
      </div>
    </div>
  );
}
