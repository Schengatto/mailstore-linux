import React, { useEffect, useRef, useState } from 'react';
import './../themes/app-menu-bar.css';

export interface AppMenuBarProps {
  printEnabled: boolean;
  onPrint: () => void;
  onQuit: () => void;
  onNavigate: (path: string) => void;
  onToggleTheme: () => void;
}

type OpenMenu = 'file' | 'aiuto' | null;

interface MenuItemDef {
  label: string;
  shortcut?: string;
  disabled?: boolean;
  separator?: false;
  onSelect: () => void;
}

interface SeparatorDef {
  separator: true;
}

type Entry = MenuItemDef | SeparatorDef;

export function AppMenuBar(props: AppMenuBarProps): React.ReactElement {
  const { printEnabled, onPrint, onQuit, onNavigate, onToggleTheme } = props;
  const [openMenu, setOpenMenu] = useState<OpenMenu>(null);
  const barRef = useRef<HTMLDivElement>(null);

  // Close on outside click.
  useEffect(() => {
    if (openMenu === null) return;
    const onMouseDown = (e: MouseEvent) => {
      if (barRef.current && !barRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
      }
    };
    document.addEventListener('mousedown', onMouseDown);
    return () => document.removeEventListener('mousedown', onMouseDown);
  }, [openMenu]);

  // Close on Escape.
  useEffect(() => {
    if (openMenu === null) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpenMenu(null);
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [openMenu]);

  const fileItems: Entry[] = [
    {
      label: 'Stampa',
      shortcut: 'Ctrl+P',
      disabled: !printEnabled,
      onSelect: () => {
        onPrint();
        setOpenMenu(null);
      },
    },
    { separator: true },
    {
      label: 'Esci',
      shortcut: 'Ctrl+Q',
      onSelect: () => {
        onQuit();
        setOpenMenu(null);
      },
    },
  ];

  const aiutoItems: Entry[] = [
    {
      label: 'Guida utente',
      shortcut: 'F1',
      onSelect: () => {
        onNavigate('/guida');
        setOpenMenu(null);
      },
    },
    { separator: true },
    {
      label: 'Informazioni',
      onSelect: () => {
        onNavigate('/about');
        setOpenMenu(null);
      },
    },
    {
      label: 'Cambia tema',
      shortcut: 'Ctrl+T',
      onSelect: () => {
        onToggleTheme();
        setOpenMenu(null);
      },
    },
  ];

  const toggleMenu = (name: Exclude<OpenMenu, null>) => {
    setOpenMenu((curr) => (curr === name ? null : name));
  };

  const keyActivate = (fn: () => void) => (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      fn();
    }
  };

  const renderDropdown = (name: string, items: Entry[]): React.ReactElement => (
    <div className="app-menu-dropdown" role="menu" aria-label={name}>
      {items.map((entry, i) => {
        if ('separator' in entry && entry.separator) {
          return <div key={`sep-${i}`} className="app-menu-separator" role="separator" />;
        }
        const item = entry as MenuItemDef;
        return (
          <div
            key={item.label}
            role="menuitem"
            tabIndex={item.disabled ? -1 : 0}
            aria-disabled={item.disabled ? 'true' : undefined}
            className={`app-menu-item${item.disabled ? ' is-disabled' : ''}`}
            onClick={() => {
              if (item.disabled) return;
              item.onSelect();
            }}
            onKeyDown={keyActivate(() => {
              if (!item.disabled) item.onSelect();
            })}
          >
            <span className="app-menu-item-label">{item.label}</span>
            {item.shortcut && <span className="app-menu-item-shortcut">{item.shortcut}</span>}
          </div>
        );
      })}
    </div>
  );

  return (
    <div ref={barRef} className="app-menu-bar" role="menubar">
      <div className="app-menu-top">
        <div
          role="menuitem"
          tabIndex={0}
          aria-haspopup="menu"
          aria-expanded={openMenu === 'file'}
          className={`app-menu-top-item${openMenu === 'file' ? ' is-open' : ''}`}
          onClick={() => toggleMenu('file')}
          onKeyDown={keyActivate(() => toggleMenu('file'))}
        >
          File
        </div>
        {openMenu === 'file' && renderDropdown('File', fileItems)}
      </div>
      <div className="app-menu-top">
        <div
          role="menuitem"
          tabIndex={0}
          aria-haspopup="menu"
          aria-expanded={openMenu === 'aiuto'}
          className={`app-menu-top-item${openMenu === 'aiuto' ? ' is-open' : ''}`}
          onClick={() => toggleMenu('aiuto')}
          onKeyDown={keyActivate(() => toggleMenu('aiuto'))}
        >
          Aiuto
        </div>
        {openMenu === 'aiuto' && renderDropdown('Aiuto', aiutoItems)}
      </div>
    </div>
  );
}
