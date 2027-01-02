import { useMemo, useState } from 'react';
import { ArrowLeft, ArrowRight, Lightbulb, Search } from 'lucide-react';
import type { LoadedCatalog } from '../data/loadCatalog';
import { safeHttpUrl } from '../data/safeUrl';
import { useResolvedRepos } from '../hooks/useResolvedRepos';
import { t, toBcp47 } from '../i18n/translations';
import type { BiText, Guide, Lang, RepoRecord } from '../types/catalog';
import { DomainIcon } from './DomainIcon';
import { ExternalIconLink } from './ExternalIconLink';
import { MetricCounter } from './MetricValue';
import { PlatformBadge } from './PlatformBadge';
import { RepoName } from './RepoRow';

interface GuidesViewProps {
  guides: Guide[] | null;
  failed: boolean;
  catalog: LoadedCatalog;
  lang: Lang;
  bilingualDesc: boolean;
  isHydratingFull: boolean;
  selectedId: string;
  onSelectGuide: (id: string) => void;
  onInspect: (repo: RepoRecord) => void;
  onBrowseDomain: (domainId: string) => void;
  onRetry: () => void;
}

const other = (lang: Lang): Lang => (lang === 'zh' ? 'en' : 'zh');

/** The text in the interface language, and, when bilingual mode is on, the other language below it. */
function Bi({ text, lang, bilingual, className, secondaryClassName }: {
  text: BiText;
  lang: Lang;
  bilingual: boolean;
  className?: string;
  secondaryClassName?: string;
}) {
  const second = other(lang);
  return (
    <>
      <p className={className}>{text[lang]}</p>
      {bilingual && text[second] && (
        <p lang={toBcp47(second)} className={secondaryClassName} style={{ color: 'var(--text-muted)' }}>
          {text[second]}
        </p>
      )}
    </>
  );
}

function matches(guide: Guide, needle: string): boolean {
  if (!needle) return true;
  const hay = [
    guide.id,
    guide.title.zh, guide.title.en,
    guide.ask.zh, guide.ask.en,
    guide.summary.zh, guide.summary.en,
    ...guide.steps.flatMap((s) => [s.tool, s.stage.zh, s.stage.en]),
  ].join(' ').toLowerCase();
  return needle.split(/\s+/).every((word) => hay.includes(word));
}

function shortName(fullName: string): string {
  return fullName.split('/').pop()?.split(':').pop() || fullName;
}

