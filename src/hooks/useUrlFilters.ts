import { useCallback, useEffect, useState } from 'react';
import { DEFAULT_FILTERS } from '../data/searchEngine';
import type {
  FilterState,
  FreshnessFilter,
  QuickPreset,
  SortKey,
  StarBucket,
  ViewMode,
  ViewTab,
} from '../types/catalog';

export { DEFAULT_FILTERS };

const VALID_PRESETS = new Set<QuickPreset>([
  'all',
  'beyond-github',
  'niche',
  'new',
  'active90',
  'joss',
  'systems',
  'awesome',
]);
const VALID_STARS = new Set<StarBucket>(['all', '500+', '100-499', '20-99', '1-19']);
const VALID_FRESHNESS = new Set<FreshnessFilter>(['all', '30d', '180d', '365d']);
const VALID_SORTS = new Set<SortKey>(['quality', 'stars', 'citations', 'pushed', 'rising', 'created', 'name']);
const VALID_VIEWS = new Set<ViewMode>(['list', 'grid']);
const VALID_TABS = new Set<ViewTab>(['catalog', 'weekly', 'insights']);

function pickEnum<T extends string>(raw: string | null, allowed: Set<T>, fallback: T): T {
  return raw && allowed.has(raw as T) ? (raw as T) : fallback;
}

function readStateFromUrl(): { filters: FilterState; tab: ViewTab } {
  const sp = new URLSearchParams(window.location.search);
  const rawPage = Number(sp.get('page'));
  const rawPs = Number(sp.get('ps'));

  return {
    tab: pickEnum(sp.get('tab'), VALID_TABS, 'catalog'),
    filters: {
      q: sp.get('q') || '',
      domain: sp.get('domain') || '',
      sub: sp.get('sub') || '',
      platform: sp.get('plat') || '',
      preset: pickEnum(sp.get('preset'), VALID_PRESETS, 'all'),
      lang: sp.get('lang') || '',
      stars: pickEnum(sp.get('stars'), VALID_STARS, 'all'),
      freshness: pickEnum(sp.get('fresh'), VALID_FRESHNESS, 'all'),
      hideArchived: sp.get('arch') !== '0',
      source: sp.get('src') || '',
      license: sp.get('lic') || '',
      sort: pickEnum(sp.get('sort'), VALID_SORTS, 'quality'),
      viewMode: pickEnum(sp.get('view'), VALID_VIEWS, 'list'),
      page: Number.isFinite(rawPage) && rawPage >= 1 ? Math.floor(rawPage) : 1,
      pageSize: [30, 60, 100].includes(rawPs) ? rawPs : 30,
    },
  };
}

export function useUrlFilters() {
  const [urlState, setUrlState] = useState<{ filters: FilterState; tab: ViewTab }>(() => readStateFromUrl());
  const { filters, tab } = urlState;

  useEffect(() => {
    const onPopState = () => {
      setUrlState(readStateFromUrl());
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  useEffect(() => {
    const sp = new URLSearchParams();
    if (tab !== 'catalog') sp.set('tab', tab);
    if (filters.q) sp.set('q', filters.q);
    if (filters.domain) sp.set('domain', filters.domain);
    if (filters.sub) sp.set('sub', filters.sub);
    if (filters.platform) sp.set('plat', filters.platform);
    if (filters.preset !== 'all') sp.set('preset', filters.preset);
    if (filters.lang) sp.set('lang', filters.lang);
    if (filters.stars !== 'all') sp.set('stars', filters.stars);
    if (filters.freshness !== 'all') sp.set('fresh', filters.freshness);
    if (!filters.hideArchived) sp.set('arch', '0');
    if (filters.source) sp.set('src', filters.source);
    if (filters.license) sp.set('lic', filters.license);
    if (filters.sort !== 'quality') sp.set('sort', filters.sort);
    if (filters.viewMode !== 'list') sp.set('view', filters.viewMode);
    if (filters.page > 1) sp.set('page', String(filters.page));
    if (filters.pageSize !== 30) sp.set('ps', String(filters.pageSize));

    const qs = sp.toString();
    const nextUrl = `${window.location.pathname}${qs ? `?${qs}` : ''}${window.location.hash}`;
    const currentUrl = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    if (nextUrl !== currentUrl) {
      window.history.replaceState(null, '', nextUrl);
    }
  }, [filters, tab]);

  const updateFilters = useCallback((patch: Partial<FilterState>, resetPage = true) => {
    setUrlState((prev) => ({
      ...prev,
      filters: {
        ...prev.filters,
        ...patch,
        page: resetPage ? 1 : patch.page ?? prev.filters.page,
      },
    }));
  }, []);

  const setActiveTab = useCallback((nextTab: ViewTab) => {
    setUrlState((prev) => (prev.tab === nextTab ? prev : { ...prev, tab: nextTab }));
  }, []);

  const resetFilters = useCallback(() => {
    setUrlState((prev) => ({ ...prev, filters: DEFAULT_FILTERS }));
  }, []);

  return { filters, activeTab: tab, setActiveTab, updateFilters, resetFilters };
}
