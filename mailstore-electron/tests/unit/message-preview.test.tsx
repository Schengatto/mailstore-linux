// @vitest-environment jsdom
import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import React from 'react';
import { MessagePreview } from '../../src/renderer/components/MessagePreview';

function setupApi(message: any, content: any = { bodyText: 'body', bodyHtml: null, attachments: [] }) {
  (window as any).api = {
    invoke: vi.fn((channel: string) => {
      if (channel === 'messages:get') return Promise.resolve(message);
      if (channel === 'messages:get-content') return Promise.resolve(content);
      return Promise.resolve(null);
    }),
    on: vi.fn(() => () => {}),
  };
}

describe('MessagePreview', () => {
  it('renders without crashing when to_addrs/cc_addrs are malformed', async () => {
    setupApi({
      content_hash: 'h', from_addr: 'a@b.com', subject: 'Hi',
      to_addrs: 'NOT JSON', cc_addrs: null, date_sent: null,
    });
    const { container } = render(<MessagePreview messageId={1} />);
    await screen.findByText('Oggetto:');
    expect(container.textContent).toContain('a@b.com');
  });

  it('joins valid to/cc address arrays', async () => {
    setupApi({
      content_hash: 'h', from_addr: 'a@b.com', subject: 'Hi',
      to_addrs: JSON.stringify(['x@y.com', 'z@w.com']),
      cc_addrs: JSON.stringify(['c@c.com']), date_sent: null,
    });
    const { container } = render(<MessagePreview messageId={1} />);
    await screen.findByText('Oggetto:');
    expect(container.textContent).toContain('x@y.com, z@w.com');
    expect(container.textContent).toContain('c@c.com');
  });
});
