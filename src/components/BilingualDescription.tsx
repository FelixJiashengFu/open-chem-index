import type { ReactNode } from 'react';
import { getBilingualDescription, type BilingualDesc } from '../data/bilingualDesc';
import type { LoadedCatalog } from '../data/loadCatalog';
import { t, toBcp47 } from '../i18n/translations';
import type { Lang, RepoRecord } from '../types/catalog';

const CJK_RE = /[\u4e00-\u9fff]/;

export function highlightText(text: string, query: string): ReactNode {
  const terms = query
    .trim()
    .split(/\s+/)
    .filter((w) => w.length >= 2)
    .slice(0, 8);
  if (terms.length === 0 || !text) return text;
  const escaped = terms.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const re = new RegExp(`(${escaped.join('|')})`, 'gi');
  const parts = text.split(re);
  return parts.map((part, idx) =>
    idx % 2 === 1 ? (
      <mark
        key={idx}
        className="px-0.5 rounded-sm"
        style={{ backgroundColor: 'var(--highlight-bg)', color: 'var(--highlight-text)' }}
      >
        {part}
      </mark>
    ) : (
      part
    )
  );
}

export interface ResolvedBilingualDescription {
  primary: { text: string; lang: Lang } | null;
  secondary: { text: string; lang: Lang; tag: 'EN' | '中' } | null;
}

export function resolveBilingualDescription(
  biDesc: Pick<BilingualDesc, 'zh' | 'en'>,
  lang: Lang,
  showSecondary: boolean
): ResolvedBilingualDescription {
  const zh = biDesc.zh.trim();
  const en = biDesc.en.trim();

  if (lang === 'zh') {
    if (zh) {
      const secondary =
        showSecondary && en && en !== zh
          ? { text: en, lang: 'en' as const, tag: 'EN' as const }
          : null;
      return { primary: { text: zh, lang: 'zh' }, secondary };
    }
    if (en) {
      return { primary: { text: en, lang: 'en' }, secondary: null };
    }
    return { primary: null, secondary: null };
  }

  if (en) {
    const secondary =
      showSecondary && zh && zh !== en
        ? { text: zh, lang: 'zh' as const, tag: '中' as const }
        : null;
    return { primary: { text: en, lang: 'en' }, secondary };
  }
  if (zh) {
    return { primary: { text: zh, lang: 'zh' }, secondary: null };
  }
  return { primary: null, secondary: null };
}

export interface BilingualDescriptionProps {
  repo?: RepoRecord;
  fallbackDesc?: string;
  catalog: LoadedCatalog;
  lang: Lang;
  bilingualDesc: boolean;
  query?: string;
  showBadge?: boolean;
  emptyFallback?: ReactNode;
  className?: string;
  primaryClassName?: string;
  secondaryClassName?: string;
  badgeClassName?: string;
  badgeStyle?: React.CSSProperties;
}

export function BilingualDescription({
  repo,
  fallbackDesc,
  catalog,
  lang,
  bilingualDesc,
  query = '',
  showBadge = true,
  emptyFallback,
  className,
  primaryClassName = 'mt-1.5 text-[13px] sm:text-sm leading-relaxed break-words [overflow-wrap:anywhere]',
  secondaryClassName = 'mt-0.5 text-[11px] sm:text-xs leading-relaxed break-words [overflow-wrap:anywhere] flex items-baseline gap-1.5',
  badgeClassName = 'px-1 py-px rounded text-[9px] font-mono-num shrink-0 border',
  badgeStyle = { borderColor: 'var(--border-default)', color: 'var(--text-muted)' },
}: BilingualDescriptionProps) {
  const biDesc: Pick<BilingualDesc, 'zh' | 'en'> = repo
    ? getBilingualDescription(repo, catalog, catalog.descZhMap)
    : (() => {
        const raw = (fallbackDesc || '').trim();
        if (!raw) return { zh: '', en: '' };
        return CJK_RE.test(raw) ? { zh: raw, en: '' } : { zh: '', en: raw };
      })();

  const { primary, secondary } = resolveBilingualDescription(biDesc, lang, bilingualDesc);
  const renderText = (text: string) => (query ? highlightText(text, query) : text);

  const primaryLangAttr = primary && primary.lang !== lang ? toBcp47(primary.lang) : undefined;
  const secondaryLangAttr = secondary && secondary.lang !== lang ? toBcp47(secondary.lang) : undefined;

  const fallbackNode =
    emptyFallback !== undefined ? (
      emptyFallback
    ) : (
      <span className="italic opacity-60">{t(lang, 'noDescription')}</span>
    );

  const content = (
    <>
      <p lang={primaryLangAttr} className={primaryClassName} style={{ color: 'var(--text-primary)' }}>
        {primary ? renderText(primary.text) : fallbackNode}
      </p>
      {secondary && (
        <p lang={secondaryLangAttr} className={secondaryClassName} style={{ color: 'var(--text-muted)' }}>
          {showBadge ? (
            <>
              <span className={badgeClassName} style={badgeStyle}>
                {secondary.tag}
              </span>
              <span>{renderText(secondary.text)}</span>
            </>
          ) : (
            renderText(secondary.text)
          )}
        </p>
      )}
    </>
  );

  return className ? <div className={className}>{content}</div> : content;
}
