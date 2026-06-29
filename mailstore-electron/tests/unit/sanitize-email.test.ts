// @vitest-environment jsdom
import { describe, it, expect } from 'vitest';
import { buildSafeEmailDocument } from '../../src/renderer/lib/sanitize-email';

describe('buildSafeEmailDocument', () => {
  it('removes script tags and inline event handlers', () => {
    const out = buildSafeEmailDocument('<p onclick="evil()">hi</p><script>steal()</script>');
    expect(out).not.toContain('<script');
    expect(out).not.toContain('onclick');
    expect(out).toContain('hi');
  });

  it('injects a CSP that blocks remote images (tracking pixels)', () => {
    const out = buildSafeEmailDocument('<img src="https://tracker.example/p.gif">');
    expect(out).toContain('Content-Security-Policy');
    expect(out).toContain('img-src data:');
  });

  it('keeps inlined data: images and http links', () => {
    const out = buildSafeEmailDocument('<img src="data:image/png;base64,AAAA"><a href="https://x.com">l</a>');
    expect(out).toContain('data:image/png');
    expect(out).toContain('href="https://x.com"');
  });

  it('strips javascript: URLs', () => {
    const out = buildSafeEmailDocument('<a href="javascript:alert(1)">x</a>');
    expect(out).not.toContain('javascript:');
  });
});
