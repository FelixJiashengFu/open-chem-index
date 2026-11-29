import { Download, LayoutGrid, List, SlidersHorizontal, X } from 'lucide-react';
import type { LoadedCatalog } from '../data/loadCatalog';
import { SOURCE_LABELS, t } from '../i18n/translations';
import type { FilterState, Lang, QuickPreset, SortKey, ViewMode } from '../types/catalog';

interface RepoListToolbarProps {
  totalMatches: number;
  filters: FilterState;
  catalog: LoadedCatalog;
  lang: Lang;
  bilingualDesc: boolean;
  onToggleBilingualDesc: () => void;
  mobileFiltersOpen: boolean;
  onUpdate: (patch: Partial<FilterState>, resetPage?: boolean) => void;
  onOpenMobileFilters: () => void;
  onExportCsv: () => void;
  onExportJson: () => void;
}

const PRESET_LABEL_KEYS: Record<Exclude<QuickPreset, 'all'>, Parameters<typeof t>[1]> = {
  'beyond-github': 'presetBeyondGithub',
  niche: 'presetNiche',
  new: 'presetNew',
  active90: 'presetActive',
  joss: 'presetJoss',
  systems: 'presetSystems',
  awesome: 'presetAwesome',
};

export function RepoListToolbar({
  totalMatches,
  filters,
  catalog,
  lang,
  bilingualDesc,
  onToggleBilingualDesc,
  mobileFiltersOpen,
  onUpdate,
  onOpenMobileFilters,
  onExportCsv,
  onExportJson,
}: RepoListToolbarProps) {
  const chips: { key: string; label: string; clear: () => void }[] = [];
  if (filters.q) chips.push({ key: 'q', label: `"${filters.q}"`, clear: () => onUpdate({ q: '' }) });
  if (filters.domain) {
    const domIdx = catalog.domainIdxById[filters.domain];
    const domMeta = domIdx !== undefined ? catalog.meta.domains[domIdx] : undefined;
    const domLabel = domMeta ? (lang === 'zh' ? domMeta.name_zh : domMeta.name_en) : filters.domain;
    chips.push({ key: 'dom', label: domLabel, clear: () => onUpdate({ domain: '', sub: '' }) });
  }
  if (filters.sub) {
    const subIdx = catalog.subIdxById[filters.sub];
    const subMeta = subIdx !== undefined ? catalog.subcategories[subIdx] : undefined;
    const subLabel = subMeta ? (lang === 'zh' ? subMeta.name_zh : subMeta.name_en) : filters.sub;
    chips.push({ key: 'sub', label: subLabel, clear: () => onUpdate({ sub: '' }) });
  }
  if (filters.platform) {
    const platIdx = catalog.platformIdxById[filters.platform];
    const platMeta = platIdx !== undefined ? catalog.platforms[platIdx] : undefined;
    const platLabel = platMeta ? (lang === 'zh' ? platMeta.name_zh : platMeta.name_en) : filters.platform;
    chips.push({ key: 'plat', label: platLabel, clear: () => onUpdate({ platform: '' }) });
  }
  if (filters.preset !== 'all') {
    chips.push({
      key: 'pre',
      label: t(lang, PRESET_LABEL_KEYS[filters.preset]),
      clear: () => onUpdate({ preset: 'all' }),
    });
  }
  if (filters.lang) chips.push({ key: 'lang', label: filters.lang, clear: () => onUpdate({ lang: '' }) });
  if (filters.stars !== 'all') chips.push({ key: 'stars', label: `${filters.stars}★`, clear: () => onUpdate({ stars: 'all' }) });
  if (filters.freshness !== 'all') chips.push({ key: 'fresh', label: `≤${filters.freshness}`, clear: () => onUpdate({ freshness: 'all' }) });
  if (!filters.hideArchived) {
    chips.push({
      key: 'arch',
      label: t(lang, 'includeArchived'),
      clear: () => onUpdate({ hideArchived: true }),
    });
  }
  if (filters.source) {
    chips.push({
      key: 'src',
      label: SOURCE_LABELS[filters.source]?.[lang] || filters.source,
      clear: () => onUpdate({ source: '' }),
    });
  }
  if (filters.license) chips.push({ key: 'lic', label: filters.license, clear: () => onUpdate({ license: '' }) });

  return (
    <div className="space-y-2.5 mb-3 min-w-0">
      <div
        className="flex flex-wrap items-center justify-between gap-2 px-3 sm:px-3.5 py-2.5 rounded-xl border"
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderColor: 'var(--border-default)',
        }}
      >
        <div className="flex items-center gap-2 min-w-0">
          <button
            type="button"
            aria-expanded={mobileFiltersOpen}
            aria-controls="mobile-filter-drawer"
            onClick={onOpenMobileFilters}
            className="lg:hidden inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md border text-xs font-medium cursor-pointer shrink-0"
            style={{ borderColor: 'var(--border-default)', color: 'var(--text-primary)' }}
          >
            <SlidersHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{t(lang, 'filtersBtn')}</span>
          </button>

          <p aria-live="polite" className="text-xs sm:text-sm truncate" style={{ color: 'var(--text-secondary)' }}>
            {t(lang, 'matchingPrefix')}{' '}
            <strong className="font-mono-num" style={{ color: 'var(--text-primary)' }}>
              {totalMatches.toLocaleString()}
            </strong>{' '}
            {t(lang, 'reposUnit')}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 max-w-full">
          <label className="flex items-center gap-1.5 text-xs min-w-0" style={{ color: 'var(--text-muted)' }}>
            <span className="hidden sm:inline shrink-0">{t(lang, 'sortLabel')}:</span>
            <select
              aria-label={t(lang, 'sortLabel')}
              value={filters.sort}
              onChange={(e) => onUpdate({ sort: e.target.value as SortKey })}
              className="px-2 py-1.5 rounded-md border text-xs font-medium max-w-full"
              style={{
                backgroundColor: 'var(--bg-canvas)',
                borderColor: 'var(--border-default)',
                color: 'var(--text-primary)',
              }}
            >
              <option value="quality">{t(lang, 'sortQuality')}</option>
              <option value="stars">{t(lang, 'sortStars')}</option>
              <option value="pushed">{t(lang, 'sortPushed')}</option>
              <option value="rising">{t(lang, 'sortRising')}</option>
              <option value="created">{t(lang, 'sortCreated')}</option>
              <option value="name">{t(lang, 'sortName')}</option>
            </select>
          </label>

          <button
            type="button"
            aria-pressed={bilingualDesc}
            onClick={onToggleBilingualDesc}
            className="px-2.5 py-1.5 rounded-md border text-[11px] font-medium cursor-pointer transition-colors"
            style={{
              backgroundColor: bilingualDesc ? 'var(--accent-primary-soft)' : 'var(--bg-canvas)',
              borderColor: bilingualDesc ? 'var(--accent-primary)' : 'var(--border-default)',
              color: bilingualDesc ? 'var(--accent-primary)' : 'var(--text-secondary)',
            }}
          >
            {t(lang, 'bilingualToggle')}
          </button>

          <div
            className="flex items-center p-0.5 rounded-md border shrink-0"
            style={{ backgroundColor: 'var(--bg-canvas)', borderColor: 'var(--border-default)' }}
          >
            {(['list', 'grid'] as ViewMode[]).map((mode) => {
              const active = filters.viewMode === mode;
              const label = mode === 'list' ? t(lang, 'viewList') : t(lang, 'viewGrid');
              return (
                <button
                  key={mode}
                  type="button"
                  aria-label={label}
                  title={label}
                  aria-pressed={active}
                  onClick={() => onUpdate({ viewMode: mode }, false)}
                  className="p-1.5 rounded cursor-pointer"
                  style={{
                    backgroundColor: active ? 'var(--bg-surface)' : 'transparent',
                    color: active ? 'var(--accent-primary)' : 'var(--text-muted)',
                  }}
                >
                  {mode === 'list' ? (
                    <List className="w-3.5 h-3.5" aria-hidden="true" />
                  ) : (
                    <LayoutGrid className="w-3.5 h-3.5" aria-hidden="true" />
                  )}
                </button>
              );
            })}
          </div>

          <div className="hidden sm:flex items-center gap-1">
            <button
              type="button"
              onClick={onExportCsv}
              className="inline-flex items-center gap-1 px-2 py-1.5 rounded-md border text-[11px] font-medium hover:opacity-80 cursor-pointer"
              style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
            >
              <Download className="w-3 h-3" aria-hidden="true" />
              <span>{t(lang, 'exportCsv')}</span>
            </button>
            <button
              type="button"
              onClick={onExportJson}
              className="inline-flex items-center gap-1 px-2 py-1.5 rounded-md border text-[11px] font-medium hover:opacity-80 cursor-pointer"
              style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
            >
              <Download className="w-3 h-3" aria-hidden="true" />
              <span>{t(lang, 'exportJson')}</span>
            </button>
          </div>
        </div>
      </div>

      {chips.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          {chips.map((c) => (
            <button
              key={c.key}
              type="button"
              aria-label={`${t(lang, 'removeFilter')}: ${c.label}`}
              onClick={c.clear}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border cursor-pointer hover:opacity-80 max-w-full"
              style={{
                backgroundColor: 'var(--accent-primary-soft)',
                borderColor: 'transparent',
                color: 'var(--accent-primary)',
              }}
            >
              <span className="truncate">{c.label}</span>
              <X className="w-3 h-3 shrink-0" aria-hidden="true" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
