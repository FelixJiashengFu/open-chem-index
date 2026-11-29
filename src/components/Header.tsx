import { useEffect, useRef } from 'react';
import { FlaskConical, Languages, Moon, PlusCircle, Search, Sun, X } from 'lucide-react';
import { t } from '../i18n/translations';
import type { Lang, ViewTab } from '../types/catalog';

interface HeaderProps {
  lang: Lang;
  onToggleLang: () => void;
  dark: boolean;
  onToggleTheme: () => void;
  activeTab: ViewTab;
  onChangeTab: (tab: ViewTab) => void;
  query: string;
  onQueryChange: (q: string) => void;
}

export function Header({
  lang,
  onToggleLang,
  dark,
  onToggleTheme,
  activeTab,
  onChangeTab,
  query,
  onQueryChange,
}: HeaderProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = document.activeElement as HTMLElement | null;
      const inEditable =
        target?.tagName === 'INPUT' ||
        target?.tagName === 'TEXTAREA' ||
        target?.tagName === 'SELECT' ||
        target?.isContentEditable;

      if ((e.key === '/' || (e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey))) && !inEditable) {
        e.preventDefault();
        inputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const tabs: { id: ViewTab; label: string }[] = [
    { id: 'catalog', label: t(lang, 'tabCatalog') },
    { id: 'weekly', label: t(lang, 'tabWeekly') },
    { id: 'insights', label: t(lang, 'tabInsights') },
  ];

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    let nextIdx: number | null = null;
    if (e.key === 'ArrowRight') nextIdx = (idx + 1) % tabs.length;
    else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + tabs.length) % tabs.length;
    else if (e.key === 'Home') nextIdx = 0;
    else if (e.key === 'End') nextIdx = tabs.length - 1;

    if (nextIdx !== null) {
      e.preventDefault();
      onChangeTab(tabs[nextIdx].id);
      tabRefs.current[nextIdx]?.focus();
    }
  };

  return (
    <header
      className="sticky top-0 z-30 border-b backdrop-blur-md"
      style={{
        backgroundColor: 'color-mix(in srgb, var(--bg-surface) 92%, transparent)',
        borderColor: 'var(--border-default)',
      }}
    >
      <div className="max-w-[1440px] mx-auto px-3 sm:px-6 py-2.5 sm:py-3 flex flex-wrap items-center gap-2.5 sm:gap-3 justify-between">
        {/* Brand */}
        <button
          type="button"
          aria-label={t(lang, 'homeLink')}
          onClick={() => {
            onChangeTab('catalog');
            onQueryChange('');
          }}
          className="flex items-center gap-2 sm:gap-2.5 text-left group cursor-pointer min-w-0"
        >
          <div
            className="w-8 h-8 sm:w-9 sm:h-9 rounded-lg flex items-center justify-center border shrink-0"
            style={{
              backgroundColor: 'var(--accent-primary-soft)',
              borderColor: 'var(--border-default)',
              color: 'var(--accent-primary)',
            }}
          >
            <FlaskConical className="w-4 h-4 sm:w-5 sm:h-5" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <div className="flex items-baseline gap-2">
              <span className="font-editorial text-lg sm:text-2xl tracking-tight font-bold truncate">
                OpenChemIndex
              </span>
              <span
                className="text-[11px] font-mono-num px-1.5 py-0.5 rounded border hidden sm:inline-block shrink-0"
                style={{
                  borderColor: 'var(--border-default)',
                  color: 'var(--accent-teal)',
                  backgroundColor: 'var(--accent-teal-soft)',
                }}
              >
                ATLAS
              </span>
            </div>
            <p className="text-[11px] leading-tight hidden sm:block truncate" style={{ color: 'var(--text-muted)' }}>
              {t(lang, 'brandSubtitle')}
            </p>
          </div>
        </button>

        {/* Search Input */}
        <div className="order-4 lg:order-2 w-full lg:flex-1 lg:max-w-xl relative min-w-0">
          <Search
            className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            style={{ color: 'var(--text-muted)' }}
            aria-hidden="true"
          />
          <input
            ref={inputRef}
            type="search"
            value={query}
            aria-label={t(lang, 'searchPlaceholder')}
            onChange={(e) => {
              if (activeTab !== 'catalog') onChangeTab('catalog');
              onQueryChange(e.target.value);
            }}
            onKeyDown={(e) => {
              if (e.key === 'Escape') {
                if (query) {
                  onQueryChange('');
                } else {
                  inputRef.current?.blur();
                }
              }
            }}
            placeholder={t(lang, 'searchPlaceholder')}
            className="w-full pl-9 pr-9 py-2 text-sm rounded-lg border transition-colors"
            style={{
              backgroundColor: 'var(--bg-canvas)',
              borderColor: 'var(--border-default)',
              color: 'var(--text-primary)',
            }}
          />
          {query && (
            <button
              type="button"
              aria-label={t(lang, 'clearSearch')}
              onClick={() => {
                onQueryChange('');
                inputRef.current?.focus();
              }}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 rounded hover:opacity-80 cursor-pointer"
              style={{ color: 'var(--text-muted)' }}
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          )}
        </div>

        {/* Navigation Tabs */}
        <div
          role="tablist"
          aria-label={t(lang, 'primaryViews')}
          className="order-3 sm:order-2 lg:order-3 w-full sm:w-auto grid grid-cols-3 sm:flex items-center p-0.5 rounded-lg border min-w-0"
          style={{
            backgroundColor: 'var(--bg-surface-alt)',
            borderColor: 'var(--border-default)',
          }}
        >
          {tabs.map((tab, idx) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                ref={(el) => {
                  tabRefs.current[idx] = el;
                }}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls="main-content"
                tabIndex={active ? 0 : -1}
                onClick={() => onChangeTab(tab.id)}
                onKeyDown={(e) => handleTabKeyDown(e, idx)}
                className="px-2 sm:px-2.5 py-1.5 sm:py-1 text-xs sm:text-sm font-medium rounded-md transition-colors cursor-pointer truncate text-center"
                style={{
                  backgroundColor: active ? 'var(--bg-surface)' : 'transparent',
                  color: active ? 'var(--accent-primary)' : 'var(--text-secondary)',
                  boxShadow: active ? '0 1px 2px rgba(0,0,0,0.06)' : 'none',
                }}
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* Utility Controls */}
        <div className="order-2 sm:order-3 lg:order-4 flex items-center gap-1.5 sm:gap-2 shrink-0">
          <button
            type="button"
            onClick={onToggleLang}
            aria-label={t(lang, 'toggleLang')}
            title={t(lang, 'toggleLang')}
            className="p-2 rounded-lg border text-xs font-medium flex items-center gap-1 cursor-pointer"
            style={{
              borderColor: 'var(--border-default)',
              backgroundColor: 'var(--bg-surface)',
              color: 'var(--text-secondary)',
            }}
          >
            <Languages className="w-4 h-4" aria-hidden="true" />
            <span className="hidden sm:inline">{lang === 'zh' ? 'EN' : '中文'}</span>
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={dark ? t(lang, 'toggleThemeLight') : t(lang, 'toggleThemeDark')}
            title={dark ? t(lang, 'toggleThemeLight') : t(lang, 'toggleThemeDark')}
            aria-pressed={dark}
            className="p-2 rounded-lg border cursor-pointer"
            style={{
              borderColor: 'var(--border-default)',
              backgroundColor: 'var(--bg-surface)',
              color: 'var(--text-secondary)',
            }}
          >
            {dark ? <Sun className="w-4 h-4" aria-hidden="true" /> : <Moon className="w-4 h-4" aria-hidden="true" />}
          </button>

          <a
            href="https://github.com/FelixJiashengFu/open-chem-index/issues/new?template=submit-repo.yml"
            target="_blank"
            rel="noopener noreferrer"
            className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-opacity hover:opacity-90"
            style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--accent-primary-fg)' }}
          >
            <PlusCircle className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{t(lang, 'submitRepo')}</span>
          </a>
        </div>
      </div>
    </header>
  );
}
