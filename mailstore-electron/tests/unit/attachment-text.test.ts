import { describe, it, expect } from 'vitest';
import { decodeText, extractAttachmentText } from '../../src/main/storage/attachment-text';

describe('decodeText', () => {
  it('decodes UTF-8 by default', () => {
    expect(decodeText(Buffer.from('caffè', 'utf-8'), 'text/plain')).toBe('caffè');
  });

  it('uses the charset declared in the content type', () => {
    // 0xE8 is 'è' in windows-1252.
    const buf = Buffer.from([0x63, 0x61, 0x66, 0x66, 0xe8]); // "caff" + è
    expect(decodeText(buf, 'text/plain; charset=windows-1252')).toBe('caffè');
  });

  it('falls back to windows-1252 when UTF-8 yields replacement characters', () => {
    const buf = Buffer.from([0x70, 0x65, 0x72, 0x63, 0x68, 0xe9]); // "perch" + é (not valid UTF-8)
    expect(decodeText(buf, 'text/plain')).toBe('perché');
  });
});

describe('extractAttachmentText', () => {
  it('extracts legacy windows-1252 .txt content readably', async () => {
    const buf = Buffer.from([0x70, 0x65, 0x72, 0x63, 0x68, 0xe9]); // perché
    expect(await extractAttachmentText('note.txt', 'text/plain', buf)).toBe('perché');
  });
});
