import { describe, it, expect, vi } from 'vitest';

const { exposed, ipcInvoke, ipcOn, ipcRemove } = vi.hoisted(() => ({
  exposed: {} as Record<string, any>,
  ipcInvoke: vi.fn(async () => 'ok'),
  ipcOn: vi.fn(),
  ipcRemove: vi.fn(),
}));

vi.mock('electron', () => ({
  contextBridge: { exposeInMainWorld: (key: string, api: any) => { exposed[key] = api; } },
  ipcRenderer: { invoke: ipcInvoke, on: ipcOn, removeListener: ipcRemove },
}));

import '../../src/preload/index';

describe('preload api bridge', () => {
  const api = () => exposed['api'];

  it('forwards allowed invoke channels', async () => {
    await expect(api().invoke('messages:get', 1)).resolves.toBe('ok');
    expect(ipcInvoke).toHaveBeenCalledWith('messages:get', 1);
  });

  it('rejects unknown invoke channels', async () => {
    await expect(api().invoke('credentials:exfiltrate')).rejects.toThrow(/Blocked IPC invoke/);
  });

  it('subscribes to allowed event channels and returns an unsubscribe', () => {
    const unsub = api().on('sync:progress', () => {});
    expect(ipcOn).toHaveBeenCalledWith('sync:progress', expect.any(Function));
    unsub();
    expect(ipcRemove).toHaveBeenCalled();
  });

  it('throws on unknown event channels', () => {
    expect(() => api().on('totally:fake', () => {})).toThrow(/Blocked IPC event/);
  });
});
