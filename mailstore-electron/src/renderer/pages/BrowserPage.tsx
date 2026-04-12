import React, { useRef } from 'react';
import { BrowserProvider } from './browser/BrowserContext';
import { DockviewContainer, DockviewContainerHandle } from './browser/DockviewContainer';
import { ViewMenu } from './browser/ViewMenu';
import { SyncButton } from './browser/SyncButton';

export function BrowserPage(): React.ReactElement {
  const dockRef = useRef<DockviewContainerHandle>(null);

  return (
    <BrowserProvider>
      <div className="browser-dock" style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 48px)' }}>
        <div style={{ padding: '4px 8px', borderBottom: '1px solid var(--border)', display: 'flex', gap: 8 }}>
          <ViewMenu dockRef={dockRef} />
          <SyncButton />
        </div>
        <div style={{ flex: 1, minHeight: 0 }}>
          <DockviewContainer ref={dockRef} />
        </div>
      </div>
    </BrowserProvider>
  );
}
