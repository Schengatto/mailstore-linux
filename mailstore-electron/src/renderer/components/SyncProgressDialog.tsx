import React, { useCallback, useEffect, useState } from 'react';
import type { SyncProgress, SyncStats } from '@shared/types';
import { useIpcEvent, useIpcMutation } from '../hooks/useIpc';

interface Props {
  accountId: number;
  onClose: () => void;
}

type Phase = 'running' | 'done' | 'error' | 'cancelling';

export function SyncProgressDialog({ accountId, onClose }: Props): React.ReactElement {
  const [progress, setProgress] = useState<SyncProgress | null>(null);
  const [phase, setPhase] = useState<Phase>('running');
  const [label, setLabel] = useState<string>('Avvio...');
  const [stats, setStats] = useState<SyncStats | null>(null);
  const { mutate: startSync } = useIpcMutation<SyncStats>('sync:start');
  const { mutate: cancelSync } = useIpcMutation('sync:cancel');

  useIpcEvent<SyncProgress>(
    'sync:progress',
    useCallback((p: SyncProgress) => {
      setProgress(p);
      setLabel(`Cartella: ${p.folderPath} (${p.current}/${p.total})`);
    }, []),
  );

  useIpcEvent<string>(
    'sync:status',
    useCallback((message: string) => {
      setLabel(message);
      setProgress(null);
    }, []),
  );

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const result = await startSync(accountId);
        if (cancelled) return;
        setStats(result);
        setPhase('done');
        setLabel(
          `Sincronizzazione completata.\nNuovi messaggi: ${result.messagesAdded}\nPlacements: ${result.placementsAdded}`,
        );
      } catch (err: unknown) {
        if (cancelled) return;
        setPhase('error');
        setLabel(`Errore: ${String(err)}`);
      }
    })();
    return () => {
      cancelled = true;
    };
    // Intentionally keyed only on accountId: the sync must start once per
    // account, not restart whenever the (stable) startSync identity changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [accountId]);

  const handleCancel = async () => {
    setPhase('cancelling');
    setLabel('Annullamento in corso...');
    try {
      await cancelSync();
    } catch {
      // ignore
    }
  };

  const determinate = progress && progress.total > 0;
  const percent = determinate ? Math.floor((progress!.current / progress!.total) * 100) : null;
  const title =
    phase === 'done' ? 'Sincronizzazione completata'
      : phase === 'error' ? 'Sincronizzazione fallita'
        : phase === 'cancelling' ? 'Annullamento sincronizzazione'
          : 'Sincronizzazione in corso';

  return (
    <div style={{
      position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1500,
    }}>
      <div style={{
        background: 'var(--bg-primary)', borderRadius: 8, padding: 24, width: 520,
        maxHeight: '80vh', overflow: 'auto', border: '1px solid var(--border)',
        color: 'var(--text-primary)',
      }}>
        <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 16 }}>
          {title}
        </div>
        <div style={{
          whiteSpace: 'pre-wrap', fontSize: 13, marginBottom: 12,
          color: phase === 'error' ? 'var(--danger)' : 'var(--text-primary)',
          minHeight: 40,
        }}>
          {label}
        </div>
        {phase === 'running' || phase === 'cancelling' ? (
          <div style={{ marginBottom: 16 }}>
            {determinate ? (
              <>
                <div style={{
                  width: '100%', height: 8, background: 'var(--bg-secondary)',
                  borderRadius: 4, overflow: 'hidden', border: '1px solid var(--border)',
                }}>
                  <div style={{
                    width: `${percent}%`, height: '100%', background: 'var(--accent)',
                    transition: 'width 0.2s',
                  }} />
                </div>
                <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>
                  {percent}%
                </div>
              </>
            ) : (
              <div style={{
                width: '100%', height: 8, background: 'var(--bg-secondary)',
                borderRadius: 4, overflow: 'hidden', border: '1px solid var(--border)',
                position: 'relative',
              }}>
                <div style={{
                  position: 'absolute', inset: 0, background: 'var(--accent)',
                  opacity: 0.4, animation: 'sync-indeterminate 1.2s infinite linear',
                }} />
              </div>
            )}
          </div>
        ) : null}
        {phase === 'done' && stats && stats.errors.length > 0 && (
          <div style={{
            fontSize: 12, color: 'var(--danger)', marginBottom: 12,
            maxHeight: 120, overflow: 'auto',
          }}>
            <div style={{ marginBottom: 4, fontWeight: 600 }}>Errori per cartella:</div>
            {stats.errors.slice(0, 10).map((e, i) => (
              <div key={i}>{e}</div>
            ))}
            {stats.errors.length > 10 && (
              <div>...e altri {stats.errors.length - 10}</div>
            )}
          </div>
        )}
        <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
          {phase === 'running' && (
            <button type="button" className="btn" onClick={handleCancel}>Annulla</button>
          )}
          {(phase === 'done' || phase === 'error') && (
            <button type="button" className="btn btn-primary" onClick={onClose}>Chiudi</button>
          )}
          {phase === 'cancelling' && (
            <button type="button" className="btn" disabled>Annullamento...</button>
          )}
        </div>
      </div>
      <style>{`
        @keyframes sync-indeterminate {
          0% { transform: translateX(-100%); }
          100% { transform: translateX(100%); }
        }
      `}</style>
    </div>
  );
}
