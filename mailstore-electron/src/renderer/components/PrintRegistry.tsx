import React, { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';

export interface PrintRegistry {
  /** True when the currently-mounted preview has a printable message. */
  printAvailable: boolean;
  /** Called by pages/panels to advertise whether their preview can print. */
  setAvailable: (available: boolean) => void;
  /** Called by pages/panels to register (or clear) the current print handler. */
  registerHandler: (handler: (() => void) | null) => void;
  /** Called by AppMenuBar and the global Ctrl+P shortcut. No-op when nothing is registered. */
  invokePrint: () => void;
}

const Ctx = createContext<PrintRegistry | null>(null);

export function PrintRegistryProvider({ children }: { children: React.ReactNode }): React.ReactElement {
  const [printAvailable, setPrintAvailable] = useState(false);
  const handlerRef = useRef<(() => void) | null>(null);

  const setAvailable = useCallback((available: boolean) => {
    setPrintAvailable(available);
  }, []);

  const registerHandler = useCallback((handler: (() => void) | null) => {
    handlerRef.current = handler;
  }, []);

  const invokePrint = useCallback(() => {
    const h = handlerRef.current;
    if (h) h();
  }, []);

  const value = useMemo<PrintRegistry>(
    () => ({ printAvailable, setAvailable, registerHandler, invokePrint }),
    [printAvailable, setAvailable, registerHandler, invokePrint],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePrintRegistry(): PrintRegistry {
  const v = useContext(Ctx);
  if (!v) throw new Error('usePrintRegistry must be used inside <PrintRegistryProvider>');
  return v;
}
