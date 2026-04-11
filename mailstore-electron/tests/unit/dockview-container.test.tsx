// @vitest-environment jsdom
import { describe, it, expect, beforeEach, vi } from 'vitest';
import React from 'react';
import { render, act } from '@testing-library/react';

// Mock dockview-react: capture onReady so the test can drive the API.
const capturedOnReady: { fn: ((e: any) => void) | null } = { fn: null };
const capturedTheme: { value: unknown } = { value: null };
const mockApi = {
  fromJSON: vi.fn(),
  toJSON: vi.fn(() => ({ mock: true, ts: Date.now() })),
  onDidLayoutChange: vi.fn((cb: () => void) => {
    (mockApi as any)._layoutCb = cb;
    return { dispose: vi.fn() };
  }),
  getPanel: vi.fn(),
  addPanel: vi.fn(),
};
vi.mock('dockview-react', () => ({
  DockviewReact: (props: any) => {
    capturedOnReady.fn = props.onReady;
    capturedTheme.value = props.theme;
    return <div data-testid="dockview-mock" />;
  },
  themeDark: 'themeDark',
  themeLight: 'themeLight',
  Orientation: { HORIZONTAL: 'HORIZONTAL', VERTICAL: 'VERTICAL' },
}));

import { DockviewContainer } from '../../src/renderer/pages/browser/DockviewContainer';
import { LAYOUT_STORAGE_KEY, DEFAULT_LAYOUT } from '../../src/renderer/pages/browser/DEFAULT_LAYOUT';

describe('DockviewContainer', () => {
  beforeEach(() => {
    localStorage.clear();
    capturedOnReady.fn = null;
    capturedTheme.value = null;
    document.documentElement.removeAttribute('data-theme');
    mockApi.fromJSON.mockClear();
    mockApi.toJSON.mockClear();
    mockApi.onDidLayoutChange.mockClear();
  });

  it('applies DEFAULT_LAYOUT when localStorage is empty', () => {
    render(<DockviewContainer />);
    capturedOnReady.fn!({ api: mockApi });
    expect(mockApi.fromJSON).toHaveBeenCalledWith(DEFAULT_LAYOUT);
  });

  it('applies saved layout from localStorage when present', () => {
    const saved = { foo: 'bar' };
    localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify(saved));
    render(<DockviewContainer />);
    capturedOnReady.fn!({ api: mockApi });
    expect(mockApi.fromJSON).toHaveBeenCalledWith(saved);
  });

  it('falls back to DEFAULT_LAYOUT when saved JSON is corrupt', () => {
    localStorage.setItem(LAYOUT_STORAGE_KEY, '{not json');
    render(<DockviewContainer />);
    capturedOnReady.fn!({ api: mockApi });
    expect(mockApi.fromJSON).toHaveBeenCalledWith(DEFAULT_LAYOUT);
    expect(localStorage.getItem(LAYOUT_STORAGE_KEY)).toBeNull();
  });

  it('persists layout on change (debounced, coalesced)', () => {
    vi.useFakeTimers();
    render(<DockviewContainer />);
    capturedOnReady.fn!({ api: mockApi });
    mockApi.toJSON.mockClear();

    (mockApi as any)._layoutCb();
    (mockApi as any)._layoutCb();
    (mockApi as any)._layoutCb();

    // Before debounce window: nothing written yet.
    vi.advanceTimersByTime(250);
    expect(mockApi.toJSON).not.toHaveBeenCalled();
    expect(localStorage.getItem(LAYOUT_STORAGE_KEY)).toBeNull();

    // After debounce window: exactly one write, regardless of how many changes.
    vi.advanceTimersByTime(100);
    expect(mockApi.toJSON).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem(LAYOUT_STORAGE_KEY)).not.toBeNull();

    vi.useRealTimers();
  });

  it('resetLayout clears localStorage and calls fromJSON with DEFAULT_LAYOUT', () => {
    function Probe({ containerRef }: { containerRef: React.RefObject<any> }) {
      return <DockviewContainer ref={containerRef} />;
    }

    const ref = React.createRef<any>();
    render(<Probe containerRef={ref} />);
    capturedOnReady.fn!({ api: mockApi });
    mockApi.fromJSON.mockClear();

    // Pre-populate storage to confirm it gets cleared.
    localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify({ some: 'saved-layout' }));

    ref.current.resetLayout();

    expect(localStorage.getItem(LAYOUT_STORAGE_KEY)).toBeNull();
    expect(mockApi.fromJSON).toHaveBeenCalledWith(DEFAULT_LAYOUT);
  });

  it('uses themeLight when document data-theme is "light"', () => {
    document.documentElement.setAttribute('data-theme', 'light');
    render(<DockviewContainer />);
    expect(capturedTheme.value).toBe('themeLight');
  });

  it('uses themeDark when document data-theme is "dark"', () => {
    document.documentElement.setAttribute('data-theme', 'dark');
    render(<DockviewContainer />);
    expect(capturedTheme.value).toBe('themeDark');
  });

  it('reacts to data-theme attribute changes on <html>', async () => {
    document.documentElement.setAttribute('data-theme', 'dark');
    render(<DockviewContainer />);
    expect(capturedTheme.value).toBe('themeDark');

    await act(async () => {
      document.documentElement.setAttribute('data-theme', 'light');
      // MutationObserver fires asynchronously; wait a microtask.
      await new Promise((r) => setTimeout(r, 0));
    });
    expect(capturedTheme.value).toBe('themeLight');
  });

  it('togglePanel closes existing panel and opens missing panel', () => {
    function Probe({ containerRef }: { containerRef: React.RefObject<any> }) {
      return <DockviewContainer ref={containerRef} />;
    }

    const ref = React.createRef<any>();
    render(<Probe containerRef={ref} />);
    capturedOnReady.fn!({ api: mockApi });

    // Case 1: panel exists → close() should be called.
    const closeFn = vi.fn();
    mockApi.getPanel.mockReturnValueOnce({ api: { close: closeFn } });
    ref.current.togglePanel('folders');
    expect(closeFn).toHaveBeenCalledTimes(1);
    expect(mockApi.addPanel).not.toHaveBeenCalled();

    // Case 2: panel does not exist → addPanel() should be called.
    mockApi.addPanel.mockClear();
    mockApi.getPanel.mockReturnValueOnce(undefined);
    ref.current.togglePanel('folders');
    expect(mockApi.addPanel).toHaveBeenCalledWith({
      id: 'folders',
      component: 'folders',
      title: 'Cartelle',
    });
  });
});
