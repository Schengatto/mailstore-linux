import mammoth from 'mammoth';

const MAX_SIZE = 100 * 1024 * 1024; // 100 MB

/**
 * Decode a text buffer using the charset declared in the MIME content type.
 * Falls back to UTF-8, and if UTF-8 yields replacement characters (typical of
 * legacy Italian/Western-European mail) retries as windows-1252.
 */
export function decodeText(content: Buffer, contentType: string): string {
  const charset = /charset=["']?([\w-]+)/i.exec(contentType)?.[1]?.toLowerCase();
  if (charset && charset !== 'utf-8' && charset !== 'utf8') {
    try {
      return new TextDecoder(charset).decode(content);
    } catch {
      // Unknown charset label — fall through to the UTF-8 heuristic below.
    }
  }
  const utf8 = new TextDecoder('utf-8').decode(content);
  if (!utf8.includes('�')) return utf8;
  try {
    return new TextDecoder('windows-1252').decode(content);
  } catch {
    return utf8;
  }
}

export async function extractAttachmentText(
  filename: string,
  contentType: string,
  content: Buffer,
): Promise<string> {
  if (content.length > MAX_SIZE) {
    return '';
  }

  const ext = filename.toLowerCase().split('.').pop() ?? '';

  try {
    if (ext === 'txt' || contentType.startsWith('text/plain')) {
      return decodeText(content, contentType);
    }

    if (ext === 'html' || ext === 'htm' || contentType.startsWith('text/html')) {
      return stripHtmlTags(decodeText(content, contentType));
    }

    if (ext === 'docx' || contentType === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document') {
      const result = await mammoth.extractRawText({ buffer: content });
      return result.value;
    }

    if (ext === 'pdf' || contentType === 'application/pdf') {
      const pdfParse = (await import('pdf-parse')).default;
      const data = await pdfParse(content);
      return data.text;
    }
  } catch {
    return '';
  }

  return '';
}

function stripHtmlTags(html: string): string {
  return html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
}
