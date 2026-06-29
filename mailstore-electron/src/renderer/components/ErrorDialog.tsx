import React, { useCallback, useState } from 'react';
import { useIpcEvent } from '../hooks/useIpc';

interface ErrorEntry {
  channel: string;
  message: string;
  stack?: string;
  timestamp: number;
}

export function ErrorDialog(): React.ReactElement | null {
  const [errors, setErrors] = useState<ErrorEntry[]>([]);

  useIpcEvent<ErrorEntry>(
    'error:show',
    useCallback((entry: ErrorEntry) => {
      setErrors((prev) => [...prev, entry]);
    }, []),
  );

  if (errors.length === 0) return null;

  const dismiss = () => setErrors([]);

  return (
    <div style={{
      position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 2000,
    }}>
      <div style={{
        background: 'var(--bg-primary)', borderRadius: 8, padding: 24, width: 600,
        maxHeight: '80vh', display: 'flex', flexDirection: 'column',
        border: '1px solid var(--danger)', color: 'var(--text-primary)',
      }}>
        <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 16, color: 'var(--danger)' }}>
          Si è verificato un errore
        </div>
        <div style={{ flex: 1, overflowY: 'auto', marginBottom: 16 }}>
          {errors.map((err, i) => (
            <div key={`${err.timestamp}-${err.channel}-${i}`} style={{
              marginBottom: i < errors.length - 1 ? 12 : 0,
              padding: 12, background: 'var(--bg-secondary)', borderRadius: 6,
              border: '1px solid var(--border)',
            }}>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 4 }}>
                {new Date(err.timestamp).toLocaleString()} — {err.channel}
              </div>
              <div style={{ fontSize: 13, color: 'var(--danger)', marginBottom: err.stack ? 8 : 0 }}>
                {err.message}
              </div>
              {err.stack && (
                <pre style={{
                  fontSize: 11, color: 'var(--text-secondary)', margin: 0,
                  whiteSpace: 'pre-wrap', wordBreak: 'break-word',
                  maxHeight: 160, overflowY: 'auto',
                  padding: 8, background: 'var(--bg-tertiary)', borderRadius: 4,
                }}>
                  {err.stack}
                </pre>
              )}
            </div>
          ))}
        </div>
        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button type="button" className="btn btn-primary" onClick={dismiss}>Chiudi</button>
        </div>
      </div>
    </div>
  );
}
