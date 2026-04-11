import React from 'react';
import { MessageList } from '../../../components/MessageList';
import { useIpc } from '../../../hooks/useIpc';
import { useBrowserContext } from '../BrowserContext';
import type { Placement } from '@shared/types';

export function MessagesPanel(): React.ReactElement {
  const ctx = useBrowserContext();
  const { data: placements } = useIpc<Placement[]>(
    'messages:list-by-folder',
    ctx.selectedFolderId ?? -1,
    ctx.messagesRefreshToken,
  );

  if (!ctx.selectedFolderId) {
    return <div style={{ padding: 16, color: 'var(--text-muted)' }}>Seleziona una cartella</div>;
  }

  const handleOpenInWindow = (messageId: number) => {
    window.api.invoke('preview:open-window', messageId);
  };

  return (
    <MessageList
      placements={(placements ?? []) as any}
      selectedMessageId={ctx.selectedMessageId}
      onSelectMessage={(id) => ctx.setSelectedMessageId(id)}
      onOpenInWindow={handleOpenInWindow}
    />
  );
}
