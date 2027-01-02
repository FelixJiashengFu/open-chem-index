import { useMemo, type ReactNode } from 'react';
import { Calendar, Sparkles, Star, Tag, TrendingUp } from 'lucide-react';
import { ExternalIconLink } from './ExternalIconLink';
import { MetricCounter, weeklyDeltaLabel } from './MetricValue';
import { BilingualDescription } from './BilingualDescription';
import type { LoadedCatalog } from '../data/loadCatalog';
import { safeHttpUrl } from '../data/safeUrl';
import { useResolvedRepos } from '../hooks/useResolvedRepos';
import { t } from '../i18n/translations';
import type { DigestEntry, Lang, WeeklyChangelog } from '../types/catalog';

interface WeeklyViewProps {
  changelog: WeeklyChangelog | null;
  loading?: boolean;
  catalog: LoadedCatalog;
  lang: Lang;
  bilingualDesc: boolean;
  onJumpToRepo: (fullName: string) => void;
}

function DigestColumn({
  title,
  icon,
  items,
  catalog,
  lang,
  bilingualDesc,
  emptyText,
  onJump,
}: {
  title: string;
  icon: ReactNode;
  items: DigestEntry[];
  catalog: LoadedCatalog;
  lang: Lang;
  bilingualDesc: boolean;
  emptyText: string;
  onJump: (name: string) => void;
}) {
  const itemNames = useMemo(() => items.slice(0, 25).map((item) => item.full_name), [items]);
  const { map: repoByName } = useResolvedRepos(catalog, itemNames);
  return (
    <div
      className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
      style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
    >
      <h2 className="text-sm font-semibold flex items-center gap-2">
        {icon}
        <span>{title}</span>
      </h2>
      {items.length === 0 ? (
        <p className="text-xs py-6 text-center" style={{ color: 'var(--text-muted)' }}>
          {emptyText}
        </p>
      ) : (
        <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
          {items.slice(0, 25).map((item) => (
            <div
              key={item.full_name}
              className="p-3 rounded-2xl border text-xs min-w-0"
              style={{ backgroundColor: 'var(--bg-canvas)', borderColor: 'var(--border-default)' }}
            >
              <div className="flex items-center justify-between gap-2 min-w-0">
                <button
                  type="button"
                  onClick={() => onJump(item.full_name)}
                  className="font-semibold hover:underline underline-offset-4 text-left truncate cursor-pointer"
                  style={{ color: 'var(--text-primary)' }}
                >
                  {item.full_name}
                </button>
                <ExternalIconLink
                  href={safeHttpUrl(item.url) || `https://github.com/${item.full_name}`}
                  label={`Open ${item.full_name}`}
                />
              </div>
              <BilingualDescription
                repo={repoByName.get(item.full_name.toLowerCase())}
                fallbackDesc={item.desc}
                catalog={catalog}
                lang={lang}
                bilingualDesc={bilingualDesc}
                showBadge={false}
                emptyFallback="—"
                className="mt-1 space-y-0.5"
                primaryClassName="line-clamp-2 break-words [overflow-wrap:anywhere]"
                secondaryClassName="line-clamp-1 text-[11px] break-words [overflow-wrap:anywhere]"
              />
              <div
                className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 font-mono-num text-[11px]"
                style={{ color: 'var(--text-muted)' }}
              >
                {item.platform && item.platform !== 'github' && (
                  <span className="px-1 rounded border" style={{ borderColor: 'var(--border-default)' }}>
                    {item.platform}
                  </span>
                )}
                {(() => {
                  const digestMetric =
                    item.platform === 'journals' || item.full_name.startsWith('biotools/')
                      ? 'citations'
                      : item.platform === 'huggingface'
                        ? 'likes'
                        : 'stars';
                  if (!item.platform || item.platform === 'github' || item.stars > 0) {
                    return (
                      <MetricCounter
                        metric={digestMetric}
                        value={item.stars}
                        delta={item.stars_delta}
                        lang={lang}
                        display="glyph"
                      />
                    );
                  }
                  return item.stars_delta > 0 ? (
                    <span style={{ color: 'var(--accent-teal)' }}>
                      +{item.stars_delta.toLocaleString()}
                      <span className="sr-only"> {weeklyDeltaLabel(digestMetric, lang, item.stars_delta)}</span>
                    </span>
                  ) : null;
                })()}
                {item.release_tag && (
                  <span className="px-1 rounded border" style={{ borderColor: 'var(--border-default)' }}>
                    {item.release_tag}
                  </span>
                )}
                <span>{item.language}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function WeeklyView({ changelog, loading = false, catalog, lang, bilingualDesc, onJumpToRepo }: WeeklyViewProps) {
  if (!changelog) {
    return (
      <div className="relative max-w-[1360px] mx-auto px-4 sm:px-8 py-12 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
        <p role="status">{t(lang, loading ? 'weeklyLoading' : 'weeklyUnavailable')}</p>
      </div>
    );
  }

  return (
    <div className="relative max-w-[1360px] mx-auto px-4 sm:px-8 py-10 space-y-6">
      <div>
        <p className="eyebrow">Weekly · {changelog.generated_at?.slice(0, 10)}</p>
        <h2 className="font-display mt-2 text-3xl sm:text-[2.75rem] leading-tight">{t(lang, 'weeklyTitle')}</h2>
        <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
          {t(lang, 'weeklySubtitle')}
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <DigestColumn
          title={t(lang, 'weeklyRisingSection')}
          icon={<TrendingUp className="w-4 h-4 shrink-0" style={{ color: 'var(--accent-teal)' }} aria-hidden="true" />}
          items={changelog.rising_repos}
          catalog={catalog}
          lang={lang}
          bilingualDesc={bilingualDesc}
          emptyText={t(lang, 'noItemsThisWeek')}
          onJump={onJumpToRepo}
        />
        <DigestColumn
          title={t(lang, 'weeklyReleaseSection')}
          icon={<Tag className="w-4 h-4 shrink-0" style={{ color: 'var(--accent-primary)' }} aria-hidden="true" />}
          items={changelog.recent_releases}
          catalog={catalog}
          lang={lang}
          bilingualDesc={bilingualDesc}
          emptyText={t(lang, 'noItemsThisWeek')}
          onJump={onJumpToRepo}
        />
        <DigestColumn
          title={t(lang, 'weeklyNicheSection')}
          icon={<Sparkles className="w-4 h-4 shrink-0" style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />}
          items={changelog.niche_highlights}
          catalog={catalog}
          lang={lang}
          bilingualDesc={bilingualDesc}
          emptyText={t(lang, 'noItemsThisWeek')}
          onJump={onJumpToRepo}
        />
        <DigestColumn
          title={t(lang, 'weeklyNewSection')}
          icon={<Star className="w-4 h-4 shrink-0" style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />}
          items={changelog.new_repos}
          catalog={catalog}
          lang={lang}
          bilingualDesc={bilingualDesc}
          emptyText={t(lang, 'noItemsThisWeek')}
          onJump={onJumpToRepo}
        />
      </div>

      {changelog.sync_history?.length > 0 && (
        <div
          className="rounded-3xl border p-5 sm:p-6 atlas-panel"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
        >
          <h2 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <Calendar className="w-4 h-4 shrink-0" style={{ color: 'var(--accent-primary)' }} aria-hidden="true" />
            <span>{t(lang, 'syncHistoryTitle')}</span>
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left font-mono-num">
              <thead>
                <tr className="border-b" style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}>
                  <th className="py-2 pr-4 font-medium">{t(lang, 'syncDate')}</th>
                  <th className="py-2 pr-4 font-medium">{t(lang, 'syncMode')}</th>
                  <th className="py-2 pr-4 font-medium">{t(lang, 'syncTotal')}</th>
                  <th className="py-2 pr-4 font-medium">{t(lang, 'syncNew')}</th>
                  <th className="py-2 font-medium">{t(lang, 'syncRising')}</th>
                </tr>
              </thead>
              <tbody>
                {changelog.sync_history.map((h) => (
                  <tr key={h.date} className="border-b last:border-0" style={{ borderColor: 'var(--border-default)' }}>
                    <td className="py-2 pr-4 whitespace-nowrap">{h.date}</td>
                    <td className="py-2 pr-4">{h.mode}</td>
                    <td className="py-2 pr-4">{h.total_repos.toLocaleString()}</td>
                    <td className="py-2 pr-4">{h.new_count.toLocaleString()}</td>
                    <td className="py-2">{h.rising_count.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
