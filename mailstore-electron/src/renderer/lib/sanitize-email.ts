import DOMPurify from 'dompurify';

// Block remote resource loads (tracking pixels, remote scripts/fonts) while
// allowing inline styles and the data: URIs we inline for CID images.
const EMAIL_CSP =
  "default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:; media-src data:";

/**
 * Build a self-contained HTML document for rendering untrusted email HTML in a
 * sandboxed iframe: the body is sanitized with DOMPurify (scripts, event
 * handlers and javascript: URLs removed) and wrapped with a restrictive CSP
 * so remote images and other remote resources cannot load.
 */
export function buildSafeEmailDocument(bodyHtml: string): string {
  const clean = DOMPurify.sanitize(bodyHtml, {
    FORBID_TAGS: ['script', 'iframe', 'object', 'embed', 'form', 'base'],
    ADD_ATTR: ['target'],
  });
  return (
    '<!DOCTYPE html><html><head>' +
    `<meta http-equiv="Content-Security-Policy" content="${EMAIL_CSP}">` +
    '<meta charset="utf-8"></head><body>' +
    clean +
    '</body></html>'
  );
}