export function GuidesView({
  guides,
  failed,
  catalog,
  lang,
  bilingualDesc,
  isHydratingFull,
  selectedId,
  onSelectGuide,
  onInspect,
  onBrowseDomain,
  onRetry,
}: GuidesViewProps) {
  const [filter, setFilter] = useState('');
  const domainsById = useMemo(() => new Map(catalog.meta.domains.map((d) => [d.id, d])), [catalog.meta.domains]);
  const needle = filter.trim().toLowerCase();
  const visible = useMemo(() => (guides ?? []).filter((g) => matches(g, needle)), [guides, needle]);
  const selected = useMemo(
    () => (guides && selectedId ? guides.find((g) => g.id === selectedId) : undefined),
    [guides, selectedId],
  );
  const stepTools = useMemo(() => (selected ? selected.steps.map((s) => s.tool) : []), [selected]);
  const { map: resolvedRepos } = useResolvedRepos(catalog, stepTools);

  if (failed) {
    return (
      <div className="max-w-3xl mx-auto px-4 sm:px-8 py-16 text-center space-y-4">
        <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>{t(lang, 'guidesError')}</p>
        <button
          type="button"
          onClick={onRetry}
          className="press px-4 py-2 rounded-full border text-[13px] font-semibold cursor-pointer hover:bg-[var(--accent-primary-soft)]"
          style={{ borderColor: 'var(--border-default)' }}
        >
          {t(lang, 'retry')}
        </button>
      </div>
    );
  }

  if (!guides) {
    return (
      <p role="status" className="max-w-3xl mx-auto px-4 sm:px-8 py-16 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
        {t(lang, 'guidesLoading')}
      </p>
    );
  }

  const toolCount = new Set(guides.flatMap((g) => g.steps.map((s) => s.tool.toLowerCase()))).size;

  if (selected) {
    const domain = domainsById.get(selected.domain);
    const siblings = guides.filter((g) => g.domain === selected.domain && g.id !== selected.id);
    return (
      <article className="max-w-4xl mx-auto px-4 sm:px-8 py-8 sm:py-10 space-y-7" aria-labelledby="guide-title">
        <button
          type="button"
          onClick={() => onSelectGuide('')}
          className="press inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border text-[13px] font-medium cursor-pointer hover:bg-[var(--accent-primary-soft)]"
          style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
        >
          <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
          {t(lang, 'guideBack')}
        </button>

        <header className="space-y-3">
          {domain && (
            <p className="eyebrow flex items-center gap-1.5">
              <DomainIcon name={domain.icon} className="w-3.5 h-3.5" />
              {lang === 'zh' ? domain.name_zh : domain.name_en}
            </p>
          )}
          <h2 id="guide-title" className="font-display text-3xl sm:text-4xl leading-tight" style={{ color: 'var(--text-primary)' }}>
            {selected.title[lang]}
          </h2>
          <Bi
            text={selected.ask}
            lang={lang}
            bilingual={bilingualDesc}
            className="text-[15px] font-medium"
            secondaryClassName="text-[13px]"
          />
          <Bi
            text={selected.summary}
            lang={lang}
            bilingual={bilingualDesc}
            className="text-sm leading-relaxed"
            secondaryClassName="text-xs leading-relaxed"
          />
        </header>

        {selected.tip && (
          <aside
            className="flex gap-3 p-4 rounded-2xl border text-sm leading-relaxed"
            style={{ backgroundColor: 'var(--accent-teal-soft)', borderColor: 'var(--border-default)' }}
            aria-label={t(lang, 'guideTip')}
          >
            <Lightbulb className="w-4 h-4 mt-0.5 shrink-0" style={{ color: 'var(--accent-teal)' }} aria-hidden="true" />
            <div className="space-y-1">
              <Bi text={selected.tip} lang={lang} bilingual={bilingualDesc} secondaryClassName="text-xs" />
            </div>
          </aside>
        )}

        <ol className="space-y-3">
          {selected.steps.map((step, i) => {
            const repo = resolvedRepos.get(step.tool.toLowerCase());
            const href = repo ? safeHttpUrl(repo.url) : '';
            const showMetric = repo && (!repo.isNonGithub || repo.stars > 0);
            return (
              <li
                key={step.tool}
                className="repo-card p-4 sm:p-5 rounded-2xl border grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 sm:gap-x-4 gap-y-2 min-w-0"
              >
                <div className="col-start-1 row-start-1 row-span-3 flex flex-col items-center gap-1 pt-0.5">
                  <span
                    className="flex size-7 items-center justify-center rounded-full text-[12px] font-semibold font-mono-num"
                    style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--text-primary)' }}
                  >
                    <span className="sr-only">{t(lang, 'guideStepLabel', { n: i + 1 })}</span>
                    <span aria-hidden="true">{i + 1}</span>
                  </span>
                </div>
                <div className="col-start-2 min-w-0 flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span className="eyebrow">{step.stage[lang]}</span>
                  <h3 className="min-w-0 text-[15px] font-semibold tracking-tight">
                    {repo ? (
                      <button
                        type="button"
                        onClick={() => onInspect(repo)}
                        className="inline-flex min-h-6 min-w-6 items-center hover:underline underline-offset-4 text-left cursor-pointer break-all"
                      >
                        <span>
                          <RepoName fullName={repo.fullName} query="" />
                        </span>
                      </button>
                    ) : (
                      <span className="break-all">{step.tool}</span>
                    )}
                  </h3>
                  {repo?.isNonGithub && (
                    <PlatformBadge platformId={repo.platformId} nameZh={repo.platformNameZh} nameEn={repo.platformNameEn} lang={lang} />
                  )}
                  {href && repo && (
                    <ExternalIconLink
                      href={href}
                      label={`${t(lang, 'openOnPlatformPrefix')}${lang === 'zh' ? repo.platformNameZh : repo.platformNameEn}${t(lang, 'openOnPlatformSuffix')}: ${repo.fullName}`}
                    />
                  )}
                </div>
                <div className="col-start-2 min-w-0 space-y-1">
                  <Bi
                    text={step.why}
                    lang={lang}
                    bilingual={bilingualDesc}
                    className="text-[13.5px] leading-relaxed"
                    secondaryClassName="text-xs leading-relaxed"
                  />
                </div>
                <div className="col-start-2 min-w-0 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] font-mono-num" style={{ color: 'var(--text-muted)' }}>
                  {repo ? (
                    <>
                      {showMetric && <MetricCounter metric={repo.metric} value={repo.stars} lang={lang} display="glyph" />}
                      <span>{repo.language}</span>
                      {repo.license && <span>{repo.license}</span>}
                      {repo.isArchived && <span>{t(lang, 'archived')}</span>}
                      <button
                        type="button"
                        onClick={() => onInspect(repo)}
                        className="press inline-flex min-h-6 min-w-6 items-center gap-0.5 px-1 font-sans font-medium cursor-pointer hover:underline underline-offset-4"
                        style={{ color: 'var(--text-secondary)' }}
                        aria-label={`${t(lang, 'guideDetails')}: ${repo.fullName}`}
                      >
                        {t(lang, 'guideDetails')}
                        <ArrowRight className="w-3 h-3" aria-hidden="true" />
                      </button>
                    </>
                  ) : (
                    <span>{isHydratingFull ? t(lang, 'guidesLoading') : t(lang, 'guideToolMissing')}</span>
                  )}
                </div>
              </li>
            );
          })}
        </ol>

        <footer className="flex flex-wrap items-center gap-2 pt-2">
          {domain && (
            <button
              type="button"
              onClick={() => onBrowseDomain(domain.id)}
              className="press inline-flex items-center gap-1.5 h-10 px-4 rounded-full text-[13px] font-semibold cursor-pointer"
              style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--accent-primary-fg)' }}
            >
              <DomainIcon name={domain.icon} className="w-3.5 h-3.5" />
              {t(lang, 'guideBrowseDomain', { domain: lang === 'zh' ? domain.name_zh : domain.name_en })}
            </button>
          )}
          {siblings.map((g) => (
            <button
              key={g.id}
              type="button"
              onClick={() => onSelectGuide(g.id)}
              className="press inline-flex items-center h-10 px-4 rounded-full border text-[13px] font-medium cursor-pointer hover:bg-[var(--accent-primary-soft)]"
              style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
            >
              {g.title[lang]}
            </button>
          ))}
        </footer>
      </article>
    );
  }

  return (
    <section className="max-w-[1360px] mx-auto px-4 sm:px-8 py-8 sm:py-10 space-y-6" aria-labelledby="guides-title">
      <header className="space-y-3 max-w-3xl">
        <p className="eyebrow">{t(lang, 'tabGuides')} · {guides.length}</p>
        <h2 id="guides-title" className="font-display text-3xl sm:text-4xl leading-tight" style={{ color: 'var(--text-primary)' }}>
          {t(lang, 'guidesTitle')}
        </h2>
        <p className="text-sm leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
          {t(lang, 'guidesIntro', { count: guides.length, tools: toolCount })}
        </p>
        {selectedId && (
          <p role="status" className="text-xs" style={{ color: 'var(--text-muted)' }}>
            {t(lang, 'guideNotFound')}
          </p>
        )}
      </header>

      <label className="relative block max-w-md">
        <span className="sr-only">{t(lang, 'guidesFilterLabel')}</span>
        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: 'var(--text-muted)' }} aria-hidden="true" />
        <input
          type="search"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder={t(lang, 'guidesFilterPlaceholder')}
          className="w-full h-10 pl-10 pr-4 rounded-full border text-[13.5px] outline-none focus-visible:ring-2 focus-visible:ring-[#3291FF]"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)', color: 'var(--text-primary)' }}
        />
      </label>

      {visible.length === 0 ? (
        <p className="py-10 text-sm" style={{ color: 'var(--text-muted)' }}>{t(lang, 'guidesNoMatch')}</p>
      ) : (
        <ul className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
          {visible.map((g) => {
            const domain = domainsById.get(g.domain);
            return (
              <li key={g.id} className="min-w-0">
                <button
                  type="button"
                  onClick={() => onSelectGuide(g.id)}
                  className="repo-card press w-full h-full text-left p-5 rounded-2xl border flex flex-col gap-3 cursor-pointer"
                >
                  {domain && (
                    <span className="eyebrow flex items-center gap-1.5">
                      <DomainIcon name={domain.icon} className="w-3.5 h-3.5" />
                      {lang === 'zh' ? domain.name_zh : domain.name_en}
                    </span>
                  )}
                  <span className="block text-[16px] font-semibold tracking-tight" style={{ color: 'var(--text-primary)' }}>
                    {g.title[lang]}
                  </span>
                  <span className="block text-[13px] leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                    {g.ask[lang]}
                  </span>
                  <span className="mt-auto flex flex-wrap items-center gap-1.5 pt-1">
                    <span className="text-[11.5px] font-semibold font-mono-num mr-1" style={{ color: 'var(--text-muted)' }}>
                      {t(lang, 'guideToolsCount', { count: g.steps.length })}
                    </span>
                    {g.steps.slice(0, 4).map((s) => (
                      <span
                        key={s.tool}
                        className="px-2 py-0.5 rounded-full border text-[11px] font-mono-num max-w-[9rem] truncate"
                        style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                      >
                        {shortName(s.tool)}
                      </span>
                    ))}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
