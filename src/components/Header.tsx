import { Languages, Moon, Search, Star, Sun } from 'lucide-react';
import { t, toBcp47 } from '../i18n/translations';
import type { Lang, ViewTab } from '../types/catalog';
import { Column, Divider } from './Frame';

const REPO = 'https://github.com/FelixJiashengFu/open-chem-index';

interface HeaderProps {
  lang: Lang;
  onToggleLang: () => void;
  dark: boolean;
  onToggleTheme: () => void;
  activeTab: ViewTab;
  onChangeTab: (tab: ViewTab) => void;
  onHome: () => void;
  onOpenSearch: () => void;
}

function GithubMark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0 0 24 12c0-6.63-5.37-12-12-12z" />
    </svg>
  );
}

export function Header({ lang, onToggleLang, dark, onToggleTheme, activeTab, onChangeTab, onHome, onOpenSearch }: HeaderProps) {
  const zh = lang === 'zh';
  const starLabel = zh ? '在 GitHub 上给 OpenChemIndex 点星' : 'Star OpenChemIndex on GitHub';
  const navLinks: { label: string; href?: string; onClick?: () => void }[] = [
    {
      label: t(lang, 'navAtlas'),
      onClick: () => {
        onChangeTab('catalog');
        window.scrollTo({ top: 0, behavior: 'smooth' });
      },
    },
    { label: t(lang, 'navMethodology'), href: `${REPO}/blob/main/docs/METHODOLOGY_AND_ARCHITECTURE${zh ? '.zh-CN' : ''}.md` },
    { label: t(lang, 'navChangelog'), href: `${REPO}/releases` },
    { label: t(lang, 'navData'), href: `${REPO}/tree/main/public/data` },
    { label: t(lang, 'submitRepo'), href: `${REPO}/issues/new?template=submit-repo.yml` },
  ];

  const iconBtn =
    'press inline-flex h-9 items-center justify-center gap-1.5 rounded-full px-2 lg:px-2.5 text-[13px] font-medium cursor-pointer hover:bg-[var(--accent-primary-soft)]';

  return (
    <header
      className="sticky top-0 z-30 backdrop-blur-md"
      style={{ backgroundColor: 'color-mix(in srgb, var(--bg-canvas) 86%, transparent)' }}
    >
      <Column className="flex h-16 items-center justify-between gap-3 max-[360px]:gap-1">
        <button
          type="button"
          aria-label={t(lang, 'homeLink')}
          onClick={onHome}
          className="press flex items-center text-[16px] max-[360px]:text-[14px] lg:text-[19px] tracking-tight cursor-pointer shrink-0"
          style={{ color: 'var(--text-primary)' }}
        >
          <img src="./favicon.svg?v=elements" alt="" width="32" height="32" className="mr-2 size-7 max-[360px]:mr-1.5 max-[360px]:size-6 lg:size-8" />
          <span className="font-light">Open</span>
          <span className="font-semibold">ChemIndex</span>
        </button>

        <nav
          aria-label={t(lang, 'primaryViews')}
          className="hidden md:flex xl:absolute xl:left-1/2 xl:-translate-x-1/2 whitespace-nowrap md:max-lg:[&>*]:px-1.5 items-center gap-0.5 rounded-full border p-1"
          style={{ borderColor: 'var(--border-default)', backgroundColor: 'var(--bg-surface)' }}
        >
          {navLinks.map((item) =>
            item.href ? (
              <a
                key={item.label}
                href={item.href}
                target="_blank"
                rel="noopener noreferrer"
                className="press rounded-full px-3.5 py-1.5 text-[13px] font-medium hover:bg-[var(--accent-primary-soft)]"
                style={{ color: 'var(--text-secondary)' }}
              >
                {item.label}
              </a>
            ) : (
              <button
                key={item.label}
                type="button"
                onClick={item.onClick}
                aria-current={activeTab === 'catalog' ? 'page' : undefined}
                className="press rounded-full px-3.5 py-1.5 text-[13px] font-medium cursor-pointer hover:bg-[var(--accent-primary-soft)]"
                style={{
                  color: activeTab === 'catalog' ? 'var(--text-primary)' : 'var(--text-secondary)',
                  backgroundColor: activeTab === 'catalog' ? 'var(--accent-primary-soft)' : undefined,
                }}
              >
                {item.label}
              </button>
            )
          )}
        </nav>

        <div className="flex items-center gap-0.5 shrink-0" style={{ color: 'var(--text-secondary)' }}>
          <button type="button" onClick={onOpenSearch} aria-label={t(lang, 'openSearch')} title={t(lang, 'openSearch')} className={iconBtn}>
            <Search className="w-4 h-4" aria-hidden="true" />
          </button>
          <a
            href={REPO}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={starLabel}
            title={starLabel}
            className={`${iconBtn} group bg-[var(--accent-primary-soft)] hover:text-[var(--text-primary)]`}
          >
            <span className="relative">
              <GithubMark className="w-4 h-4" />
              <Star
                className="absolute -bottom-1 -right-1 size-3 fill-amber-300 text-amber-900 motion-safe:transition-transform group-hover:scale-110"
                aria-hidden="true"
              />
            </span>
            <span className="hidden lg:inline">{zh ? '点星' : 'Star'}</span>
          </a>
          <button type="button" onClick={onToggleLang} aria-label={t(lang, 'toggleLang')} title={t(lang, 'toggleLang')} className={iconBtn}>
            <Languages className="w-4 h-4" aria-hidden="true" />
            <span lang={toBcp47(zh ? 'en' : 'zh')} className="hidden min-[880px]:inline">
              {zh ? 'EN' : '中文'}
            </span>
          </button>
          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={dark ? t(lang, 'toggleThemeLight') : t(lang, 'toggleThemeDark')}
            title={dark ? t(lang, 'toggleThemeLight') : t(lang, 'toggleThemeDark')}
            aria-pressed={dark}
            className={iconBtn}
          >
            {dark ? <Sun className="w-4 h-4" aria-hidden="true" /> : <Moon className="w-4 h-4" aria-hidden="true" />}
          </button>
        </div>
      </Column>
      <Divider />
    </header>
  );
}
