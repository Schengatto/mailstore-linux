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
      {items.map((item) => (
        <div key={item.path} onClick={() => onNavigate(item.path)}
          style={{
            padding: '8px 16px', cursor: 'pointer',
            background: location.pathname === item.path ? 'var(--bg-selected)' : 'transparent',
            color: location.pathname === item.path ? 'var(--text-primary)' : 'var(--text-secondary)',
          }}>
          {item.label}
        </div>
      ))}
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

export function App(): React.ReactElement {
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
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
      }
    }).catch(() => {});
  }, []);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next = prev === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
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
