import { describe, it, expect } from 'vitest';
import { parseMessage } from '../../src/main/imap/parser';

const SIMPLE_EMAIL = Buffer.from(
  'From: sender@test.com\r\n' +
  'To: receiver@test.com\r\n' +
  'Cc: cc@test.com\r\n' +
  'Subject: Test Subject\r\n' +
  'Date: Thu, 10 Apr 2026 12:00:00 +0200\r\n' +
  'Message-ID: <test@example.com>\r\n' +
  'Content-Type: text/plain; charset=utf-8\r\n' +
  '\r\n' +
  'Hello, this is a test email.\r\n'
);

const MULTIPART_EMAIL = Buffer.from(
  'From: sender@test.com\r\n' +
  'To: receiver@test.com\r\n' +
  'Subject: Multipart Test\r\n' +
  'Date: Thu, 10 Apr 2026 12:00:00 +0200\r\n' +
  'MIME-Version: 1.0\r\n' +
  'Content-Type: multipart/alternative; boundary="boundary1"\r\n' +
  '\r\n' +
  '--boundary1\r\n' +
  'Content-Type: text/plain; charset=utf-8\r\n' +
  '\r\n' +
  'Plain text body\r\n' +
  '--boundary1\r\n' +
  'Content-Type: text/html; charset=utf-8\r\n' +
  '\r\n' +
  '<html><body><b>HTML body</b></body></html>\r\n' +
  '--boundary1--\r\n'
);

describe('parseMessage', () => {
  it('parses simple email headers', async () => {
    const msg = await parseMessage(SIMPLE_EMAIL);
    expect(msg.subject).toBe('Test Subject');
    expect(msg.fromAddr).toBe('sender@test.com');
    expect(msg.toAddrs).toContain('receiver@test.com');
    expect(msg.ccAddrs).toContain('cc@test.com');
    expect(msg.messageId).toBe('<test@example.com>');
  });

  it('parses date to unix timestamp', async () => {
    const msg = await parseMessage(SIMPLE_EMAIL);
    expect(msg.dateSent).not.toBeNull();
    expect(typeof msg.dateSent).toBe('number');
  });

  it('parses plain text body', async () => {
    const msg = await parseMessage(SIMPLE_EMAIL);
    expect(msg.bodyText).toContain('Hello, this is a test email.');
    expect(msg.bodyHtml).toBeNull();
  });

  it('parses multipart with text and html', async () => {
    const msg = await parseMessage(MULTIPART_EMAIL);
    expect(msg.bodyText).toContain('Plain text body');
    expect(msg.bodyHtml).toContain('<b>HTML body</b>');
  });

  it('sets hasAttachments to false for simple email', async () => {
    const msg = await parseMessage(SIMPLE_EMAIL);
    expect(msg.hasAttachments).toBe(false);
    expect(msg.attachments).toHaveLength(0);
  });
});
