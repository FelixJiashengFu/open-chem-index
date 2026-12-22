import { ArrowUpRight, GitFork, Sparkles, Tag } from 'lucide-react';
import { getBilingualDescription } from '../data/bilingualDesc';
import type { LoadedCatalog } from '../data/loadCatalog';
import { safeHttpUrl } from '../data/safeUrl';
import { t } from '../i18n/translations';
import type { Lang, RepoRecord } from '../types/catalog';
import { MetricIcon, metricLabel } from './MetricValue';
import { PlatformBadge } from './PlatformBadge';

interface RepoRowProps {
  repo: RepoRecord;
  catalog: LoadedCatalog;
  lang: Lang;
  bilingualDesc: boolean;
  query: string;
  onInspect: (repo: RepoRecord) => void;
  onSelectDomain: (domId: string) => void;
  onSelectPlatform?: (platformId: string) => void;
}

export function highlightText(text: string, query: string): React.ReactNode {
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

/** owner/ in muted weight, the repo name in full ink (both highlighted for the query). */
export function RepoName({ fullName, query }: { fullName: string; query: string }) {
  const slash = fullName.indexOf('/');
  if (slash <= 0) return <span style={{ color: 'var(--text-primary)' }}>{highlightText(fullName, query)}</span>;
  return (
    <>
      <span style={{ color: 'var(--text-muted)' }} className="font-normal">
        {highlightText(fullName.slice(0, slash + 1), query)}
      </span>
      <span style={{ color: 'var(--text-primary)' }}>{highlightText(fullName.slice(slash + 1), query)}</span>
    </>
  );
}

export function RepoRow({
  repo,
  catalog,
  lang,
  bilingualDesc,
  query,
  onInspect,
  onSelectDomain,
  onSelectPlatform,
}: RepoRowProps) {
  const biDesc = getBilingualDescription(repo, catalog, catalog.descZhMap);
  const primaryDesc = lang === 'zh' ? biDesc.zh : biDesc.en || biDesc.zh;
  const secondaryDesc = bilingualDesc
    ? lang === 'zh'
      ? biDesc.en && biDesc.en !== biDesc.zh
        ? { tag: 'EN', text: biDesc.en }
        : null
      : biDesc.zh && biDesc.zh !== biDesc.en
      ? { tag: '中', text: biDesc.zh }
      : null
    : null;
  const primaryDomain = catalog.meta.domains[repo.primaryDomIdx];
  const platformLabel = lang === 'zh' ? repo.platformNameZh : repo.platformNameEn;
  const href = safeHttpUrl(repo.url);
  const openLabel = `${t(lang, 'openOnPlatformPrefix')}${platformLabel}${t(lang, 'openOnPlatformSuffix')}: ${repo.fullName}`;
  const dateText =
    repo.pushedDays < 9000
      ? repo.pushedDays === 0
        ? t(lang, 'today')
        : `${repo.pushedDays}${t(lang, 'daysAgo')}`
      : repo.createdDate || '';
  const showStars = !repo.isNonGithub || repo.stars > 0;
  const showForks = !repo.isNonGithub || repo.forks > 0;
  const jossIdx = catalog.sourceIdxById['joss'];
  const hasJossSource = jossIdx !== undefined && (repo.srcMask & (1 << jossIdx)) !== 0;

  return (
    <article className="repo-card px-4 sm:px-5 py-4 rounded-2xl border min-w-0">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2 min-w-0">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="min-w-0 text-[15px] font-semibold tracking-tight">
              <button
                type="button"
                onClick={() => onInspect(repo)}
                className="hover:underline underline-offset-4 text-left cursor-pointer break-all"
              >
                <RepoName fullName={repo.fullName} query={query} />
              </button>
            </h3>

            {href && (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={openLabel}
                title={openLabel}
                className="p-0.5 rounded hover:opacity-75"
                style={{ color: 'var(--text-muted)' }}
              >
                <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
              </a>
            )}

            {repo.isNonGithub && (
              <PlatformBadge
                platformId={repo.platformId}
                nameZh={repo.platformNameZh}
                nameEn={repo.platformNameEn}
                lang={lang}
                onClick={onSelectPlatform ? () => onSelectPlatform(repo.platformId) : undefined}
              />
            )}

            {repo.releaseTag && (
              <span
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-mono-num border max-w-full truncate"
                style={{
                  borderColor: 'var(--border-default)',
                  color: 'var(--text-secondary)',
                  backgroundColor: 'var(--bg-canvas)',
                }}
              >
                <Tag className="w-2.5 h-2.5 shrink-0" aria-hidden="true" />
                {repo.releaseTag}
              </span>
            )}

            {repo.isNew && (
              <span
                className="px-2 py-0.5 rounded-full text-[10.5px] font-semibold"
                style={{ backgroundColor: 'var(--badge-new-bg)', color: 'var(--badge-new-text)' }}
              >
                {t(lang, 'newBadge')}
              </span>
            )}

            {repo.isNicheGem && (
              <span
                className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full text-[10.5px] font-semibold"
                style={{ backgroundColor: 'var(--badge-gem-bg)', color: 'var(--badge-gem-text)' }}
              >
                <Sparkles className="w-2.5 h-2.5" aria-hidden="true" />
                {t(lang, 'gemBadge')}
              </span>
            )}

            {repo.isJoss && (
              <span
                className="px-2 py-0.5 rounded-full text-[10.5px] font-semibold"
                style={{ backgroundColor: 'var(--accent-teal-soft)', color: 'var(--accent-teal)' }}
              >
                {hasJossSource || !repo.isNonGithub ? t(lang, 'jossBadge') : t(lang, 'paperBadge')}
              </span>
            )}

            {repo.isArchived && (
              <span
                className="px-2 py-0.5 rounded-full text-[10.5px]"
                style={{ backgroundColor: 'var(--bg-surface-alt)', color: 'var(--text-muted)' }}
              >
                {t(lang, 'archived')}
              </span>
            )}
          </div>

          <p
            className="mt-1.5 text-[13px] sm:text-sm leading-relaxed break-words [overflow-wrap:anywhere]"
            style={{ color: 'var(--text-primary)' }}
          >
            {primaryDesc ? highlightText(primaryDesc, query) : <span className="italic opacity-60">{t(lang, 'noDescription')}</span>}
          </p>
          {secondaryDesc && (
            <p
              className="mt-0.5 text-[11px] sm:text-xs leading-relaxed break-words [overflow-wrap:anywhere] flex items-baseline gap-1.5"
              style={{ color: 'var(--text-muted)' }}
            >
              <span
                className="px-1 py-px rounded text-[9px] font-mono-num shrink-0 border"
                style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
              >
                {secondaryDesc.tag}
              </span>
              <span>{highlightText(secondaryDesc.text, query)}</span>
            </p>
          )}

          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            {primaryDomain && (
              <button
                type="button"
                aria-label={`${t(lang, 'filterByDomain')}: ${lang === 'zh' ? primaryDomain.name_zh : primaryDomain.name_en}`}
                onClick={() => onSelectDomain(primaryDomain.id)}
                className="press px-2.5 py-0.5 rounded-full text-[11.5px] font-medium cursor-pointer max-w-full truncate border"
                style={{
                  backgroundColor: 'var(--accent-primary-soft)',
                  borderColor: 'transparent',
                  color: 'var(--text-primary)',
                }}
              >
                {lang === 'zh' ? primaryDomain.name_zh : primaryDomain.name_en}
              </button>
            )}

            {repo.subIdxs.slice(0, 2).map((si) => {
              const sub = catalog.subcategories[si];
              if (!sub) return null;
              return (
                <span
                  key={sub.id}
                  className="px-2.5 py-0.5 rounded-full text-[11.5px] max-w-full truncate border"
                  style={{
                    borderColor: 'var(--border-default)',
                    color: 'var(--text-secondary)',
                  }}
                >
                  {lang === 'zh' ? sub.name_zh : sub.name_en}
                </span>
              );
            })}

            {repo.topics.slice(0, 4).map((topic) => (
              <span
                key={topic}
                className="px-2 py-0.5 rounded-full text-[10.5px] font-mono-num border max-w-full break-all"
                style={{
                  borderColor: 'var(--border-default)',
                  color: 'var(--text-muted)',
                }}
              >
                #{topic}
              </span>
            ))}
          </div>
        </div>

        {/* Right Telemetry Column */}
        <div
          className="flex flex-wrap sm:flex-col items-center sm:items-end justify-between sm:justify-start gap-2 sm:gap-1 shrink-0 text-xs font-mono-num pt-1 sm:pt-0"
          style={{ color: 'var(--text-secondary)' }}
        >
          {(showStars || showForks) && (
            <div className="flex items-center gap-3">
              {showStars && (
                <span
                  aria-label={`${repo.stars.toLocaleString()} ${metricLabel(repo.metric, lang)}`}
                  title={metricLabel(repo.metric, lang)}
                  className="inline-flex items-center gap-1 font-semibold"
                  style={{ color: 'var(--text-primary)' }}
                >
                  <MetricIcon metric={repo.metric} className="w-3.5 h-3.5" />
                  {repo.stars.toLocaleString()}
                  {repo.starsDelta > 0 && (
                    <span className="text-[10px]" style={{ color: 'var(--accent-teal)' }}>
                      +{repo.starsDelta}
                    </span>
                  )}
                </span>
              )}
              {showForks && (
                <span
                  aria-label={`${repo.forks.toLocaleString()} forks`}
                  className="inline-flex items-center gap-1"
                  style={{ color: 'var(--text-muted)' }}
                >
                  <GitFork className="w-3 h-3" aria-hidden="true" />
                  {repo.forks.toLocaleString()}
                </span>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px]" style={{ color: 'var(--text-muted)' }}>
            {repo.language && <span>{repo.language}</span>}
            {repo.license && <span>· {repo.license}</span>}
            {dateText && <span>· {dateText}</span>}
          </div>
        </div>
      </div>
    </article>
  );
}
