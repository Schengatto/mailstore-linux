// @vitest-environment jsdom
import { describe, it, expect } from 'vitest';
import { render, screen, act } from '@testing-library/react';
import React from 'react';
import { BrowserProvider, useBrowserContext } from '../../src/renderer/pages/browser/BrowserContext';

function Probe(): React.ReactElement {
  const ctx = useBrowserContext();
  return (
    <div>
      <span data-testid="folder">{String(ctx.selectedFolderId)}</span>
      <span data-testid="message">{String(ctx.selectedMessageId)}</span>
      <span data-testid="messages-token">{String(ctx.messagesRefreshToken)}</span>
      <span data-testid="folders-token">{String(ctx.foldersRefreshToken)}</span>
      <button onClick={() => ctx.setSelectedFolderId(42)}>set-folder</button>
      <button onClick={() => ctx.setSelectedMessageId(7)}>set-message</button>
      <button onClick={() => ctx.bumpMessagesRefresh()}>bump-messages</button>
      <button onClick={() => ctx.bumpFoldersRefresh()}>bump-folders</button>
    </div>
  );
}

describe('BrowserContext', () => {
  it('exposes null selection by default and updates via setters', () => {
    render(
      <BrowserProvider>
        <Probe />
      </BrowserProvider>,
    );
    expect(screen.getByTestId('folder').textContent).toBe('null');
    expect(screen.getByTestId('message').textContent).toBe('null');

    act(() => { screen.getByText('set-message').click(); });
    expect(screen.getByTestId('message').textContent).toBe('7');

    act(() => { screen.getByText('set-folder').click(); });
    expect(screen.getByTestId('folder').textContent).toBe('42');
    expect(screen.getByTestId('message').textContent).toBe('null');
  });

  it('bumpMessagesRefresh increments the messages refresh token independently', () => {
    render(
      <BrowserProvider>
        <Probe />
      </BrowserProvider>,
    );
    expect(screen.getByTestId('messages-token').textContent).toBe('0');
    expect(screen.getByTestId('folders-token').textContent).toBe('0');

    act(() => { screen.getByText('bump-messages').click(); });
    expect(screen.getByTestId('messages-token').textContent).toBe('1');
    expect(screen.getByTestId('folders-token').textContent).toBe('0');

    act(() => { screen.getByText('bump-messages').click(); });
    expect(screen.getByTestId('messages-token').textContent).toBe('2');

    act(() => { screen.getByText('bump-folders').click(); });
    expect(screen.getByTestId('folders-token').textContent).toBe('1');
    expect(screen.getByTestId('messages-token').textContent).toBe('2');
  });

  it('throws if useBrowserContext is used outside provider', () => {
    const orig = console.error;
    console.error = () => {};
    try {
      expect(() => render(<Probe />)).toThrow(/BrowserProvider/);
    } finally {
      console.error = orig;
    }
  });
});
