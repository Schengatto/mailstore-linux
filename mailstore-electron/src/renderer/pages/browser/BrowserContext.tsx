import React, { createContext, useContext, useMemo, useState } from 'react';

export interface BrowserContextValue {
  selectedFolderId: number | null;
  selectedMessageId: number | null;
  foldersRefreshToken: number;
  messagesRefreshToken: number;
  setSelectedFolderId: (id: number | null) => void;
  setSelectedMessageId: (id: number | null) => void;
  bumpFoldersRefresh: () => void;
  bumpMessagesRefresh: () => void;
}

const Ctx = createContext<BrowserContextValue | null>(null);

export function BrowserProvider({ children }: { children: React.ReactNode }): React.ReactElement {
  const [selectedFolderId, setSelectedFolderId] = useState<number | null>(null);
  const [selectedMessageId, setSelectedMessageId] = useState<number | null>(null);
  const [foldersRefreshToken, setFoldersRefreshToken] = useState(0);
  const [messagesRefreshToken, setMessagesRefreshToken] = useState(0);

  const value = useMemo<BrowserContextValue>(() => ({
    selectedFolderId,
    selectedMessageId,
    foldersRefreshToken,
    messagesRefreshToken,
    setSelectedFolderId: (id) => {
      setSelectedFolderId(id);
      setSelectedMessageId(null);
    },
    setSelectedMessageId,
    bumpFoldersRefresh: () => setFoldersRefreshToken((t) => t + 1),
    bumpMessagesRefresh: () => setMessagesRefreshToken((t) => t + 1),
  }), [selectedFolderId, selectedMessageId, foldersRefreshToken, messagesRefreshToken]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useBrowserContext(): BrowserContextValue {
  const v = useContext(Ctx);
  if (!v) throw new Error('useBrowserContext must be used inside <BrowserProvider>');
  return v;
}
