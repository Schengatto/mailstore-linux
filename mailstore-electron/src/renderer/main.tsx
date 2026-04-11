import React from 'react';
import { createRoot } from 'react-dom/client';
import 'dockview-react/dist/styles/dockview.css';
import { App } from './App';
import { PreviewWindowApp } from './preview-window/PreviewWindowApp';

const params = new URLSearchParams(window.location.search);
const mode = params.get('mode');

const root = createRoot(document.getElementById('root')!);
if (mode === 'preview') {
  root.render(<PreviewWindowApp />);
} else {
  root.render(<App />);
}
