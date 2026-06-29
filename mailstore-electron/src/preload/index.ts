import { contextBridge, ipcRenderer } from 'electron';

// Explicit allowlists. The same preload is loaded in the main window and in
// every preview window (which renders untrusted email HTML), so the exposed
// surface must be limited to known channels — never a wildcard bridge.
const INVOKE_CHANNELS: ReadonlySet<string> = new Set([
  'providers:list', 'providers:get',
  'accounts:list', 'accounts:get', 'accounts:create', 'accounts:update', 'accounts:delete',
  'folders:list', 'folders:count-messages', 'folders:rename', 'folders:delete',
  'messages:list-by-folder', 'messages:get', 'messages:get-content', 'messages:get-attachment',
  'messages:delete', 'messages:delete-folder',
  'search:query',
  'sync:start', 'sync:cancel',
  'credentials:is-encrypted', 'credentials:unlock', 'credentials:set-master',
  'credentials:change-master', 'credentials:remove-master',
  'archive:stats', 'archive:integrity-check', 'archive:vacuum', 'archive:rebuild-fts',
  'settings:get', 'settings:set',
  'app:quit', 'app:open-external', 'app:read-guide', 'app:open-attachment', 'app:save-attachment',
  'preview:open-window', 'preview:close-all-windows',
]);

const EVENT_CHANNELS: ReadonlySet<string> = new Set([
  'error:show', 'sync:progress', 'sync:status',
]);

contextBridge.exposeInMainWorld('api', {
  invoke: (channel: string, ...args: unknown[]) => {
    if (!INVOKE_CHANNELS.has(channel)) {
      return Promise.reject(new Error(`Blocked IPC invoke channel: ${channel}`));
    }
    return ipcRenderer.invoke(channel, ...args);
  },
  on: (channel: string, callback: (...args: unknown[]) => void) => {
    if (!EVENT_CHANNELS.has(channel)) {
      throw new Error(`Blocked IPC event channel: ${channel}`);
    }
    const subscription = (_event: Electron.IpcRendererEvent, ...args: unknown[]) => callback(...args);
    ipcRenderer.on(channel, subscription);
    return () => ipcRenderer.removeListener(channel, subscription);
  },
});
