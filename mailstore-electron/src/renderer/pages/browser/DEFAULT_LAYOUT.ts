// Serialized dockview layout:
//   top row: folders (narrow) | messages
//   bottom row: preview spanning the full width, ≥ half the UI height
// Shape mirrors dockview's SerializedDockview (toJSON/fromJSON format).
import type { SerializedDockview } from 'dockview-react';
import { Orientation } from 'dockview-react';

export const LAYOUT_STORAGE_KEY = 'mailstore:browser-layout:v2';

export const DEFAULT_LAYOUT: SerializedDockview = {
  grid: {
    root: {
      type: 'branch',
      data: [
        {
          type: 'branch',
          data: [
            { type: 'leaf', data: { views: ['folders'], activeView: 'folders', id: '1' }, size: 22 },
            { type: 'leaf', data: { views: ['messages'], activeView: 'messages', id: '2' }, size: 78 },
          ],
          size: 45,
        },
        { type: 'leaf', data: { views: ['preview'], activeView: 'preview', id: '3' }, size: 55 },
      ],
      size: 100,
    },
    width: 100,
    height: 100,
    orientation: Orientation.VERTICAL,
  },
  panels: {
    folders: { id: 'folders', contentComponent: 'folders', title: 'Cartelle' },
    messages: { id: 'messages', contentComponent: 'messages', title: 'Messaggi' },
    preview: { id: 'preview', contentComponent: 'preview', title: 'Anteprima' },
  },
  activeGroup: '1',
};
