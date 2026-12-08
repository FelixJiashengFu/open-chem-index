/**
 * Catalog URLs come from crawled, third-party metadata. Only http(s) links are rendered as hrefs;
 * anything else (javascript:, data:, relative junk) becomes an empty string so no link is drawn.
 */
export function safeHttpUrl(raw: string | undefined | null): string {
  if (!raw) return '';
  const candidate = /^[a-z][a-z0-9+.-]*:/i.test(raw) ? raw : `https://${raw.replace(/^\/+/, '')}`;
  try {
    const u = new URL(candidate);
    return u.protocol === 'https:' || u.protocol === 'http:' ? u.href : '';
  } catch {
    return '';
  }
}
