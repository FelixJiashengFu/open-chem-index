import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowUpRight, Check, Copy, ExternalLink, GitFork, Star, Terminal, X } from 'lucide-react';
import { getBilingualDescription } from '../data/bilingualDesc';
import type { LoadedCatalog } from '../data/loadCatalog';
import { findSimilarRepos } from '../data/searchEngine';
import { SOURCE_LABELS, t } from '../i18n/translations';
import type { Lang, RepoRecord } from '../types/catalog';
import { PlatformBadge } from './PlatformBadge';

interface RepoDrawerProps {
  repo: RepoRecord | null;
  catalog: LoadedCatalog;
  lang: Lang;
  onClose: () => void;
  onInspect: (repo: RepoRecord) => void;
  onSelectDomain: (domId: string) => void;
  onSelectPlatform?: (platformId: string) => void;
}

export function RepoDrawer({
  repo,
  catalog,
  lang,
  onClose,
  onInspect,
  onSelectDomain,
  onSelectPlatform,
}: RepoDrawerProps) {
  const closeBtnRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);
  const isOpen = repo !== null;

  useEffect(() => {
    if (!isOpen) return;
    const prevFocus = document.activeElement as HTMLElement | null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    closeBtnRef.current?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
        return;
      }
      if (e.key === 'Tab' && panelRef.current) {
        const focusable = panelRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        );
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKey);
      prevFocus?.focus();
    };
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!repo) return;
    setCopiedCmd(null);
    panelRef.current?.scrollTo({ top: 0 });
  }, [repo?.id]);

  const similar = useMemo(() => (repo ? findSimilarRepos(catalog, repo, 6) : []), [catalog, repo]);

  if (!repo) return null;

  const platformLabel = lang === 'zh' ? repo.platformNameZh : repo.platformNameEn;
  const openPlatformLabel = `${t(lang, 'openOnPlatformPrefix')}${platformLabel}${t(lang, 'openOnPlatformSuffix')}`;

  const commands: { kind: string; cmd: string }[] = [];
  if (!repo.isNonGithub) {
    commands.push({ kind: 'git', cmd: `git clone https://github.com/${repo.fullName}.git` });
    commands.push({ kind: 'gh', cmd: `gh repo clone ${repo.fullName}` });
    if (repo.installCmd) {
      commands.push({ kind: 'install', cmd: repo.installCmd });
    }
  } else {
    if (repo.installCmd) {
      commands.push({ kind: 'install', cmd: repo.installCmd });
    } else if (repo.platformId === 'gitlab' && repo.url) {
      commands.push({ kind: 'git', cmd: `git clone ${repo.url.replace(/\/$/, '')}.git` });
    }
  }

  const copy = async (text: string, kind: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedCmd(kind);
      setTimeout(() => setCopiedCmd(null), 1500);
    } catch {
      // ignore
    }
  };

  const matchedDomains = catalog.meta.domains.filter((_, i) => (repo.domMask & (1 << i)) !== 0);
  const matchedSources = catalog.meta.sources.filter((_, i) => (repo.srcMask & (1 << i)) !== 0);
  const homepageHref = repo.homepage
    ? repo.homepage.startsWith('http')
      ? repo.homepage
      : `https://${repo.homepage}`
    : '';
  const showHomepage = Boolean(homepageHref) && homepageHref.replace(/\/$/, '') !== repo.url.replace(/\/$/, '');

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={repo.fullName}>
      <div className="fixed inset-0 bg-black/50" onClick={onClose} aria-hidden="true" />
      <div
        ref={panelRef}
        className="relative z-10 w-full max-w-xl h-full overflow-y-auto border-l p-4 sm:p-6 space-y-5"
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderColor: 'var(--border-default)',
        }}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-mono-num text-lg font-bold break-all" style={{ color: 'var(--accent-primary)' }}>
                {repo.fullName}
              </h2>
              {repo.isNonGithub && (
                <PlatformBadge
                  platformId={repo.platformId}
                  nameZh={repo.platformNameZh}
                  nameEn={repo.platformNameEn}
                  lang={lang}
                  onClick={
                    onSelectPlatform
                      ? () => {
                          onSelectPlatform(repo.platformId);
                          onClose();
                        }
                      : undefined
                  }
                />
              )}
            </div>
            <div className="mt-2 space-y-1.5">
              {(() => {
                const bi = getBilingualDescription(repo, catalog, catalog.descZhMap);
                return (
                  <>
                    <p
                      className="text-sm leading-relaxed break-words [overflow-wrap:anywhere]"
                      style={{ color: 'var(--text-primary)' }}
                    >
                      {bi.zh || bi.en || 'No description'}
                    </p>
                    {bi.en && bi.en !== bi.zh && (
                      <p
                        className="text-xs leading-relaxed break-words [overflow-wrap:anywhere] flex items-baseline gap-1.5"
                        style={{ color: 'var(--text-muted)' }}
                      >
                        <span
                          className="px-1 py-px rounded text-[9px] font-mono-num shrink-0 border"
                          style={{ borderColor: 'var(--border-default)' }}
                        >
                          EN
                        </span>
                        <span>{bi.en}</span>
                      </p>
                    )}
                  </>
                );
              })()}
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label={t(lang, 'close')}
            className="p-2 rounded-lg border shrink-0 cursor-pointer"
            style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {/* Actions */}
        <div className="flex flex-wrap gap-2">
          {repo.url && (
            <a
              href={repo.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition-opacity hover:opacity-90"
              style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--accent-primary-fg)' }}
            >
              <span>{openPlatformLabel}</span>
              <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
            </a>
          )}

          {showHomepage && (
            <a
              href={homepageHref}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold border"
              style={{ borderColor: 'var(--border-default)', color: 'var(--text-primary)' }}
            >
              <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
              <span>{t(lang, 'openHomepage')}</span>
            </a>
          )}
        </div>

        {/* Metrics */}
        <div
          className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 p-3 rounded-xl border text-xs font-mono-num"
          style={{ backgroundColor: 'var(--bg-canvas)', borderColor: 'var(--border-default)' }}
        >
          {!repo.isNonGithub ? (
            <>
              <div className="min-w-0">
                <div style={{ color: 'var(--text-muted)' }}>Stars</div>
                <div className="mt-0.5 font-semibold flex items-center gap-1">
                  <Star className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />
                  {repo.stars.toLocaleString()}
                </div>
              </div>
              <div className="min-w-0">
                <div style={{ color: 'var(--text-muted)' }}>Forks</div>
                <div className="mt-0.5 font-semibold flex items-center gap-1">
                  <GitFork className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  {repo.forks.toLocaleString()}
                </div>
              </div>
            </>
          ) : (
            <>
              <div className="min-w-0">
                <div style={{ color: 'var(--text-muted)' }}>{t(lang, 'platformLabel')}</div>
                <div className="mt-0.5 font-semibold truncate">{platformLabel}</div>
              </div>
              <div className="min-w-0">
                {repo.stars > 0 ? (
                  <>
                    <div style={{ color: 'var(--text-muted)' }}>Stars</div>
                    <div className="mt-0.5 font-semibold flex items-center gap-1">
                      <Star className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />
                      {repo.stars.toLocaleString()}
                    </div>
                  </>
                ) : repo.releaseTag ? (
                  <>
                    <div style={{ color: 'var(--text-muted)' }}>{t(lang, 'releaseLabel')}</div>
                    <div className="mt-0.5 font-semibold truncate">{repo.releaseTag}</div>
                  </>
                ) : (
                  <>
                    <div style={{ color: 'var(--text-muted)' }}>{t(lang, 'createdLabel')}</div>
                    <div className="mt-0.5 font-semibold truncate">{repo.createdDate || '—'}</div>
                  </>
                )}
              </div>
            </>
          )}
          <div className="min-w-0">
            <div style={{ color: 'var(--text-muted)' }}>Language</div>
            <div className="mt-0.5 font-semibold truncate">{repo.language}</div>
          </div>
          <div className="min-w-0">
            <div style={{ color: 'var(--text-muted)' }}>License</div>
            <div className="mt-0.5 font-semibold truncate">{repo.license || '—'}</div>
          </div>
        </div>

        {/* Clone / Install Commands */}
        {commands.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
              {repo.isNonGithub ? t(lang, 'installCommand') : t(lang, 'cloneRepo')}
            </h3>
            {commands.map((item) => (
              <div
                key={item.kind}
                className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border text-xs font-mono-num"
                style={{ backgroundColor: 'var(--bg-canvas)', borderColor: 'var(--border-default)' }}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <Terminal className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--text-muted)' }} aria-hidden="true" />
                  <span className="truncate">{item.cmd}</span>
                </div>
                <button
                  type="button"
                  aria-label={`${t(lang, 'copy')}: ${item.cmd}`}
                  onClick={() => copy(item.cmd, item.kind)}
                  className="shrink-0 inline-flex items-center gap-1 px-2 py-1 rounded border text-[11px] cursor-pointer"
                  style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                >
                  {copiedCmd === item.kind ? (
                    <Check className="w-3 h-3" aria-hidden="true" />
                  ) : (
                    <Copy className="w-3 h-3" aria-hidden="true" />
                  )}
                  <span>{copiedCmd === item.kind ? t(lang, 'copied') : t(lang, 'copy')}</span>
                </button>
              </div>
            ))}
          </div>
        )}

        {/* Domains & Subcategories */}
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--text-muted)' }}>
            {t(lang, 'allDomainsLabel')}
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {matchedDomains.map((d) => (
              <button
                key={d.id}
                type="button"
                onClick={() => {
                  onSelectDomain(d.id);
                  onClose();
                }}
                className="px-2.5 py-1 rounded-md text-xs font-medium cursor-pointer"
                style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--accent-primary)' }}
              >
                {lang === 'zh' ? d.name_zh : d.name_en}
              </button>
            ))}
            {repo.subIdxs.map((si) => {
              const s = catalog.subcategories[si];
              if (!s) return null;
              return (
                <span
                  key={s.id}
                  className="px-2.5 py-1 rounded-md text-xs"
                  style={{ backgroundColor: 'var(--bg-surface-alt)', color: 'var(--text-secondary)' }}
                >
                  {lang === 'zh' ? s.name_zh : s.name_en}
                </span>
              );
            })}
          </div>
        </div>

        {/* Discovery Provenance */}
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--text-muted)' }}>
            {t(lang, 'discoveryChannels')}
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {matchedSources.map((src) => (
              <span
                key={src}
                className="px-2 py-0.5 rounded text-xs font-medium"
                style={{ backgroundColor: 'var(--accent-teal-soft)', color: 'var(--accent-teal)' }}
              >
                {SOURCE_LABELS[src]?.[lang] || src}
              </span>
            ))}
          </div>
        </div>

        {/* Topics */}
        {repo.topics.length > 0 && (
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--text-muted)' }}>
              {t(lang, 'allTopics')}
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {repo.topics.map((tp) => (
                <span
                  key={tp}
                  className="px-2 py-0.5 rounded text-xs font-mono-num border"
                  style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                >
                  #{tp}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Similar Repos */}
        {similar.length > 0 && (
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--text-muted)' }}>
              {t(lang, 'similarRepos')}
            </h3>
            <div className="space-y-2">
              {similar.map((sim) => (
                <button
                  key={sim.fullName}
                  type="button"
                  onClick={() => onInspect(sim)}
                  className="w-full text-left p-2.5 rounded-lg border hover:border-[var(--border-strong)] transition-colors cursor-pointer"
                  style={{ backgroundColor: 'var(--bg-canvas)', borderColor: 'var(--border-default)' }}
                >
                  <div className="flex items-center justify-between gap-2 min-w-0">
                    <span className="font-mono-num text-xs font-semibold truncate" style={{ color: 'var(--accent-primary)' }}>
                      {sim.fullName}
                    </span>
                    <span className="font-mono-num text-[11px] shrink-0" style={{ color: 'var(--text-muted)' }}>
                      {!sim.isNonGithub || sim.stars > 0
                        ? `★ ${sim.stars.toLocaleString()} · ${sim.language}`
                        : `${lang === 'zh' ? sim.platformNameZh : sim.platformNameEn} · ${sim.language}`}
                    </span>
                  </div>
                  <p className="mt-1 text-xs line-clamp-1" style={{ color: 'var(--text-secondary)' }}>
                    {sim.desc}
                  </p>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
