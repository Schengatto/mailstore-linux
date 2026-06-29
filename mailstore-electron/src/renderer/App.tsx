import React, { useEffect, useState } from 'react';
import { HashRouter, Routes, Route, useNavigate, useLocation } from 'react-router-dom';
import './themes/themes.css';
import { StartPage } from './pages/StartPage';
import { ArchiveEmailPage } from './pages/ArchiveEmailPage';
import { BrowserPage } from './pages/BrowserPage';
import { SearchPage } from './pages/SearchPage';
import { AdminPage } from './pages/AdminPage';
import { GuidaPage } from './pages/GuidaPage';
import { AboutPage } from './pages/AboutPage';
import { UnlockDialog } from './components/MasterPasswordDialogs';
import { AppMenuBar } from './components/AppMenuBar';
import { ErrorDialog } from './components/ErrorDialog';
import { PrintRegistryProvider, usePrintRegistry } from './components/PrintRegistry';

function Navigator({ onNavigate }: { onNavigate: (path: string) => void }) {
  const items = [
    { path: '/', label: 'Home' },
    { path: '/archive', label: 'Archivia Email' },
    { path: '/browser', label: 'Sfoglia Archivio' },
    { path: '/search', label: 'Cerca' },
    { path: '/admin', label: 'Strumenti' },
    { path: '/guida', label: 'Guida' },
    { path: '/about', label: 'Info' },
  ];
  const location = useLocation();

  return (
    <nav style={{
      width: 220, minWidth: 220, background: 'var(--bg-secondary)',
      borderRight: '1px solid var(--border)', padding: '8px 0', overflowY: 'auto',
    }}>
      {items.map((item) => {
        const active = location.pathname === item.path;
        return (
          <button key={item.path} type="button" onClick={() => onNavigate(item.path)}
            aria-current={active ? 'page' : undefined}
            style={{
              display: 'block', width: '100%', textAlign: 'left',
              padding: '8px 16px', cursor: 'pointer', border: 'none', font: 'inherit',
              background: active ? 'var(--bg-selected)' : 'transparent',
              color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
            }}>
            {item.label}
          </button>
        );
      })}
    </nav>
  );
}

interface AppShellProps {
  onToggleTheme: () => void;
}

function AppShell({ onToggleTheme }: AppShellProps): React.ReactElement {
  const navigate = useNavigate();
  const { printAvailable, invokePrint } = usePrintRegistry();

  const handleQuit = () => {
    window.api?.invoke('app:quit').catch(() => {});
  };

  useEffect(() => {
    const handleKeydown = (e: KeyboardEvent) => {
      if (e.ctrlKey && (e.key === 'p' || e.key === 'P')) {
        e.preventDefault();
        if (printAvailable) invokePrint();
        return;
      }
      if (e.ctrlKey && (e.key === 'q' || e.key === 'Q')) {
        e.preventDefault();
        handleQuit();
        return;
      }
      if (e.key === 'F1') {
        e.preventDefault();
        navigate('/guida');
        return;
      }
      if (e.ctrlKey && (e.key === 't' || e.key === 'T')) {
        e.preventDefault();
        onToggleTheme();
        return;
      }
    };
    window.addEventListener('keydown', handleKeydown);
    return () => window.removeEventListener('keydown', handleKeydown);
  }, [navigate, printAvailable, invokePrint, onToggleTheme]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <AppMenuBar
        printEnabled={printAvailable}
        onPrint={invokePrint}
        onQuit={handleQuit}
        onNavigate={navigate}
        onToggleTheme={onToggleTheme}
      />
      <div style={{ display: 'flex', flex: 1, minHeight: 0 }}>
        <Navigator onNavigate={navigate} />
        <main style={{ flex: 1, overflow: 'auto', padding: 16 }}>
          <Routes>
            <Route path="/" element={<StartPage />} />
            <Route path="/archive" element={<ArchiveEmailPage />} />
            <Route path="/browser" element={<BrowserPage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/admin" element={<AdminPage />} />
            <Route path="/guida" element={<GuidaPage />} />
            <Route path="/about" element={<AboutPage />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

function readCachedTheme(): 'dark' | 'light' {
  try {
    const cached = localStorage.getItem('theme');
    if (cached === 'light' || cached === 'dark') return cached;
  } catch { /* localStorage unavailable */ }
  return 'dark';
}

export function App(): React.ReactElement {
  // Initialise from a synchronous cache so the first paint matches the saved
  // theme instead of flashing the default before the async IPC value arrives.
  const [theme, setTheme] = useState<'dark' | 'light'>(readCachedTheme);
  const [locked, setLocked] = useState(true);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    window.api?.invoke('credentials:is-encrypted').then((encrypted) => {
      if (!encrypted) setLocked(false);
      setChecking(false);
    }).catch(() => setChecking(false));
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    window.api?.invoke('settings:get', 'theme').then((saved) => {
      if (saved === 'light' || saved === 'dark') {
        setTheme(saved as 'dark' | 'light');
        document.documentElement.setAttribute('data-theme', saved as string);
        try { localStorage.setItem('theme', saved as string); } catch { /* ignore */ }
      }
    }).catch(() => {});
    // Run once on mount: apply the cached theme then reconcile with the stored value.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next = prev === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      try { localStorage.setItem('theme', next); } catch { /* ignore */ }
      window.api?.invoke('settings:set', 'theme', next).catch(() => {});
      return next;
    });
  };

  if (checking) return <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>Caricamento...</div>;
  if (locked) return <UnlockDialog onUnlocked={() => setLocked(false)} />;

  return (
    <PrintRegistryProvider>
      <HashRouter>
        <AppShell onToggleTheme={toggleTheme} />
      </HashRouter>
      <ErrorDialog />
    </PrintRegistryProvider>
  );
}
