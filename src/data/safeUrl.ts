/**
 * Catalog URLs come from crawled, third-party metadata. Only http(s) links are rendered as hrefs;
 * anything else (javascript:, data:, relative junk) becomes an empty string so no link is drawn.
 */
export function safeHttpUrl(raw: string | undefined | null): string {
  if (!raw) return '';
  let trimmed = raw.trim();
  if (!trimmed || trimmed.startsWith('//') || /[\s"'`{}\[\]\\\x00-\x1f\x7f]/.test(trimmed)) {
    return '';
  }
  trimmed = trimmed.replace(/[),.;]+$/, '');
  const candidate = /^[a-z][a-z0-9+.-]*:/i.test(trimmed) ? trimmed : `https://${trimmed.replace(/^\/+/, '')}`;
  try {
    const u = new URL(candidate);
    if (u.protocol !== 'https:' && u.protocol !== 'http:') return '';
    if (u.username || u.password) return '';
    const host = u.hostname.toLowerCase();
    if (!host || /[<>]/.test(host) || (!host.includes('.') && host !== 'localhost')) return '';
    return u.href;
  } catch {
    return '';
  }
}
