import React from 'react';
import type { Folder, Account } from '@shared/types';
import { useIpc } from '../hooks/useIpc';

interface Props {
  accounts: Account[];
  selectedFolderId: number | null;
  onSelectFolder: (folderId: number) => void;
  onDeleteFolderContents?: (folderId: number) => void;
}

function AccountNode({ account, selectedFolderId, onSelectFolder, onDeleteFolderContents }: {
  account: any; selectedFolderId: number | null;
  onSelectFolder: (folderId: number) => void; onDeleteFolderContents?: (folderId: number) => void;
}) {
  const { data: folders } = useIpc<Folder[]>('folders:list', account.id);
  return (
    <div>
      <div style={{ padding: '4px 8px', fontWeight: 600, fontSize: 13 }}>{account.display_name || account.username}</div>
      {(folders ?? []).map((f: any) => (
        <div key={f.id} onClick={() => onSelectFolder(f.id)}
          onContextMenu={(e) => { e.preventDefault(); if (onDeleteFolderContents && confirm(`Eliminare tutti i messaggi in "${f.path}"?`)) { onDeleteFolderContents(f.id); } }}
          style={{ padding: '3px 8px 3px 24px', cursor: 'pointer', fontSize: 13,
            background: f.id === selectedFolderId ? 'var(--bg-selected)' : 'transparent',
            whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
          {f.path}
        </div>
      ))}
    </div>
  );
}

export function FolderTree({ accounts, selectedFolderId, onSelectFolder, onDeleteFolderContents }: Props): React.ReactElement {
  return (
    <div style={{ overflowY: 'auto', height: '100%' }}>
      {accounts.map((a: any) => (
        <AccountNode key={a.id} account={a} selectedFolderId={selectedFolderId}
          onSelectFolder={onSelectFolder} onDeleteFolderContents={onDeleteFolderContents} />
      ))}
    </div>
  );
}
