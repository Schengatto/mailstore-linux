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
}

interface MenuState {
  x: number;
  y: number;
  folderId: number;
  folderPath: string;
}

function AccountNode({ account, selectedFolderId, onSelectFolder, onContextMenu, refreshToken }: {
  account: any;
  selectedFolderId: number | null;
  onSelectFolder: (folderId: number) => void;
  onContextMenu: (e: React.MouseEvent, folder: any) => void;
  refreshToken?: number;
}) {
  const { data: folders, refetch } = useIpc<Folder[]>('folders:list', account.id);
  useEffect(() => { refetch(); }, [refreshToken, refetch]);
  return (
    <div>
      <div style={{ padding: '4px 8px', fontWeight: 600, fontSize: 13 }}>{account.display_name || account.username}</div>
      {(folders ?? []).map((f: any) => (
        <div key={f.id} onClick={() => onSelectFolder(f.id)}
          onContextMenu={(e) => onContextMenu(e, f)}
          style={{ padding: '3px 8px 3px 24px', cursor: 'pointer', fontSize: 13,
            background: f.id === selectedFolderId ? 'var(--bg-selected)' : 'transparent',
            whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
          {f.path}
        </div>
      ))}
    </div>
  );
}

export function FolderTree({
  accounts, selectedFolderId, onSelectFolder,
  onDeleteFolderContents, onDeleteFolder, onRenameFolder, refreshToken,
}: Props): React.ReactElement {
  const [menu, setMenu] = useState<MenuState | null>(null);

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
    if (!menu || !onRenameFolder) return;
    const newPath = prompt('Nuovo nome della cartella:', menu.folderPath);
    setMenu(null);
    if (newPath && newPath.trim() && newPath !== menu.folderPath) {
      onRenameFolder(menu.folderId, newPath.trim());
    }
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
          refreshToken={refreshToken} />
      ))}
      {menu && (
        <div
          onClick={(e) => e.stopPropagation()}
          style={{
            position: 'fixed', top: menu.y, left: menu.x, zIndex: 1000,
            background: 'var(--bg-elevated, #2a2a2a)',
            border: '1px solid var(--border)',
            borderRadius: 4,
            boxShadow: '0 4px 12px rgba(0,0,0,0.3)',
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
        color: danger ? 'var(--danger, #e55)' : 'var(--text)',
        background: hover ? 'var(--bg-hover, rgba(255,255,255,0.08))' : 'transparent',
      }}
    >
      {label}
    </div>
  );
}
