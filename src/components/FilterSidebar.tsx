import { useEffect, useRef, useState } from 'react';
import { RotateCcw, X } from 'lucide-react';
import { SOURCE_LABELS, t } from '../i18n/translations';
import type {
  CatalogMeta,
  FilterState,
  FreshnessFilter,
  Lang,
  PlatformMeta,
  QuickPreset,
  StarBucket,
} from '../types/catalog';

interface FilterSidebarProps {
  meta: CatalogMeta;
  platforms: PlatformMeta[];
  filters: FilterState;
  lang: Lang;
  version: string;
  onUpdate: (patch: Partial<FilterState>) => void;
  onReset: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function FilterSidebar({
  meta,
  platforms,
  filters,
  lang,
  version,
  onUpdate,
  onReset,
  mobileOpen,
  onCloseMobile,
}: FilterSidebarProps) {
  const [showAllLangs, setShowAllLangs] = useState(false);
  const [showAllChannels, setShowAllChannels] = useState(false);
  const mobileCloseRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!mobileOpen) return;
    const prevFocus = document.activeElement as HTMLElement | null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    mobileCloseRef.current?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCloseMobile();
    };
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKey);
      prevFocus?.focus();
    };
  }, [mobileOpen, onCloseMobile]);

  const presets: { id: QuickPreset; label: string }[] = [
    { id: 'all', label: t(lang, 'presetAll') },
    { id: 'beyond-github', label: t(lang, 'presetBeyondGithub') },
    { id: 'niche', label: t(lang, 'presetNiche') },
    { id: 'new', label: t(lang, 'presetNew') },
    { id: 'active90', label: t(lang, 'presetActive') },
    { id: 'joss', label: t(lang, 'presetJoss') },
    { id: 'systems', label: t(lang, 'presetSystems') },
    { id: 'awesome', label: t(lang, 'presetAwesome') },
  ];

  const populatedPlatforms = platforms.filter((p) => p.count > 0 || filters.platform === p.id);
  const activeSources = [...meta.sources]
    .filter((src) => (meta.channel_stats?.[src] ?? 0) > 0 || filters.source === src)
    .sort((a, b) => (meta.channel_stats?.[b] ?? 0) - (meta.channel_stats?.[a] ?? 0));
  const visibleSources = showAllChannels ? activeSources : activeSources.slice(0, 10);

  const starBuckets: { id: StarBucket; label: string }[] = [
    { id: 'all', label: t(lang, 'starAll') },
    { id: '500+', label: t(lang, 'star500') },
    { id: '100-499', label: t(lang, 'star100') },
    { id: '20-99', label: t(lang, 'star20') },
    { id: '1-19', label: t(lang, 'star1') },
  ];

  const freshnessOptions: { id: FreshnessFilter; label: string }[] = [
    { id: 'all', label: t(lang, 'freshAll') },
    { id: '30d', label: t(lang, 'fresh30') },
    { id: '180d', label: t(lang, 'fresh180') },
    { id: '365d', label: t(lang, 'fresh365') },
  ];

  const visibleLangs = showAllLangs ? meta.languages.slice(0, 40) : meta.languages.slice(0, 12);

  const content = (
    <div className="space-y-6 text-[13px]">
      <div className="flex items-center justify-between">
        <span className="px-2.5 font-semibold text-sm">{t(lang, 'filtersBtn')}</span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onReset}
            className="press inline-flex items-center gap-1 px-2.5 py-1 rounded-full border text-[12px] hover:bg-[var(--accent-primary-soft)] cursor-pointer"
            style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
          >
            <RotateCcw className="w-3 h-3" aria-hidden="true" />
            <span>{t(lang, 'resetFilters')}</span>
          </button>
          <button
            ref={mobileCloseRef}
            type="button"
            onClick={onCloseMobile}
            aria-label={t(lang, 'close')}
            className="lg:hidden p-1.5 rounded-full border cursor-pointer"
            style={{ borderColor: 'var(--border-default)' }}
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Quick Views */}
      <div>
        <h3 className="mb-1.5 px-2.5 text-[12px] font-medium" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'quickViews')}
        </h3>
        <div className="space-y-1">
          {presets.map((p) => {
            const active = filters.preset === p.id;
            return (
              <button
                key={p.id}
                type="button"
                aria-pressed={active}
                onClick={() => onUpdate({ preset: p.id })}
                className="w-full text-left px-2.5 py-1.5 rounded-lg transition-colors cursor-pointer press"
                style={{
                  backgroundColor: active ? 'var(--accent-primary-soft)' : 'transparent',
                  color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                  fontWeight: active ? 600 : 400,
                }}
              >
                {p.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Platform */}
      {populatedPlatforms.length > 1 && (
        <div>
          <h3 className="mb-1.5 px-2.5 text-[12px] font-medium" style={{ color: 'var(--text-muted)' }}>
            {t(lang, 'platformFacet')}
          </h3>
          <div className="space-y-1 max-h-60 overflow-y-auto scroll-py-3 pr-1">
            <button
              type="button"
              aria-pressed={!filters.platform}
              onClick={() => onUpdate({ platform: '' })}
              className="w-full text-left px-2.5 py-1 rounded-lg cursor-pointer press"
              style={{
                backgroundColor: !filters.platform ? 'var(--accent-primary-soft)' : 'transparent',
                color: !filters.platform ? 'var(--text-primary)' : 'var(--text-secondary)',
                fontWeight: !filters.platform ? 600 : 400,
              }}
            >
              {t(lang, 'allPlatforms')}
            </button>
            {populatedPlatforms.map((plat) => {
              const active = filters.platform === plat.id;
              return (
                <button
                  key={plat.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onUpdate({ platform: active ? '' : plat.id })}
                  className="w-full flex items-center justify-between gap-2 px-2.5 py-1 rounded-lg cursor-pointer press"
                  style={{
                    backgroundColor: active ? 'var(--accent-primary-soft)' : 'transparent',
                    color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                    fontWeight: active ? 600 : 400,
                  }}
                >
                  <span className="truncate">{lang === 'zh' ? plat.name_zh : plat.name_en}</span>
                  <span className="font-mono-num text-[11px] shrink-0" style={{ color: 'var(--text-muted)' }}>
                    {plat.count.toLocaleString()}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Star Scale */}
      <div>
        <h3 className="mb-1.5 px-2.5 text-[12px] font-medium" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'starBucket')}
        </h3>
        <div className="space-y-1">
          {starBuckets.map((b) => {
            const active = filters.stars === b.id;
            return (
              <button
                key={b.id}
                type="button"
                aria-pressed={active}
                onClick={() => onUpdate({ stars: b.id })}
                className="w-full text-left px-2.5 py-1.5 rounded-lg transition-colors cursor-pointer press"
                style={{
                  backgroundColor: active ? 'var(--accent-primary-soft)' : 'transparent',
                  color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                  fontWeight: active ? 600 : 400,
                }}
              >
                {b.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Freshness */}
      <div>
        <h3 className="mb-1.5 px-2.5 text-[12px] font-medium" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'freshnessFacet')}
        </h3>
        <div className="space-y-1">
          {freshnessOptions.map((f) => {
            const active = filters.freshness === f.id;
            return (
              <button
                key={f.id}
                type="button"
                aria-pressed={active}
                onClick={() => onUpdate({ freshness: f.id })}
                className="w-full text-left px-2.5 py-1.5 rounded-lg transition-colors cursor-pointer press"
                style={{
                  backgroundColor: active ? 'var(--accent-primary-soft)' : 'transparent',
                  color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                  fontWeight: active ? 600 : 400,
                }}
              >
                {f.label}
              </button>
            );
          })}
        </div>
        <label className="mt-2.5 flex items-center gap-2 px-2.5 cursor-pointer select-none" style={{ color: 'var(--text-secondary)' }}>
          <input
            type="checkbox"
            checked={filters.hideArchived}
            onChange={(e) => onUpdate({ hideArchived: e.target.checked })}
            className="rounded accent-[var(--accent-primary)]"
          />
          <span>{t(lang, 'hideArchived')}</span>
        </label>
      </div>

      {/* Language */}
      <div>
        <h3 className="mb-1.5 px-2.5 text-[12px] font-medium" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'languageFacet')}
        </h3>
        <div className="space-y-1 max-h-60 overflow-y-auto scroll-py-3 pr-1">
          <button
            type="button"
            aria-pressed={!filters.lang}
            onClick={() => onUpdate({ lang: '' })}
            className="w-full flex items-center justify-between px-2.5 py-1 rounded-lg cursor-pointer press"
            style={{
              backgroundColor: !filters.lang ? 'var(--accent-primary-soft)' : 'transparent',
              color: !filters.lang ? 'var(--text-primary)' : 'var(--text-secondary)',
              fontWeight: !filters.lang ? 600 : 400,
            }}
          >
            <span>{t(lang, 'allLanguages')}</span>
          </button>
          {visibleLangs.map((l) => {
            const active = filters.lang.toLowerCase() === l.name.toLowerCase();
            return (
              <button
                key={l.name}
                type="button"
                aria-pressed={active}
                onClick={() => onUpdate({ lang: active ? '' : l.name })}
                className="w-full flex items-center justify-between gap-2 px-2.5 py-1 rounded-lg cursor-pointer press"
                style={{
                  backgroundColor: active ? 'var(--accent-primary-soft)' : 'transparent',
                  color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                  fontWeight: active ? 600 : 400,
                }}
              >
                <span className="truncate">{l.name}</span>
                <span className="font-mono-num text-[11px] shrink-0" style={{ color: 'var(--text-muted)' }}>
                  {l.count.toLocaleString()}
                </span>
              </button>
            );
          })}
        </div>
        {meta.languages.length > 12 && (
          <button
            type="button"
            aria-expanded={showAllLangs}
            onClick={() => setShowAllLangs((v) => !v)}
            className="mt-1.5 inline-flex items-center min-h-6 min-w-6 px-2.5 py-1 text-[12px] font-medium cursor-pointer hover:underline underline-offset-4"
            style={{ color: 'var(--text-secondary)' }}
          >
            {showAllLangs ? t(lang, 'showLess') : t(lang, 'showAll')}
          </button>
        )}
      </div>

      {/* Discovery Channel */}
      <div>
        <h3 className="mb-1.5 px-2.5 text-[12px] font-medium" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'channelFacet')}
        </h3>
        <div className="space-y-1 max-h-60 overflow-y-auto scroll-py-3 pr-1">
          <button
            type="button"
            aria-pressed={!filters.source}
            onClick={() => onUpdate({ source: '' })}
            className="w-full text-left px-2.5 py-1 rounded-lg cursor-pointer press"
            style={{
              backgroundColor: !filters.source ? 'var(--accent-primary-soft)' : 'transparent',
              color: !filters.source ? 'var(--text-primary)' : 'var(--text-secondary)',
              fontWeight: !filters.source ? 600 : 400,
            }}
          >
            {t(lang, 'allChannels')}
          </button>
          {visibleSources.map((src) => {
            const active = filters.source === src;
            const label = SOURCE_LABELS[src]?.[lang] || src;
            const cnt = meta.channel_stats?.[src] ?? 0;
            return (
              <button
                key={src}
                type="button"
                aria-pressed={active}
                onClick={() => onUpdate({ source: active ? '' : src })}
                className="w-full flex items-center justify-between gap-2 px-2.5 py-1 rounded-lg cursor-pointer press"
                style={{
                  backgroundColor: active ? 'var(--accent-primary-soft)' : 'transparent',
                  color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                  fontWeight: active ? 600 : 400,
                }}
              >
                <span className="truncate">{label}</span>
                <span className="font-mono-num text-[11px] shrink-0" style={{ color: 'var(--text-muted)' }}>
                  {cnt.toLocaleString()}
                </span>
              </button>
            );
          })}
        </div>
        {activeSources.length > 10 && (
          <button
            type="button"
            aria-expanded={showAllChannels}
            onClick={() => setShowAllChannels((v) => !v)}
            className="mt-1.5 inline-flex items-center min-h-6 min-w-6 px-2.5 py-1 text-[12px] font-medium cursor-pointer hover:underline underline-offset-4"
            style={{ color: 'var(--text-secondary)' }}
          >
            {showAllChannels ? t(lang, 'showLess') : t(lang, 'showAll')}
          </button>
        )}
      </div>

      {/* License */}
      <div>
        <h3 className="mb-1.5 px-2.5 text-[12px] font-medium" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'licenseFacet')}
        </h3>
        <select
          aria-label={t(lang, 'licenseFacet')}
          value={filters.license}
          onChange={(e) => onUpdate({ license: e.target.value })}
          className="pill-select w-full px-3 py-2 rounded-full border text-[13px]"
          style={{
            backgroundColor: 'var(--bg-canvas)',
            borderColor: 'var(--border-default)',
            color: 'var(--text-primary)',
          }}
        >
          <option value="">{t(lang, 'allLicenses')}</option>
          {meta.licenses
            .filter((l) => l.name !== 'Unspecified' && l.count >= 5)
            .slice(0, 20)
            .map((l) => (
              <option key={l.name} value={l.name}>
                {l.name} ({l.count.toLocaleString()})
              </option>
            ))}
        </select>
      </div>

      {/* Search Operators & Synonyms Hint */}
      <div
        className="rounded-2xl border px-3 py-2.5 text-[11px] space-y-1.5"
        style={{ borderColor: 'var(--border-default)', backgroundColor: 'var(--bg-canvas)', color: 'var(--text-muted)' }}
      >
        <div className="font-semibold" style={{ color: 'var(--text-secondary)' }}>
          {t(lang, 'searchTipsTitle')}
        </div>
        <p className="leading-relaxed">{t(lang, 'searchTipsBody')}</p>
        <div className="flex flex-wrap gap-1.5 font-mono-num text-[10px]">
          {['lang:python', 'stars:>500', 'license:mit', 'platform:gitlab', '-archived', '核磁 / NMR'].map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => onUpdate({ q: ex.includes('/') ? '核磁' : ex })}
              className="inline-flex items-center min-h-6 min-w-6 px-2 py-1 rounded border hover:bg-[var(--accent-primary-soft)] cursor-pointer"
              style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
            >
              {ex}
            </button>
          ))}
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sticky Sidebar */}
      <aside aria-label={t(lang, 'filtersBtn')} className="hidden lg:block w-60 shrink-0">
        <div className="sticky top-20 max-h-[calc(100vh-6rem)] overflow-y-auto scroll-py-3 pr-2 pb-4">
          {content}
          <a
            href={`https://github.com/FelixJiashengFu/open-chem-index/releases/tag/v${version}`}
            target="_blank"
            rel="noopener noreferrer"
            className="press mt-6 flex items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-[13px] font-medium"
            style={{ borderColor: 'var(--border-default)', backgroundColor: 'var(--bg-surface)', color: 'var(--text-primary)' }}
          >
            <span className="flex items-center gap-2">
              <span className="size-1.5 rounded-full" style={{ backgroundColor: 'var(--accent-green)' }} aria-hidden="true" />
              {t(lang, 'whatsNew')}
            </span>
            <span className="font-mono-num text-[12px]" style={{ color: 'var(--text-muted)' }}>
              v{version} ›
            </span>
          </a>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div
          id="mobile-filter-drawer"
          role="dialog"
          aria-modal="true"
          aria-label={t(lang, 'filtersBtn')}
          className="fixed inset-0 z-50 lg:hidden flex"
        >
          <div
            className="fixed inset-0 bg-black/45"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div
            className="relative w-72 max-w-[85vw] h-full p-4 overflow-y-auto scroll-py-3 border-r z-10 rounded-r-3xl"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-default)',
            }}
          >
            {content}
          </div>
        </div>
      )}
    </>
  );
}
