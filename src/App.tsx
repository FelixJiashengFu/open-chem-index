import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { createInputController } from '@ui-sdk/react/input';
import { DomainAtlas } from './components/DomainAtlas';
import { FilterSidebar } from './components/FilterSidebar';
import { Divider, Rails } from './components/Frame';
import { Header } from './components/Header';
import { Hero } from './components/Hero';
import { lazyWithRetry } from './components/lazyWithRetry';
import { LiveAnnouncerProvider, useLiveAnnouncer } from './components/LiveAnnouncer';
import { Pagination } from './components/Pagination';
import { PanelErrorBoundary } from './components/PanelErrorBoundary';
import { RepoCard } from './components/RepoCard';
import { RepoListToolbar } from './components/RepoListToolbar';
import { RepoRow } from './components/RepoRow';
import { SiteFooter } from './components/SiteFooter';
import { EmptyView, ErrorView, HydratingListView, LoadingView } from './components/StatusViews';
import { formatReposAsJson } from './data/catalogWorker';
import { loadGuides } from './data/guides';
import { exportReposAsCsv, filterAndSortRepos } from './data/searchEngine';
import { useCatalog } from './hooks/useCatalog';
import { useTheme } from './hooks/useTheme';
import { DEFAULT_FILTERS, useUrlFilters } from './hooks/useUrlFilters';
import { t, toBcp47 } from './i18n/translations';
import type { FilterState, Guide, Lang, RepoRecord } from './types/catalog';

const APP_VERSION = __APP_VERSION__;
const EXPORT_LIMIT = 5000;

const GuidesView = lazyWithRetry(() => import('./components/GuidesView').then((m) => m.GuidesView));
const WeeklyView = lazyWithRetry(() => import('./components/WeeklyView').then((m) => m.WeeklyView));
const InsightsView = lazyWithRetry(() => import('./components/InsightsView').then((m) => m.InsightsView));
const RepoDrawer = lazyWithRetry(() => import('./components/RepoDrawer').then((m) => m.RepoDrawer));

function triggerDownload(content: string, filename: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  // Revoking in the same tick can cancel the download in Safari/Firefox.
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
}

