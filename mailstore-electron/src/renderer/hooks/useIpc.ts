import { useState, useEffect, useCallback, useRef } from 'react';

declare global {
  interface Window {
    api: {
      invoke: (channel: string, ...args: unknown[]) => Promise<unknown>;
      on: (channel: string, callback: (...args: unknown[]) => void) => () => void;
    };
  }
}

export function useIpc<T>(channel: string, ...args: unknown[]): {
  data: T | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
} {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const argsRef = useRef(args);
  argsRef.current = args;

  const fetch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await window.api.invoke(channel, ...argsRef.current);
      setData(result as T);
    } catch (err: unknown) {
      setError(String(err));
    } finally {
      setLoading(false);
    }
  }, [channel]);

  // Serialise args to a stable key so the effect re-runs when arg *values*
  // change, not a new reference every render (which would loop forever when a
  // caller passes object/array args).
  const argsKey = JSON.stringify(args);
  useEffect(() => { fetch(); }, [fetch, argsKey]);

  return { data, loading, error, refetch: fetch };
}

export function useIpcMutation<T>(channel: string): {
  mutate: (...args: unknown[]) => Promise<T>;
  loading: boolean;
  error: string | null;
} {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mutate = useCallback(async (...args: unknown[]): Promise<T> => {
    setLoading(true);
    setError(null);
    try {
      const result = await window.api.invoke(channel, ...args);
      return result as T;
    } catch (err: unknown) {
      setError(String(err));
      throw err;
    } finally {
      setLoading(false);
    }
  }, [channel]);

  return { mutate, loading, error };
}

export function useIpcEvent<T>(channel: string, callback: (data: T) => void): void {
  useEffect(() => {
    const unsubscribe = window.api.on(channel, (...args: unknown[]) => {
      callback(args[0] as T);
    });
    return unsubscribe;
  }, [channel, callback]);
}
