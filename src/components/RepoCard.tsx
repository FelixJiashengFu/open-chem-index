import { ArrowUpRight, GitFork, Sparkles, Star } from 'lucide-react';
import { getBilingualDescription } from '../data/bilingualDesc';
import type { LoadedCatalog } from '../data/loadCatalog';
import { t } from '../i18n/translations';
import type { Lang, RepoRecord } from '../types/catalog';
import { PlatformBadge } from './PlatformBadge';
import { highlightText } from './RepoRow';

interface RepoCardProps {
  repo: RepoRecord;
  catalog: LoadedCatalog;
  lang: Lang;
  bilingualDesc: boolean;
  query: string;
  onInspect: (repo: RepoRecord) => void;
  onSelectDomain: (domId: string) => void;
  onSelectPlatform?: (platformId: string) => void;
}

export function RepoCard({
  repo,
  catalog,
  lang,
  bilingualDesc,
  query,
  onInspect,
  onSelectDomain,
  onSelectPlatform,
}: RepoCardProps) {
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
    <article
      className="p-4 rounded-xl border flex flex-col justify-between gap-3 transition-colors hover:border-[var(--border-strong)] min-w-0"
      style={{
        backgroundColor: 'var(--bg-surface)',
        borderColor: 'var(--border-default)',
      }}
    >
      <div className="min-w-0">
        <div className="flex items-start justify-between gap-2">
          <button
            type="button"
            onClick={() => onInspect(repo)}
            className="font-mono-num text-sm font-semibold hover:underline text-left cursor-pointer break-all"
            style={{ color: 'var(--accent-primary)' }}
          >
            {highlightText(repo.fullName, query)}
          </button>
          {repo.url && (
            <a
              href={repo.url}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`Open ${repo.fullName} on ${platformLabel}`}
              className="p-0.5 rounded hover:opacity-75 shrink-0"
              style={{ color: 'var(--text-muted)' }}
            >
              <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
            </a>
          )}
        </div>

        <div className="mt-1.5 flex flex-wrap gap-1">
          {repo.isNonGithub && (
            <PlatformBadge
              platformId={repo.platformId}
              nameZh={repo.platformNameZh}
              nameEn={repo.platformNameEn}
              lang={lang}
              onClick={onSelectPlatform ? () => onSelectPlatform(repo.platformId) : undefined}
            />
          )}
          {repo.isNicheGem && (
            <span
              className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[10px] font-semibold"
              style={{ backgroundColor: 'var(--badge-gem-bg)', color: 'var(--badge-gem-text)' }}
            >
              <Sparkles className="w-2.5 h-2.5" aria-hidden="true" />
              {t(lang, 'gemBadge')}
            </span>
          )}
          {repo.isNew && (
            <span
              className="px-1.5 py-0.5 rounded text-[10px] font-semibold"
              style={{ backgroundColor: 'var(--badge-new-bg)', color: 'var(--badge-new-text)' }}
            >
              {t(lang, 'newBadge')}
            </span>
          )}
          {repo.isJoss && (
            <span
              className="px-1.5 py-0.5 rounded text-[10px] font-semibold"
              style={{ backgroundColor: 'var(--accent-teal-soft)', color: 'var(--accent-teal)' }}
            >
              {hasJossSource || !repo.isNonGithub ? t(lang, 'jossBadge') : t(lang, 'paperBadge')}
            </span>
          )}
          {repo.isArchived && (
            <span
              className="px-1.5 py-0.5 rounded text-[10px]"
              style={{ backgroundColor: 'var(--bg-surface-alt)', color: 'var(--text-muted)' }}
            >
              {t(lang, 'archived')}
            </span>
          )}
          {repo.releaseTag && (
            <span
              className="px-1.5 py-0.5 rounded text-[10px] font-mono-num border max-w-full truncate"
              style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
            >
              {repo.releaseTag}
            </span>
          )}
        </div>

        <p
          className="mt-2 text-xs leading-relaxed line-clamp-2 break-words [overflow-wrap:anywhere]"
          style={{ color: 'var(--text-primary)' }}
        >
          {primaryDesc ? highlightText(primaryDesc, query) : <span className="italic opacity-60">No description</span>}
        </p>
        {secondaryDesc && (
          <p
            className="mt-1 text-[11px] leading-relaxed line-clamp-2 break-words [overflow-wrap:anywhere] flex items-baseline gap-1"
            style={{ color: 'var(--text-muted)' }}
          >
            <span
              className="px-1 py-px rounded text-[9px] font-mono-num shrink-0 border"
              style={{ borderColor: 'var(--border-default)' }}
            >
              {secondaryDesc.tag}
            </span>
            <span>{highlightText(secondaryDesc.text, query)}</span>
          </p>
        )}
      </div>

      <div className="space-y-2 pt-2 border-t" style={{ borderColor: 'var(--border-default)' }}>
        <div className="flex flex-wrap gap-1">
          {primaryDomain && (
            <button
              type="button"
              aria-label={`${t(lang, 'filterByDomain')}: ${lang === 'zh' ? primaryDomain.name_zh : primaryDomain.name_en}`}
              onClick={() => onSelectDomain(primaryDomain.id)}
              className="px-2 py-0.5 rounded text-[11px] font-medium cursor-pointer max-w-full truncate"
              style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--accent-primary)' }}
            >
              {lang === 'zh' ? primaryDomain.name_zh : primaryDomain.name_en}
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 text-[11px] font-mono-num" style={{ color: 'var(--text-muted)' }}>
          {(showStars || showForks) ? (
            <div className="flex items-center gap-2.5">
              {showStars && (
                <span
                  aria-label={`${repo.stars.toLocaleString()} stars`}
                  className="inline-flex items-center gap-1 font-semibold"
                  style={{ color: 'var(--text-primary)' }}
                >
                  <Star className="w-3 h-3" style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />
                  {repo.stars.toLocaleString()}
                </span>
              )}
              {showForks && (
                <span aria-label={`${repo.forks.toLocaleString()} forks`} className="inline-flex items-center gap-1">
                  <GitFork className="w-3 h-3" aria-hidden="true" />
                  {repo.forks.toLocaleString()}
                </span>
              )}
            </div>
          ) : (
            <span className="truncate">{repo.license || platformLabel}</span>
          )}
          <span className="truncate">
            {[repo.language, dateText].filter(Boolean).join(' · ')}
          </span>
        </div>
      </div>
    </article>
  );
}