function AppContent() {
  const { dark, toggleTheme } = useTheme();
  const { filters, activeTab, setActiveTab, updateFilters, resetFilters, guide, setGuide, repoParam, setRepoParam } =
    useUrlFilters();
  const previewOnEntry = useRef(
    activeTab === 'catalog' &&
      !repoParam &&
      !guide &&
      filters.q === DEFAULT_FILTERS.q &&
      filters.domain === DEFAULT_FILTERS.domain &&
      filters.sub === DEFAULT_FILTERS.sub &&
      filters.platform === DEFAULT_FILTERS.platform &&
      filters.preset === DEFAULT_FILTERS.preset &&
      filters.lang === DEFAULT_FILTERS.lang &&
      filters.stars === DEFAULT_FILTERS.stars &&
      filters.freshness === DEFAULT_FILTERS.freshness &&
      filters.hideArchived === DEFAULT_FILTERS.hideArchived &&
      filters.source === DEFAULT_FILTERS.source &&
      filters.license === DEFAULT_FILTERS.license &&
      filters.sort === DEFAULT_FILTERS.sort &&
      filters.page === DEFAULT_FILTERS.page,
  );
  const { catalog, changelog, changelogLoading, loading, isHydratingFull, error, reload } = useCatalog(
    previewOnEntry.current,
    activeTab === 'weekly',
  );
  const { announce } = useLiveAnnouncer();
  const [retryingLoad, setRetryingLoad] = useState(false);

  const [lang, setLang] = useState<Lang>(() => {
    try {
      const saved = localStorage.getItem('oci_lang');
      if (saved === 'en' || saved === 'zh') return saved;
    } catch {
      // ignore storage errors
    }
    // English entry links for first-time visitors. The lang filter selects a programming language.
    return new URLSearchParams(window.location.search).get('ui') === 'en' ? 'en' : 'zh';
  });
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [inspectedRepo, setInspectedRepo] = useState<RepoRecord | null>(null);
  const [guides, setGuides] = useState<Guide[] | null>(null);
  const [guidesFailed, setGuidesFailed] = useState(false);
  const [guidesAttempt, setGuidesAttempt] = useState(0);
  // ?repo= opens that tool's drawer once the catalog has it, so a tool can be shared by link.
  const linkedRepoRef = useRef(repoParam);
  const [repoLinkSettled, setRepoLinkSettled] = useState(!repoParam);
  const [searchController] = useState(createInputController);
  const searchAnchorRef = useRef<HTMLDivElement>(null);
  const isModalOpen = mobileFiltersOpen || inspectedRepo !== null;

  const openSearch = () => {
    searchAnchorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    searchController.focus();
  };

  // "/" or Ctrl/Cmd+K focuses the hero search from anywhere when no modal drawer is open
  useEffect(() => {
    if (isModalOpen) return;
    const onKey = (e: KeyboardEvent) => {
      const el = document.activeElement as HTMLElement | null;
      const editable = el?.tagName === 'INPUT' || el?.tagName === 'TEXTAREA' || el?.tagName === 'SELECT' || el?.isContentEditable;
      if (!editable && (e.key === '/' || (e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey)))) {
        e.preventDefault();
        searchAnchorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        searchController.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isModalOpen, searchController]);
  const [pendingExport, setPendingExport] = useState<'csv' | 'json' | null>(null);
  const [pendingJumpRepo, setPendingJumpRepo] = useState<string | null>(null);
  const [bilingualDesc, setBilingualDesc] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem('oci_bilingual');
      if (saved === '0') return false;
    } catch {
      // ignore
    }
    return true;
  });

  useEffect(() => {
    try {
      localStorage.setItem('oci_bilingual', bilingualDesc ? '1' : '0');
    } catch {
      // ignore
    }
  }, [bilingualDesc]);

  useEffect(() => {
    document.documentElement.lang = toBcp47(lang);
    try {
      localStorage.setItem('oci_lang', lang);
    } catch {
      // ignore
    }
  }, [lang]);

  const isDefaultLandingQuery =
    filters.q.trim() === '' &&
    !filters.domain &&
    !filters.sub &&
    !filters.platform &&
    filters.preset === 'all' &&
    !filters.lang &&
    filters.stars === 'all' &&
    filters.freshness === 'all' &&
    filters.hideArchived &&
    !filters.source &&
    !filters.license &&
    filters.sort === 'quality' &&
    filters.page === 1 &&
    filters.pageSize <= 100;

  const waitingForFullCatalog = isHydratingFull && !isDefaultLandingQuery;

  const activeQueryFilters = useMemo<FilterState>(
    () => ({
      ...DEFAULT_FILTERS,
      q: filters.q,
      domain: filters.domain,
      sub: filters.sub,
      platform: filters.platform,
      preset: filters.preset,
      lang: filters.lang,
      stars: filters.stars,
      freshness: filters.freshness,
      hideArchived: filters.hideArchived,
      source: filters.source,
      license: filters.license,
      sort: filters.sort,
    }),
    [
      filters.q,
      filters.domain,
      filters.sub,
      filters.platform,
      filters.preset,
      filters.lang,
      filters.stars,
      filters.freshness,
      filters.hideArchived,
      filters.source,
      filters.license,
      filters.sort,
    ],
  );

  const workerClient = catalog?.workerClient;
  const [workerQueryState, setWorkerQueryState] = useState<{
    catalog: typeof catalog;
    totalCount: number;
    pageSlice: RepoRecord[];
    ready: boolean;
  }>({ catalog: null, totalCount: 0, pageSlice: [], ready: false });
  const workerQuerySeqRef = useRef(0);

  useEffect(() => {
    if (!catalog || !workerClient || waitingForFullCatalog) return;
    const seq = ++workerQuerySeqRef.current;
    let cancelled = false;
    workerClient
      .query(activeQueryFilters, filters.page, filters.pageSize)
      .then((res) => {
        if (cancelled || seq !== workerQuerySeqRef.current) return;
        setWorkerQueryState({
          catalog,
          totalCount: res.totalCount,
          pageSlice: res.pageSlice,
          ready: true,
        });
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [catalog, workerClient, waitingForFullCatalog, activeQueryFilters, filters.page, filters.pageSize]);

  const syncFilteredRepos = useMemo(() => {
    if (!catalog || workerClient || waitingForFullCatalog) return [];
    return filterAndSortRepos(catalog, activeQueryFilters);
  }, [catalog, workerClient, waitingForFullCatalog, activeQueryFilters]);

  const lastSyncSliceRef = useRef<{ totalCount: number; pageSlice: RepoRecord[] }>({
    totalCount: 0,
    pageSlice: [],
  });

  const displayTotalMatches =
    isHydratingFull && isDefaultLandingQuery && catalog
      ? catalog.meta.total_repos
      : workerClient
        ? workerQueryState.catalog === catalog && workerQueryState.ready
          ? workerQueryState.totalCount
          : lastSyncSliceRef.current.totalCount || catalog?.meta.total_repos || 0
        : syncFilteredRepos.length;

  const totalPages = Math.max(1, Math.ceil(displayTotalMatches / filters.pageSize));
  const safePage = waitingForFullCatalog ? filters.page : Math.min(filters.page, totalPages);

  useEffect(() => {
    const workerSettled = !workerClient || (workerQueryState.catalog === catalog && workerQueryState.ready);
    if (catalog && !isHydratingFull && workerSettled && filters.page > totalPages) {
      updateFilters({ page: totalPages }, false);
    }
  }, [catalog, workerClient, workerQueryState, isHydratingFull, filters.page, totalPages, updateFilters]);

  const pageSlice = useMemo(() => {
    if (waitingForFullCatalog) return [];
    if (workerClient) {
      return workerQueryState.catalog === catalog && workerQueryState.ready
        ? workerQueryState.pageSlice
        : lastSyncSliceRef.current.pageSlice;
    }
    const start = (safePage - 1) * filters.pageSize;
    const slice = syncFilteredRepos.slice(start, start + filters.pageSize);
    lastSyncSliceRef.current = { totalCount: syncFilteredRepos.length, pageSlice: slice };
    return slice;
  }, [workerClient, workerQueryState, catalog, syncFilteredRepos, safePage, filters.pageSize, waitingForFullCatalog]);

  useEffect(() => {
    if (!loading) {
      setRetryingLoad(false);
    }
  }, [loading]);

  const handleRetry = () => {
    setRetryingLoad(true);
    reload();
  };

  const announceExport = (format: 'CSV' | 'JSON', totalCount: number) => {
    const exportedCount = Math.min(totalCount, EXPORT_LIMIT);
    const message =
      totalCount > EXPORT_LIMIT
        ? t(lang, 'exportCompletedCapped', {
            format,
            count: exportedCount,
            total: totalCount,
            limit: EXPORT_LIMIT,
          })
        : t(lang, 'exportCompleted', {
            format,
            count: exportedCount,
          });
    announce(message, 'polite');
  };

  const runExportCsv = () => {
    if (!catalog) return;
    if (catalog.workerClient) {
      void catalog.workerClient
        .exportMatches(activeQueryFilters, 'csv', EXPORT_LIMIT)
        .then(({ content, totalCount }) => {
          triggerDownload(content, 'openchemindex-filtered.csv', 'text/csv;charset=utf-8');
          announceExport('CSV', totalCount);
        })
        .catch(() => {});
      return;
    }
    triggerDownload(exportReposAsCsv(catalog, syncFilteredRepos.slice(0, EXPORT_LIMIT)), 'openchemindex-filtered.csv', 'text/csv;charset=utf-8');
    announceExport('CSV', syncFilteredRepos.length);
  };

  const runExportJson = () => {
    if (!catalog) return;
    if (catalog.workerClient) {
      void catalog.workerClient
        .exportMatches(activeQueryFilters, 'json', EXPORT_LIMIT)
        .then(({ content, totalCount }) => {
          triggerDownload(content, 'openchemindex-filtered.json', 'application/json');
          announceExport('JSON', totalCount);
        })
        .catch(() => {});
      return;
    }
    triggerDownload(formatReposAsJson(syncFilteredRepos.slice(0, EXPORT_LIMIT)), 'openchemindex-filtered.json', 'application/json');
    announceExport('JSON', syncFilteredRepos.length);
  };

  const handleExportCsv = () => {
    if (!catalog) return;
    if (isHydratingFull) {
      setPendingExport('csv');
      return;
    }
    runExportCsv();
  };

  const handleExportJson = () => {
    if (!catalog) return;
    if (isHydratingFull) {
      setPendingExport('json');
      return;
    }
    runExportJson();
  };

  useEffect(() => {
    if (!pendingExport || isHydratingFull || !catalog) return;
    const kind = pendingExport;
    setPendingExport(null);
    // The full catalog failed to load: exporting the 200-row first shard would look complete but is not.
    if (error) {
      announce(t(lang, 'exportFailed'), 'assertive');
      return;
    }
    if (kind === 'csv') {
      runExportCsv();
    } else {
      runExportJson();
    }
  }, [pendingExport, isHydratingFull, catalog, syncFilteredRepos, activeQueryFilters, error]);

  const handleJumpToRepo = (fullName: string) => {
    if (catalog?.workerClient) {
      const cached = catalog.workerClient.getCachedRepo(fullName);
      if (cached) {
        setInspectedRepo(cached);
        return;
      }
      if (isHydratingFull) {
        setPendingJumpRepo(fullName);
        return;
      }
      void catalog.workerClient
        .lookupByNames([fullName])
        .then((map) => {
          const found = map.get(fullName.toLowerCase());
          if (found) {
            setInspectedRepo(found);
          } else {
            setActiveTab('catalog');
            updateFilters({ q: fullName });
          }
        })
        .catch(() => {
          setActiveTab('catalog');
          updateFilters({ q: fullName });
        });
      return;
    }
    const found = catalog?.repoByNameLower.get(fullName.toLowerCase());
    if (found) {
      setInspectedRepo(found);
    } else if (isHydratingFull) {
      setPendingJumpRepo(fullName);
    } else {
      setActiveTab('catalog');
      updateFilters({ q: fullName });
    }
  };

  useEffect(() => {
    if (!pendingJumpRepo || isHydratingFull || !catalog) return;
    const target = pendingJumpRepo;
    setPendingJumpRepo(null);
    if (catalog.workerClient) {
      void catalog.workerClient
        .lookupByNames([target])
        .then((map) => {
          const found = map.get(target.toLowerCase());
          if (found) {
            setInspectedRepo(found);
          } else {
            setActiveTab('catalog');
            updateFilters({ q: target });
          }
        })
        .catch(() => {
          setActiveTab('catalog');
          updateFilters({ q: target });
        });
      return;
    }
    const found = catalog.repoByNameLower.get(target.toLowerCase());
    if (found) {
      setInspectedRepo(found);
    } else {
      setActiveTab('catalog');
      updateFilters({ q: target });
    }
  }, [pendingJumpRepo, isHydratingFull, catalog, setActiveTab, updateFilters]);

  const activeInspectedRepo = useMemo(() => {
    if (!inspectedRepo) return null;
    if (catalog?.workerClient) {
      return catalog.workerClient.getCachedRepo(inspectedRepo.fullNameLower) ?? inspectedRepo;
    }
    return catalog?.repoByNameLower.get(inspectedRepo.fullNameLower) ?? inspectedRepo;
  }, [inspectedRepo, catalog]);

  // Guides are a separate chunk: load them for the Guides tab, or for the drawer's "featured in" list.
  const needGuides = activeTab === 'guides' || inspectedRepo !== null;
  useEffect(() => {
    if (!needGuides || guides || guidesFailed) return;
    let alive = true;
    loadGuides()
      .then((list) => {
        if (alive) setGuides(list);
      })
      .catch(() => {
        if (alive) setGuidesFailed(true);
      });
    return () => {
      alive = false;
    };
  }, [needGuides, guides, guidesFailed, guidesAttempt]);

  useEffect(() => {
    if (repoLinkSettled || !catalog) return;
    const targetLower = linkedRepoRef.current.toLowerCase();
    if (catalog.workerClient) {
      let cancelled = false;
      void catalog.workerClient
        .lookupByNames([targetLower])
        .then((map) => {
          if (cancelled) return;
          const found = map.get(targetLower);
          if (found) {
            setInspectedRepo(found);
            setRepoLinkSettled(true);
          } else if (!isHydratingFull) {
            setRepoLinkSettled(true);
          }
        })
        .catch(() => {
          if (!cancelled && !isHydratingFull) setRepoLinkSettled(true);
        });
      return () => {
        cancelled = true;
      };
    }
    const found = catalog.repoByNameLower.get(targetLower);
    if (found) {
      setInspectedRepo(found);
      setRepoLinkSettled(true);
    } else if (!isHydratingFull) {
      setRepoLinkSettled(true);
    }
  }, [catalog, isHydratingFull, repoLinkSettled]);

  useEffect(() => {
    if (repoLinkSettled) setRepoParam(activeInspectedRepo?.fullName ?? '');
  }, [repoLinkSettled, activeInspectedRepo, setRepoParam]);

  const scrollToMain = () => {
    document.getElementById('main-content')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const openGuide = (guideId: string) => {
    setGuide(guideId);
    requestAnimationFrame(scrollToMain);
  };

  const goHome = () => {
    setActiveTab('catalog');
    resetFilters();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="relative min-h-screen flex flex-col overflow-x-clip">
      <Rails />
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2 focus:rounded-full focus:text-xs focus:font-semibold"
        style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--accent-primary-fg)' }}
      >
        {t(lang, 'skipToContent')}
      </a>

      <Header
        lang={lang}
        onToggleLang={() => setLang((l) => (l === 'zh' ? 'en' : 'zh'))}
        dark={dark}
        onToggleTheme={toggleTheme}
        activeTab={activeTab}
        onChangeTab={setActiveTab}
        onHome={goHome}
        onOpenSearch={openSearch}
      />

      {loading && (
        <main id="main-content" tabIndex={-1} className="relative flex-1 scroll-mt-[var(--header-offset)]">
          <LoadingView lang={lang} announceOnMount={retryingLoad} />
        </main>
      )}
      {!loading && error && (
        <main id="main-content" tabIndex={-1} className="relative flex-1 scroll-mt-[var(--header-offset)]">
          <ErrorView lang={lang} message={error} onRetry={handleRetry} />
        </main>
      )}

      {!loading && !error && catalog && (
        <>
          <Hero
            lang={lang}
            meta={catalog.meta}
            platforms={catalog.platforms}
            version={APP_VERSION}
            activeTab={activeTab}
            onChangeTab={setActiveTab}
            query={filters.q}
            onQueryChange={(q) => updateFilters({ q })}
            searchController={searchController}
            searchAnchorRef={searchAnchorRef}
            onSelectNiche={() => {
              setActiveTab('catalog');
              updateFilters({ preset: 'niche' });
            }}
            onSelectBeyondGithub={() => {
              setActiveTab('catalog');
              updateFilters({ preset: 'beyond-github', platform: '' });
            }}
          />
          <Divider />

          {activeTab === 'catalog' && (
            <>
              <DomainAtlas
                domains={catalog.meta.domains}
                totalRepos={catalog.meta.total_repos}
                selectedDomain={filters.domain}
                selectedSub={filters.sub}
                lang={lang}
                onSelectDomain={(domId) => updateFilters({ domain: domId, sub: '' })}
                onSelectSub={(subId) => updateFilters({ sub: subId })}
              />

              <div className="relative max-w-[1360px] w-full mx-auto px-4 sm:px-8 py-6 flex gap-8 flex-1 min-w-0">
                <FilterSidebar
                  meta={catalog.meta}
                  platforms={catalog.platforms}
                  filters={filters}
                  lang={lang}
                  version={APP_VERSION}
                  onUpdate={(patch) => updateFilters(patch)}
                  onReset={resetFilters}
                  mobileOpen={mobileFiltersOpen}
                  onCloseMobile={() => setMobileFiltersOpen(false)}
                />

                <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 scroll-mt-[var(--header-offset)]">
                  <h2 className="sr-only">{t(lang, 'catalogResults')}</h2>
                  <RepoListToolbar
                    totalMatches={displayTotalMatches}
                    exportLimit={EXPORT_LIMIT}
                    filters={filters}
                    catalog={catalog}
                    lang={lang}
                    bilingualDesc={bilingualDesc}
                    isHydratingCount={waitingForFullCatalog}
                    exportPending={pendingExport !== null}
                    onToggleBilingualDesc={() => setBilingualDesc((v) => !v)}
                    mobileFiltersOpen={mobileFiltersOpen}
                    onUpdate={(patch, reset = true) => updateFilters(patch, reset)}
                    onOpenMobileFilters={() => setMobileFiltersOpen(true)}
                    onExportCsv={handleExportCsv}
                    onExportJson={handleExportJson}
                  />

                  {waitingForFullCatalog || (Boolean(workerClient) && !(workerQueryState.catalog === catalog && workerQueryState.ready) && pageSlice.length === 0) ? (
                    <HydratingListView lang={lang} />
                  ) : pageSlice.length === 0 ? (
                    <EmptyView lang={lang} onReset={resetFilters} />
                  ) : filters.viewMode === 'list' ? (
                    <div className="space-y-3">
                      {pageSlice.map((repo) => (
                        <RepoRow
                          key={repo.fullName}
                          repo={repo}
                          catalog={catalog}
                          lang={lang}
                          bilingualDesc={bilingualDesc}
                          query={filters.q}
                          onInspect={setInspectedRepo}
                          onSelectDomain={(domId) => updateFilters({ domain: domId, sub: '' })}
                          onSelectPlatform={(platformId) => updateFilters({ platform: platformId })}
                        />
                      ))}
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
                      {pageSlice.map((repo) => (
                        <RepoCard
                          key={repo.fullName}
                          repo={repo}
                          catalog={catalog}
                          lang={lang}
                          bilingualDesc={bilingualDesc}
                          query={filters.q}
                          onInspect={setInspectedRepo}
                          onSelectDomain={(domId) => updateFilters({ domain: domId, sub: '' })}
                          onSelectPlatform={(platformId) => updateFilters({ platform: platformId })}
                        />
                      ))}
                    </div>
                  )}

                  {!waitingForFullCatalog && (
                    <Pagination
                      page={safePage}
                      pageSize={filters.pageSize}
                      totalItems={displayTotalMatches}
                      lang={lang}
                      onPageChange={(page) => {
                        updateFilters({ page }, false);
                        document.getElementById('main-content')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                      }}
                      onPageSizeChange={(pageSize) => updateFilters({ pageSize })}
                    />
                  )}
                </main>
              </div>
            </>
          )}

          {activeTab === 'guides' && (
            <main id="main-content" tabIndex={-1} className="relative flex-1 min-w-0 scroll-mt-[var(--header-offset)]">
              <PanelErrorBoundary lang={lang} resetKey={activeTab}>
                <Suspense fallback={<LoadingView lang={lang} />}>
                  <GuidesView
                    guides={guides}
                    failed={guidesFailed}
                    catalog={catalog}
                    lang={lang}
                    bilingualDesc={bilingualDesc}
                    isHydratingFull={isHydratingFull}
                    selectedId={guide}
                    onSelectGuide={openGuide}
                    onInspect={setInspectedRepo}
                    onBrowseDomain={(domId) => {
                      setActiveTab('catalog');
                      updateFilters({ domain: domId, sub: '' });
                      requestAnimationFrame(scrollToMain);
                    }}
                    onRetry={() => {
                      setGuidesFailed(false);
                      setGuidesAttempt((n) => n + 1);
                    }}
                  />
                </Suspense>
              </PanelErrorBoundary>
            </main>
          )}

          {activeTab === 'weekly' && (
            <main id="main-content" tabIndex={-1} className="relative flex-1 min-w-0 scroll-mt-[var(--header-offset)]">
              <PanelErrorBoundary lang={lang} resetKey={activeTab}>
                <Suspense fallback={<LoadingView lang={lang} />}>
                  <WeeklyView
                    changelog={changelog}
                    loading={changelogLoading}
                    catalog={catalog}
                    lang={lang}
                    bilingualDesc={bilingualDesc}
                    onJumpToRepo={handleJumpToRepo}
                  />
                </Suspense>
              </PanelErrorBoundary>
            </main>
          )}

          {activeTab === 'insights' && (
            <main id="main-content" tabIndex={-1} className="relative flex-1 min-w-0 scroll-mt-[var(--header-offset)]">
              <PanelErrorBoundary lang={lang} resetKey={activeTab}>
                <Suspense fallback={<LoadingView lang={lang} />}>
                  <InsightsView
                    catalog={catalog}
                    lang={lang}
                    onFilterPlatform={(platform) => {
                      setActiveTab('catalog');
                      updateFilters({ platform });
                    }}
                    onFilterDomain={(domain) => {
                      setActiveTab('catalog');
                      updateFilters({ domain, sub: '' });
                    }}
                    onFilterLang={(langName) => {
                      setActiveTab('catalog');
                      updateFilters({ lang: langName });
                    }}
                    onFilterSource={(source) => {
                      setActiveTab('catalog');
                      updateFilters({ source });
                    }}
                    onFilterLicense={(license) => {
                      setActiveTab('catalog');
                      updateFilters({ license });
                    }}
                  />
                </Suspense>
              </PanelErrorBoundary>
            </main>
          )}

          {activeInspectedRepo && (
            <PanelErrorBoundary
              scope="overlay"
              lang={lang}
              resetKey={activeInspectedRepo.id}
              onReset={() => setInspectedRepo(null)}
            >
              <Suspense fallback={null}>
                <RepoDrawer
                  repo={activeInspectedRepo}
                  catalog={catalog}
                  lang={lang}
                  isHydratingFull={isHydratingFull}
                  onClose={() => setInspectedRepo(null)}
                  onInspect={setInspectedRepo}
                  guides={guides}
                  onOpenGuide={openGuide}
                  onSelectDomain={(domId) => {
                    setActiveTab('catalog');
                    updateFilters({ domain: domId, sub: '' });
                  }}
                  onSelectPlatform={(platformId) => {
                    setActiveTab('catalog');
                    updateFilters({ platform: platformId });
                  }}
                />
              </Suspense>
            </PanelErrorBoundary>
          )}
        </>
      )}

      <SiteFooter
        lang={lang}
        version={APP_VERSION}
        meta={catalog?.meta ?? null}
        onChangeTab={setActiveTab}
        onToggleLang={() => setLang((l) => (l === 'zh' ? 'en' : 'zh'))}
      />
    </div>
  );
}

export function App() {
  return (
    <LiveAnnouncerProvider>
      <AppContent />
    </LiveAnnouncerProvider>
  );
}

export default App;
