import { CalendarClock, Database, Layers, Sparkles, Terminal } from 'lucide-react';
import { t } from '../i18n/translations';
import type { CatalogMeta, Lang } from '../types/catalog';

interface StatsStripProps {
  meta: CatalogMeta;
  lang: Lang;
  onSelectNiche: () => void;
}

export function StatsStrip({ meta, lang, onSelectNiche }: StatsStripProps) {
  const syncDate = meta.generated_at ? meta.generated_at.slice(0, 10) : '';

  return (
    <section
      aria-label={t(lang, 'statsSummary')}
      className="border-b"
      style={{
        backgroundColor: 'var(--bg-surface)',
        borderColor: 'var(--border-default)',
      }}
    >
      <div className="max-w-[1440px] mx-auto px-3 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 text-xs">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 sm:gap-x-6 min-w-0">
          <div className="flex items-center gap-1.5">
            <Database className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--accent-primary)' }} aria-hidden="true" />
            <span style={{ color: 'var(--text-muted)' }}>{t(lang, 'totalIndexed')}:</span>
            <span className="font-mono-num font-semibold" style={{ color: 'var(--text-primary)' }}>
              {meta.total_repos.toLocaleString()}
            </span>
          </div>

          <div className="flex items-center gap-1.5">
            <Layers className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--accent-teal)' }} aria-hidden="true" />
            <span style={{ color: 'var(--text-muted)' }}>{t(lang, 'domainsCount')}:</span>
            <span className="font-mono-num font-semibold">{meta.domains.length}</span>
          </div>

          <div className="hidden sm:flex items-center gap-1.5">
            <Terminal className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--text-muted)' }} aria-hidden="true" />
            <span style={{ color: 'var(--text-muted)' }}>{t(lang, 'languagesCount')}:</span>
            <span className="font-mono-num font-semibold">{meta.languages.length}</span>
          </div>

          <button
            type="button"
            onClick={onSelectNiche}
            className="flex items-center gap-1.5 px-2 py-0.5 rounded-md border transition-colors hover:opacity-85 cursor-pointer"
            style={{
              backgroundColor: 'var(--badge-gem-bg)',
              color: 'var(--badge-gem-text)',
              borderColor: 'transparent',
            }}
          >
            <Sparkles className="w-3 h-3 shrink-0" aria-hidden="true" />
            <span>{t(lang, 'nicheGemsCount')}:</span>
            <span className="font-mono-num font-semibold">{meta.niche_gems_count.toLocaleString()}</span>
          </button>
        </div>

        <div className="flex items-center gap-2 min-w-0" style={{ color: 'var(--text-muted)' }}>
          <CalendarClock className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--accent-teal)' }} aria-hidden="true" />
          <span className="truncate">
            {t(lang, 'weeklyUpdated')}:{' '}
            <strong className="font-mono-num" style={{ color: 'var(--text-primary)' }}>
              {syncDate}
            </strong>
          </span>
          <span className="hidden md:inline shrink-0">· {t(lang, 'autoScheduleBadge')}</span>
        </div>
      </div>
    </section>
  );
}
