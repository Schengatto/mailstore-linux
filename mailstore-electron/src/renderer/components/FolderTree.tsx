import React, { useState, useEffect } from 'react';
import type { Folder, Account } from '@shared/types';
import { useIpc } from '../hooks/useIpc';

interface Props {
  accounts: Account[];
  selectedFolderId: number | null;
  onSelectFolder: (folderId: number) => void;
  onDeleteFolderContents?: (folderId: number) => void;
  onDeleteFolder?: (folderId: number) => void;
  onRenameFolder?: (folderId: number, newPath: string) => void;
  refreshToken?: number;
  messagesRefreshToken?: number;
}

interface MenuState {
  x: number;
  y: number;
  folderId: number;
  folderPath: string;
}

interface RenameState {
  folderId: number;
  currentPath: string;
}

function FolderNode({ folder, selected, onSelect, onContextMenu, messagesRefreshToken, renaming, onRenameSubmit, onRenameCancel }: {
  folder: Folder;
  selected: boolean;
  onSelect: () => void;
  onContextMenu: (e: React.MouseEvent) => void;
  messagesRefreshToken?: number;
  renaming?: boolean;
  onRenameSubmit?: (newPath: string) => void;
  onRenameCancel?: () => void;
}) {
  const { data: count, refetch } = useIpc<number>('folders:count-messages', folder.id, false);
  const [editValue, setEditValue] = useState(folder.path);
  useEffect(() => { refetch(); }, [messagesRefreshToken, refetch]);
  useEffect(() => { setEditValue(folder.path); }, [folder.path]);

  const commitRename = () => {
    const trimmed = editValue.trim();
    if (trimmed && trimmed !== folder.path) {
      onRenameSubmit?.(trimmed);
    } else {
      onRenameCancel?.();
    }
  };

  if (renaming) {
    return (
      <div style={{ padding: '2px 8px 2px 24px', fontSize: 13 }}>
        <input
          autoFocus
          value={editValue}
          onChange={(e) => setEditValue(e.target.value)}
          onBlur={commitRename}
          onKeyDown={(e) => {
            if (e.key === 'Enter') commitRename();
            if (e.key === 'Escape') onRenameCancel?.();
          }}
          style={{
            width: '100%', fontSize: 13, padding: '1px 4px',
            border: '1px solid var(--border)', borderRadius: 3,
            background: 'var(--bg-primary)', color: 'var(--text-primary)',
            outline: 'none', boxSizing: 'border-box',
          }}
        />
      </div>
    );
  }

  return (
    <div onClick={onSelect}
      onContextMenu={onContextMenu}
      style={{ padding: '3px 8px 3px 24px', cursor: 'pointer', fontSize: 13,
        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
        background: selected ? 'var(--bg-selected)' : 'transparent',
        whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
      <span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{folder.path}</span>
      {count != null && count > 0 && (
        <span style={{ marginLeft: 8, fontSize: 11, opacity: 0.7, flexShrink: 0 }}>{count}</span>
      )}
    </div>
  );
}

function AccountNode({ account, selectedFolderId, onSelectFolder, onContextMenu, refreshToken, messagesRefreshToken, renamingFolderId, onRenameSubmit, onRenameCancel }: {
  account: any;
  selectedFolderId: number | null;
  onSelectFolder: (folderId: number) => void;
  onContextMenu: (e: React.MouseEvent, folder: any) => void;
  refreshToken?: number;
  messagesRefreshToken?: number;
  renamingFolderId?: number | null;
  onRenameSubmit?: (folderId: number, newPath: string) => void;
  onRenameCancel?: () => void;
}) {
  const { data: folders, refetch } = useIpc<Folder[]>('folders:list', account.id);
  useEffect(() => { refetch(); }, [refreshToken, refetch]);
  return (
    <div>
      <div style={{ padding: '4px 8px', fontWeight: 600, fontSize: 13 }}>{account.display_name || account.username}</div>
      {(folders ?? []).map((f: any) => (
        <FolderNode key={f.id} folder={f} selected={f.id === selectedFolderId}
          onSelect={() => onSelectFolder(f.id)}
          onContextMenu={(e) => onContextMenu(e, f)}
          messagesRefreshToken={messagesRefreshToken}
          renaming={renamingFolderId === f.id}
          onRenameSubmit={(newPath) => onRenameSubmit?.(f.id, newPath)}
          onRenameCancel={onRenameCancel} />
      ))}
    </div>
  );
}

export function FolderTree({
  accounts, selectedFolderId, onSelectFolder,
  onDeleteFolderContents, onDeleteFolder, onRenameFolder, refreshToken, messagesRefreshToken,
}: Props): React.ReactElement {
  const [menu, setMenu] = useState<MenuState | null>(null);
  const [renaming, setRenaming] = useState<RenameState | null>(null);

  useEffect(() => {
    if (!menu) return;
    const close = () => setMenu(null);
    window.addEventListener('click', close);
    window.addEventListener('contextmenu', close, { capture: true });
    return () => {
      window.removeEventListener('click', close);
      window.removeEventListener('contextmenu', close, { capture: true } as any);
    };
  }, [menu]);

  const handleContextMenu = (e: React.MouseEvent, folder: any) => {
    e.preventDefault();
    e.stopPropagation();
    setMenu({ x: e.clientX, y: e.clientY, folderId: folder.id, folderPath: folder.path });
  };

  const handleRename = () => {
    if (!menu) return;
    setRenaming({ folderId: menu.folderId, currentPath: menu.folderPath });
    setMenu(null);
  };

  const handleRenameSubmit = (folderId: number, newPath: string) => {
    setRenaming(null);
    onRenameFolder?.(folderId, newPath);
  };

  const handleRenameCancel = () => {
    setRenaming(null);
  };

  const handleDelete = () => {
    if (!menu || !onDeleteFolder) return;
    const path = menu.folderPath;
    const id = menu.folderId;
    setMenu(null);
    if (confirm(`Eliminare la cartella "${path}" e tutti i suoi messaggi?`)) {
      onDeleteFolder(id);
    }
  };

  const handleEmpty = () => {
    if (!menu || !onDeleteFolderContents) return;
    const path = menu.folderPath;
    const id = menu.folderId;
    setMenu(null);
    if (confirm(`Eliminare tutti i messaggi in "${path}"?`)) {
      onDeleteFolderContents(id);
    }
  };

  return (
    <div style={{ overflowY: 'auto', height: '100%' }}>
      {accounts.map((a: any) => (
        <AccountNode key={a.id} account={a} selectedFolderId={selectedFolderId}
          onSelectFolder={onSelectFolder} onContextMenu={handleContextMenu}
          refreshToken={refreshToken} messagesRefreshToken={messagesRefreshToken}
          renamingFolderId={renaming?.folderId ?? null}
          onRenameSubmit={handleRenameSubmit}
          onRenameCancel={handleRenameCancel} />
      ))}
      {menu && (
        <div
          onClick={(e) => e.stopPropagation()}
          style={{
            position: 'fixed', top: menu.y, left: menu.x, zIndex: 1000,
            background: 'var(--bg-tertiary)',
            border: '1px solid var(--border)',
            borderRadius: 4,
            boxShadow: '0 4px 12px var(--shadow)',
            minWidth: 180,
            padding: '4px 0',
            fontSize: 13,
          }}
        >
          <MenuItem label="Rinomina cartella…" onClick={handleRename} />
          <MenuItem label="Svuota cartella" onClick={handleEmpty} />
          <MenuItem label="Elimina cartella" onClick={handleDelete} danger />
        </div>
      )}
    </div>
  );
}

function MenuItem({ label, onClick, danger }: { label: string; onClick: () => void; danger?: boolean }) {
  const [hover, setHover] = useState(false);
  return (
    <div
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      style={{
        padding: '6px 14px',
        cursor: 'pointer',
        color: danger ? 'var(--danger)' : 'var(--text-primary)',
        background: hover ? 'var(--bg-hover)' : 'transparent',
      }}
    >
      {label}
    </div>
  );
}
