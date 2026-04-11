import { simpleParser, type ParsedMail } from 'mailparser';
import type { ParsedMessage, ParsedAttachment } from '@shared/types';

export async function parseMessage(raw: Buffer): Promise<ParsedMessage> {
  const parsed: ParsedMail = await simpleParser(raw);

  const fromAddr = extractAddress(parsed.from);
  const toAddrs = extractAddresses(parsed.to);
  const ccAddrs = extractAddresses(parsed.cc);
  const dateSent = parsed.date ? Math.floor(parsed.date.getTime() / 1000) : null;
  const bodyText = parsed.text ?? '';
  const bodyHtml = parsed.html || null;

  const attachments: ParsedAttachment[] = [];
  const cidMap = new Map<string, { contentType: string; data: Buffer }>();

  for (const att of parsed.attachments ?? []) {
    if (att.contentId && !att.contentDisposition?.startsWith('attachment')) {
      const cid = att.contentId.replace(/^<|>$/g, '');
      cidMap.set(cid, { contentType: att.contentType, data: att.content });
    } else {
      attachments.push({
        filename: att.filename ?? 'unnamed',
        contentType: att.contentType,
        content: att.content,
      });
    }
  }

  return {
    subject: parsed.subject ?? null,
    fromAddr,
    toAddrs,
    ccAddrs,
    dateSent,
    messageId: parsed.messageId ?? null,
    bodyText,
    bodyHtml,
    hasAttachments: attachments.length > 0,
    attachments,
    cidMap,
  };
}

function extractAddress(addr: ParsedMail['from']): string | null {
  if (!addr?.value?.length) return null;
  return addr.value[0].address ?? null;
}

function extractAddresses(addr: ParsedMail['to']): string[] {
  if (!addr) return [];
  const values = Array.isArray(addr) ? addr : [addr];
  return values.flatMap((v) => v.value.map((a) => a.address).filter(Boolean) as string[]);
}
