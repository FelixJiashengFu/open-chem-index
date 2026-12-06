import { useEffect, useMemo, useState } from 'react';
import { DomainAtlas } from './components/DomainAtlas';
import { FilterSidebar } from './components/FilterSidebar';
import { Header } from './components/Header';
import { InsightsView, WeeklyView } from './components/InsightsView';
import { Pagination } from './components/Pagination';
import { RepoCard } from './components/RepoCard';
import { RepoDrawer } from './components/RepoDrawer';
import { RepoListToolbar } from './components/RepoListToolbar';
import { RepoRow } from './components/RepoRow';
import { StatsStrip } from './components/StatsStrip';
import { EmptyView, ErrorView, LoadingView } from './components/StatusViews';
import { exportReposAsCsv, filterAndSortRepos } from './data/searchEngine';
import { useCatalog } from './hooks/useCatalog';
import { useTheme } from './hooks/useTheme';
import { useUrlFilters } from './hooks/useUrlFilters';
import { t } from './i18n/translations';
import type { Lang, RepoRecord } from './types/catalog';

function triggerDownload(content: string, filename: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function App() {
  const { dark, toggleTheme } = useTheme();
  const { catalog, changelog, loading, error, reload } = useCatalog();
  const { filters, activeTab, setActiveTab, updateFilters, resetFilters } = useUrlFilters();

  const [lang, setLang] = useState<Lang>(() => {
    try {
      const saved = localStorage.getItem('oci_lang');
      if (saved === 'en' || saved === 'zh') return saved;
    } catch {
      // ignore storage errors
    }
    return 'zh';
  });
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [inspectedRepo, setInspectedRepo] = useState<RepoRecord | null>(null);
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
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en';
    try {
      localStorage.setItem('oci_lang', lang);
    } catch {
      // ignore
    }
  }, [lang]);

  const filteredRepos = useMemo(() => {
    if (!catalog) return [];
    return filterAndSortRepos(catalog, filters);
  }, [catalog, filters]);

  const totalPages = Math.max(1, Math.ceil(filteredRepos.length / filters.pageSize));
  const safePage = Math.min(filters.page, totalPages);

  useEffect(() => {
    if (catalog && filters.page > totalPages) {
      updateFilters({ page: totalPages }, false);
    }
  }, [catalog, filters.page, totalPages, updateFilters]);

  const pageSlice = useMemo(() => {
    const start = (safePage - 1) * filters.pageSize;
    return filteredRepos.slice(start, start + filters.pageSize);
  }, [filteredRepos, safePage, filters.pageSize]);

  const handleExportCsv = () => {
    if (!catalog) return;
    triggerDownload(exportReposAsCsv(catalog, filteredRepos.slice(0, 5000)), 'openchemindex-filtered.csv', 'text/csv;charset=utf-8');
  };

  const handleExportJson = () => {
    const payload = filteredRepos.slice(0, 5000).map((r) => ({
      full_name: r.fullName,
      platform: r.platformId,
      url: r.url,
      stars: r.stars,
      forks: r.forks,
      language: r.language,
      license: r.license,
      release_tag: r.releaseTag,
      install_cmd: r.installCmd,
      pushed_days_ago: r.pushedDays,
      description: r.desc,
      topics: r.topics,
    }));
    triggerDownload(JSON.stringify(payload, null, 2), 'openchemindex-filtered.json', 'application/json');
  };

  const handleJumpToRepo = (fullName: string) => {
    const found = catalog?.repos.find((r) => r.fullNameLower === fullName.toLowerCase());
    if (found) {
      setInspectedRepo(found);
    } else {
      setActiveTab('catalog');
      updateFilters({ q: fullName });
    }
  };

  return (
    <div className="min-h-screen flex flex-col overflow-x-clip">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2 focus:rounded-lg focus:text-xs focus:font-semibold"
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
        query={filters.q}
        onQueryChange={(q) => updateFilters({ q })}
      />

      {loading && (
        <main id="main-content" className="flex-1">
          <LoadingView lang={lang} />
        </main>
      )}
      {!loading && error && (
        <main id="main-content" className="flex-1">
          <ErrorView lang={lang} message={error} onRetry={reload} />
        </main>
      )}

      {!loading && !error && catalog && (
        <>
          <StatsStrip
            meta={catalog.meta}
            platforms={catalog.platforms}
            lang={lang}
            onSelectNiche={() => {
              setActiveTab('catalog');
              updateFilters({ preset: 'niche' });
            }}
            onSelectBeyondGithub={() => {
              setActiveTab('catalog');
              updateFilters({ preset: 'beyond-github', platform: '' });
            }}
          />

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

              <main
                id="main-content"
                className="max-w-[1440px] w-full mx-auto px-3 sm:px-6 py-4 flex gap-5 flex-1 min-w-0"
              >
                <FilterSidebar
                  meta={catalog.meta}
                  platforms={catalog.platforms}
                  filters={filters}
                  lang={lang}
                  onUpdate={(patch) => updateFilters(patch)}
                  onReset={resetFilters}
                  mobileOpen={mobileFiltersOpen}
                  onCloseMobile={() => setMobileFiltersOpen(false)}
                />

                <div className="flex-1 min-w-0">
                  <RepoListToolbar
                    totalMatches={filteredRepos.length}
                    filters={filters}
                    catalog={catalog}
                    lang={lang}
                    bilingualDesc={bilingualDesc}
                    onToggleBilingualDesc={() => setBilingualDesc((v) => !v)}
                    mobileFiltersOpen={mobileFiltersOpen}
                    onUpdate={(patch, reset = true) => updateFilters(patch, reset)}
                    onOpenMobileFilters={() => setMobileFiltersOpen(true)}
                    onExportCsv={handleExportCsv}
                    onExportJson={handleExportJson}
                  />

                  {pageSlice.length === 0 ? (
                    <EmptyView lang={lang} onReset={resetFilters} />
                  ) : filters.viewMode === 'list' ? (
                    <div className="space-y-2.5">
                      {pageSlice.map((repo) => (
                        <RepoRow
                          key={repo.id}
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
                          key={repo.id}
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

                  <Pagination
                    page={safePage}
                    pageSize={filters.pageSize}
                    totalItems={filteredRepos.length}
                    lang={lang}
                    onPageChange={(page) => {
                      updateFilters({ page }, false);
                      window.scrollTo({ top: 0, behavior: 'smooth' });
                    }}
                    onPageSizeChange={(pageSize) => updateFilters({ pageSize })}
                  />
                </div>
              </main>
            </>
          )}

          {activeTab === 'weekly' && (
            <main id="main-content" className="flex-1 min-w-0">
              <WeeklyView
                changelog={changelog}
                catalog={catalog}
                lang={lang}
                bilingualDesc={bilingualDesc}
                onJumpToRepo={handleJumpToRepo}
              />
            </main>
          )}

          {activeTab === 'insights' && (
            <main id="main-content" className="flex-1 min-w-0">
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
            </main>
          )}

          <RepoDrawer
            repo={inspectedRepo}
            catalog={catalog}
            lang={lang}
            onClose={() => setInspectedRepo(null)}
            onInspect={setInspectedRepo}
            onSelectDomain={(domId) => {
              setActiveTab('catalog');
              updateFilters({ domain: domId, sub: '' });
            }}
            onSelectPlatform={(platformId) => {
              setActiveTab('catalog');
              updateFilters({ platform: platformId });
            }}
          />
        </>
      )}

      <footer
        className="mt-auto border-t py-4 px-4 sm:px-6 text-center text-xs flex flex-wrap items-center justify-center gap-x-3 gap-y-1"
        style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
      >
        <span>
          OpenChemIndex v2.1 ·{' '}
          {catalog
            ? `${catalog.meta.total_repos.toLocaleString()} ${lang === 'zh' ? '个化学开源工具' : 'chemistry tools'}`
            : 'Global Multi-Platform Open Chemistry Atlas'}
        </span>
        <span aria-hidden="true">·</span>
        <a
          href="https://github.com/FelixJiashengFu/open-chem-index"
          target="_blank"
          rel="noopener noreferrer"
          className="underline hover:opacity-80"
        >
          GitHub Repository
        </a>
        <span aria-hidden="true">·</span>
        <a
          href={
            lang === 'zh'
              ? 'https://github.com/FelixJiashengFu/open-chem-index/blob/main/docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md'
              : 'https://github.com/FelixJiashengFu/open-chem-index/blob/main/docs/METHODOLOGY_AND_ARCHITECTURE.md'
          }
          target="_blank"
          rel="noopener noreferrer"
          className="underline hover:opacity-80"
        >
          {t(lang, 'methodologyLink')}
        </a>
        <span aria-hidden="true">·</span>
        <a
          href="https://github.com/FelixJiashengFu/open-chem-index/blob/main/LICENSE"
          target="_blank"
          rel="noopener noreferrer"
          className="underline hover:opacity-80"
        >
          MIT License
        </a>
      </footer>
    </div>
  );
}

export default App;
