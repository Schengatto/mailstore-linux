// Serialized dockview layout: folders (20%) | messages (35%) | preview (45%),
// three panels in a single horizontal split, all visible, no tabs.
// Shape mirrors dockview's SerializedDockview (toJSON/fromJSON format).
import type { SerializedDockview } from 'dockview-react';
import { Orientation } from 'dockview-react';

export const LAYOUT_STORAGE_KEY = 'mailstore:browser-layout:v1';

export const DEFAULT_LAYOUT: SerializedDockview = {
  grid: {
    root: {
      type: 'branch',
      data: [
        { type: 'leaf', data: { views: ['folders'], activeView: 'folders', id: '1' }, size: 20 },
        { type: 'leaf', data: { views: ['messages'], activeView: 'messages', id: '2' }, size: 35 },
        { type: 'leaf', data: { views: ['preview'], activeView: 'preview', id: '3' }, size: 45 },
      ],
      size: 100,
    },
    width: 100,
    height: 100,
    orientation: Orientation.HORIZONTAL,
  },
  panels: {
    folders: { id: 'folders', contentComponent: 'folders', title: 'Cartelle' },
    messages: { id: 'messages', contentComponent: 'messages', title: 'Messaggi' },
    preview: { id: 'preview', contentComponent: 'preview', title: 'Anteprima' },
  },
  activeGroup: '1',
};
