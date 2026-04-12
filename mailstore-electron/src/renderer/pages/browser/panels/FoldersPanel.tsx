import React from 'react';
import { FolderTree } from '../../../components/FolderTree';
import { useIpc, useIpcMutation } from '../../../hooks/useIpc';
import { useBrowserContext } from '../BrowserContext';
import type { Account } from '@shared/types';

export function FoldersPanel(): React.ReactElement {
  const { data: accounts } = useIpc<Account[]>('accounts:list');
  const ctx = useBrowserContext();
  const { mutate: deleteFolderContents } = useIpcMutation<number>('messages:delete-folder');
  const { mutate: deleteFolder } = useIpcMutation<number>('folders:delete');
  const { mutate: renameFolder } = useIpcMutation<void>('folders:rename');

  const handleEmptyFolder = async (folderId: number) => {
    await deleteFolderContents(folderId);
    ctx.bumpFoldersRefresh();
    ctx.bumpMessagesRefresh();
  };

  const handleDeleteFolder = async (folderId: number) => {
    await deleteFolder(folderId);
    if (ctx.selectedFolderId === folderId) {
      ctx.setSelectedFolderId(null);
    }
    ctx.bumpFoldersRefresh();
  };

  const handleRenameFolder = async (folderId: number, newPath: string) => {
    try {
      await renameFolder(folderId, newPath);
      ctx.bumpFoldersRefresh();
    } catch (err) {
      alert(`Impossibile rinominare la cartella: ${String(err)}`);
    }
  };

  return (
    <FolderTree
      accounts={(accounts ?? []) as any}
      selectedFolderId={ctx.selectedFolderId}
      onSelectFolder={(id) => ctx.setSelectedFolderId(id)}
      onDeleteFolderContents={handleEmptyFolder}
      onDeleteFolder={handleDeleteFolder}
      onRenameFolder={handleRenameFolder}
      refreshToken={ctx.foldersRefreshToken}
      messagesRefreshToken={ctx.messagesRefreshToken}
    />
  );
}
