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
      className="relative max-w-[1360px] w-full mx-auto px-4 sm:px-8 pt-6"
    >
      <h2 className="eyebrow mb-3">{t(lang, 'filterByDomain')}</h2>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          aria-pressed={!selectedDomain}
          onClick={() => onSelectDomain('')}
          className="press inline-flex items-center gap-2 h-9 px-3.5 rounded-full border text-left cursor-pointer"
          style={{
            backgroundColor: !selectedDomain ? 'var(--accent-primary)' : 'var(--bg-surface)',
            borderColor: !selectedDomain ? 'var(--accent-primary)' : 'var(--border-default)',
            color: !selectedDomain ? 'var(--accent-primary-fg)' : 'var(--text-primary)',
          }}
        >
          <span className="text-[13px] font-semibold whitespace-nowrap">{t(lang, 'allDomains')}</span>
          <span className="text-[11px] font-mono-num shrink-0 opacity-70">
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
              className="press inline-flex items-center gap-2 h-9 px-3.5 rounded-full border text-left cursor-pointer max-w-full"
              style={{
                backgroundColor: active ? 'var(--accent-primary)' : 'var(--bg-surface)',
                borderColor: active ? 'var(--accent-primary)' : 'var(--border-default)',
                color: active ? 'var(--accent-primary-fg)' : 'var(--text-primary)',
              }}
            >
              <span className="flex items-center gap-1.5 min-w-0">
                <DomainIcon name={dom.icon} className="w-3.5 h-3.5 shrink-0" />
                <span className="text-[13px] font-medium truncate">
                  {lang === 'zh' ? dom.name_zh : dom.name_en}
                </span>
              </span>
              <span className="text-[11px] font-mono-num shrink-0" style={{ color: active ? 'inherit' : 'var(--text-muted)', opacity: active ? 0.75 : 1 }}>
                {dom.count.toLocaleString()}
              </span>
            </button>
          );
        })}
      </div>

      {activeDomain && (
        <div
          className="mt-3 p-2 rounded-2xl border flex flex-wrap items-center gap-1.5"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderColor: 'var(--border-default)',
          }}
        >
          <span className="text-[12px] font-medium px-2 mr-0.5" style={{ color: 'var(--text-muted)' }}>
            {lang === 'zh' ? activeDomain.name_zh : activeDomain.name_en}:
          </span>
          <button
            type="button"
            aria-pressed={!selectedSub}
            onClick={() => onSelectSub('')}
            className="press px-3 py-1.5 rounded-full text-[12.5px] font-medium cursor-pointer max-w-full"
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
                className="press px-3 py-1.5 rounded-full text-[12.5px] font-medium cursor-pointer flex items-center gap-1.5 max-w-full"
                style={{
                  backgroundColor: subActive ? 'var(--accent-primary)' : 'var(--bg-surface-alt)',
                  color: subActive ? 'var(--accent-primary-fg)' : 'var(--text-secondary)',
                }}
              >
                <span className="truncate">{lang === 'zh' ? sub.name_zh : sub.name_en}</span>
                <span className="font-mono-num text-[10.5px] opacity-85 shrink-0">{sub.count.toLocaleString()}</span>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
