import mammoth from 'mammoth';

const MAX_SIZE = 100 * 1024 * 1024; // 100 MB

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
    if (ext === 'txt' || contentType === 'text/plain') {
      return content.toString('utf-8');
    }

    if (ext === 'html' || ext === 'htm' || contentType === 'text/html') {
      return stripHtmlTags(content.toString('utf-8'));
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
