import React, { useEffect, useRef } from 'react';
import { MessagePreview, MessagePreviewHandle } from '../../../components/MessagePreview';
import { usePrintRegistry } from '../../../components/PrintRegistry';
import { useBrowserContext } from '../BrowserContext';

export function PreviewPanel(): React.ReactElement {
  const ctx = useBrowserContext();
  const previewRef = useRef<MessagePreviewHandle>(null);
  const { setAvailable, registerHandler } = usePrintRegistry();

  useEffect(() => {
    const hasMessage = ctx.selectedMessageId !== null;
    setAvailable(hasMessage);
    registerHandler(hasMessage ? () => previewRef.current?.print() : null);
    return () => {
      setAvailable(false);
      registerHandler(null);
    };
  }, [ctx.selectedMessageId, setAvailable, registerHandler]);

  return (
    <MessagePreview
      ref={previewRef}
      messageId={ctx.selectedMessageId}
      onDeleted={() => {
        ctx.setSelectedMessageId(null);
        ctx.bumpMessagesRefresh();
        ctx.bumpFoldersRefresh();
      }}
      canPopOut
    />
  );
}
