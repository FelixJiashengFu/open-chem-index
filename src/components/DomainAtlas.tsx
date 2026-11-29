import { t } from '../i18n/translations';
import type { DomainMeta, Lang } from '../types/catalog';
import { DomainIcon } from './DomainIcon';

interface DomainAtlasProps {
  domains: DomainMeta[];
  totalRepos: number;
  selectedDomain: string;
  selectedSub: string;
  lang: Lang;
  onSelectDomain: (domainId: string) => void;
  onSelectSub: (subId: string) => void;
}

export function DomainAtlas({
  domains,
  totalRepos,
  selectedDomain,
  selectedSub,
  lang,
  onSelectDomain,
  onSelectSub,
}: DomainAtlasProps) {
  const activeDomain = domains.find((d) => d.id === selectedDomain);

  return (
    <section
      aria-label={t(lang, 'allDomains')}
      className="max-w-[1440px] w-full mx-auto px-3 sm:px-6 pt-4 pb-2"
    >
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 lg:grid-cols-8 gap-2">
        <button
          type="button"
          aria-pressed={!selectedDomain}
          onClick={() => onSelectDomain('')}
          className="min-w-0 w-full flex items-center justify-between gap-1.5 px-2.5 sm:px-3 py-2 rounded-lg border text-left transition-colors cursor-pointer"
          style={{
            backgroundColor: !selectedDomain ? 'var(--accent-primary)' : 'var(--bg-surface)',
            borderColor: !selectedDomain ? 'var(--accent-primary)' : 'var(--border-default)',
            color: !selectedDomain ? 'var(--accent-primary-fg)' : 'var(--text-primary)',
          }}
        >
          <span className="text-xs font-semibold truncate">{t(lang, 'allDomains')}</span>
          <span className="text-[11px] font-mono-num shrink-0 opacity-90">
            {totalRepos.toLocaleString()}
          </span>
        </button>

        {domains.map((dom) => {
          const active = selectedDomain === dom.id;
          return (
            <button
              key={dom.id}
              type="button"
              aria-pressed={active}
              onClick={() => onSelectDomain(active ? '' : dom.id)}
              title={lang === 'zh' ? dom.desc_zh : dom.desc_en}
              className="min-w-0 w-full flex items-center justify-between gap-1.5 px-2.5 py-2 rounded-lg border text-left transition-colors cursor-pointer"
              style={{
                backgroundColor: active ? 'var(--accent-primary-soft)' : 'var(--bg-surface)',
                borderColor: active ? 'var(--accent-primary)' : 'var(--border-default)',
                color: active ? 'var(--accent-primary)' : 'var(--text-primary)',
              }}
            >
              <span className="flex items-center gap-1.5 min-w-0">
                <DomainIcon name={dom.icon} className="w-3.5 h-3.5 shrink-0" />
                <span className="text-xs font-medium truncate">
                  {lang === 'zh' ? dom.name_zh : dom.name_en}
                </span>
              </span>
              <span className="text-[11px] font-mono-num shrink-0" style={{ color: 'var(--text-muted)' }}>
                {dom.count.toLocaleString()}
              </span>
            </button>
          );
        })}
      </div>

      {activeDomain && (
        <div
          className="mt-2.5 p-2.5 rounded-lg border flex flex-wrap items-center gap-1.5"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderColor: 'var(--border-default)',
          }}
        >
          <span className="text-xs font-medium mr-1" style={{ color: 'var(--text-muted)' }}>
            {lang === 'zh' ? activeDomain.name_zh : activeDomain.name_en}:
          </span>
          <button
            type="button"
            aria-pressed={!selectedSub}
            onClick={() => onSelectSub('')}
            className="px-2.5 py-1 rounded-md text-xs font-medium transition-colors cursor-pointer max-w-full"
            style={{
              backgroundColor: !selectedSub ? 'var(--accent-primary)' : 'var(--bg-surface-alt)',
              color: !selectedSub ? 'var(--accent-primary-fg)' : 'var(--text-secondary)',
            }}
          >
            {t(lang, 'allSubcategories')}
          </button>
          {activeDomain.subcategories.map((sub) => {
            const subActive = selectedSub === sub.id;
            return (
              <button
                key={sub.id}
                type="button"
                aria-pressed={subActive}
                onClick={() => onSelectSub(subActive ? '' : sub.id)}
                className="px-2.5 py-1 rounded-md text-xs font-medium transition-colors cursor-pointer flex items-center gap-1.5 max-w-full"
                style={{
                  backgroundColor: subActive ? 'var(--accent-primary)' : 'var(--bg-surface-alt)',
                  color: subActive ? 'var(--accent-primary-fg)' : 'var(--text-secondary)',
                }}
              >
                <span className="truncate">{lang === 'zh' ? sub.name_zh : sub.name_en}</span>
                <span className="font-mono-num text-[10px] opacity-85 shrink-0">{sub.count}</span>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
