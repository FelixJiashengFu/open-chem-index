import { ArrowUpRight, Calendar, Sparkles, Star, Tag, TrendingUp } from 'lucide-react';
import { getBilingualDescription } from '../data/bilingualDesc';
import type { LoadedCatalog } from '../data/loadCatalog';
import { SOURCE_LABELS, t } from '../i18n/translations';
import type { DigestEntry, Lang, WeeklyChangelog } from '../types/catalog';

interface WeeklyViewProps {
  changelog: WeeklyChangelog | null;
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
  icon: React.ReactNode;
  items: DigestEntry[];
  catalog: LoadedCatalog;
  lang: Lang;
  bilingualDesc: boolean;
  emptyText: string;
  onJump: (name: string) => void;
}) {
  const repoByName = new Map(catalog.repos.map((r) => [r.fullNameLower, r]));
  return (
    <div
      className="rounded-xl border p-4 space-y-3 min-w-0"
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
              className="p-2.5 rounded-lg border text-xs min-w-0"
              style={{ backgroundColor: 'var(--bg-canvas)', borderColor: 'var(--border-default)' }}
            >
              <div className="flex items-center justify-between gap-2 min-w-0">
                <button
                  type="button"
                  onClick={() => onJump(item.full_name)}
                  className="font-mono-num font-semibold hover:underline text-left truncate cursor-pointer"
                  style={{ color: 'var(--accent-primary)' }}
                >
                  {item.full_name}
                </button>
                <a
                  href={item.url || `https://github.com/${item.full_name}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={`Open ${item.full_name}`}
                  className="shrink-0 p-0.5 rounded hover:opacity-75"
                  style={{ color: 'var(--text-muted)' }}
                >
                  <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
                </a>
              </div>
              {(() => {
                const matched = repoByName.get(item.full_name.toLowerCase());
                const bi = matched
                  ? getBilingualDescription(matched, catalog, catalog.descZhMap)
                  : { zh: item.desc || '—', en: '' };
                const primary = lang === 'zh' ? bi.zh : bi.en || bi.zh;
                const secondary = bilingualDesc
                  ? lang === 'zh'
                    ? bi.en && bi.en !== bi.zh
                      ? bi.en
                      : ''
                    : bi.zh && bi.zh !== bi.en
                    ? bi.zh
                    : ''
                  : '';
                return (
                  <div className="mt-1 space-y-0.5">
                    <p
                      className="line-clamp-2 break-words [overflow-wrap:anywhere]"
                      style={{ color: 'var(--text-primary)' }}
                    >
                      {primary || '—'}
                    </p>
                    {secondary && (
                      <p
                        className="line-clamp-1 text-[11px] break-words [overflow-wrap:anywhere]"
                        style={{ color: 'var(--text-muted)' }}
                      >
                        {secondary}
                      </p>
                    )}
                  </div>
                );
              })()}
              <div
                className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 font-mono-num text-[11px]"
                style={{ color: 'var(--text-muted)' }}
              >
                {item.platform && item.platform !== 'github' && (
                  <span className="px-1 rounded border" style={{ borderColor: 'var(--border-default)' }}>
                    {item.platform}
                  </span>
                )}
                {(!item.platform || item.platform === 'github' || item.stars > 0) && (
                  <span>★ {item.stars.toLocaleString()}</span>
                )}
                {item.stars_delta > 0 && (
                  <span style={{ color: 'var(--accent-teal)' }}>+{item.stars_delta}</span>
                )}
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

export function WeeklyView({ changelog, catalog, lang, bilingualDesc, onJumpToRepo }: WeeklyViewProps) {
  if (!changelog) {
    return (
      <div className="max-w-[1440px] mx-auto px-3 sm:px-6 py-12 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
        {t(lang, 'weeklyUnavailable')}
      </div>
    );
  }

  return (
    <div className="max-w-[1440px] mx-auto px-3 sm:px-6 py-6 space-y-6">
      <div>
        <h1 className="font-editorial text-2xl sm:text-3xl font-bold">{t(lang, 'weeklyTitle')}</h1>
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
          className="rounded-xl border p-4"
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
                  <th className="py-2 pr-4">Date</th>
                  <th className="py-2 pr-4">Mode</th>
                  <th className="py-2 pr-4">Total Repos</th>
                  <th className="py-2 pr-4">New</th>
                  <th className="py-2">Rising</th>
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

interface InsightsViewProps {
  catalog: LoadedCatalog;
  lang: Lang;
  onFilterPlatform: (platformId: string) => void;
  onFilterDomain: (domId: string) => void;
  onFilterLang: (langName: string) => void;
  onFilterSource: (src: string) => void;
}

export function InsightsView({
  catalog,
  lang,
  onFilterPlatform,
  onFilterDomain,
  onFilterLang,
  onFilterSource,
}: InsightsViewProps) {
  const { meta, platforms } = catalog;
  const activePlatforms = [...platforms].filter((p) => p.count > 0).sort((a, b) => b.count - a.count);
  const maxPlat = Math.max(1, ...activePlatforms.map((p) => p.count));
  const maxDom = Math.max(1, ...meta.domains.map((d) => d.count));
  const topLangs = meta.languages.slice(0, 15);
  const maxLang = Math.max(1, ...topLangs.map((l) => l.count));
  const activeSources = [...meta.sources]
    .filter((s) => (meta.channel_stats?.[s] || 0) > 0)
    .sort((a, b) => (meta.channel_stats?.[b] || 0) - (meta.channel_stats?.[a] || 0))
    .slice(0, 15);
  const maxSrc = Math.max(1, ...activeSources.map((s) => meta.channel_stats?.[s] || 0));

  return (
    <div className="max-w-[1440px] mx-auto px-3 sm:px-6 py-6 space-y-6">
      <div>
        <h1 className="font-editorial text-2xl sm:text-3xl font-bold">{t(lang, 'insightsTitle')}</h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
          {t(lang, 'insightsSubtitle')}
        </p>
      </div>

      {/* Multi-Platform Distribution */}
      {activePlatforms.length > 0 && (
        <div
          className="rounded-xl border p-4 space-y-3 min-w-0"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
        >
          <h2 className="text-sm font-semibold">{t(lang, 'platformDistTitle')}</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-2.5">
            {activePlatforms.map((p) => {
              const rawPct = meta.total_repos > 0 ? (p.count / meta.total_repos) * 100 : 0;
              const pct = rawPct > 0 && rawPct < 0.1 ? '<0.1' : rawPct.toFixed(1);
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => onFilterPlatform(p.id)}
                  className="w-full text-left group cursor-pointer"
                >
                  <div className="flex justify-between gap-2 text-xs mb-1">
                    <span className="group-hover:underline truncate font-medium" style={{ color: 'var(--text-primary)' }}>
                      {lang === 'zh' ? p.name_zh : p.name_en}
                    </span>
                    <span className="font-mono-num shrink-0" style={{ color: 'var(--text-muted)' }}>
                      {p.count.toLocaleString()} ({pct}%)
                    </span>
                  </div>
                  <div
                    aria-hidden="true"
                    className="h-2 rounded-full overflow-hidden"
                    style={{ backgroundColor: 'var(--bg-surface-alt)' }}
                  >
                    <div
                      className="h-full rounded-full transition-all"
                      style={{
                        width: `${Math.max(2, (Math.log10(p.count + 1) / Math.log10(maxPlat + 1)) * 100)}%`,
                        backgroundColor: p.id === 'github' ? 'var(--accent-primary)' : 'var(--accent-teal)',
                      }}
                    />
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Domain Distribution */}
        <div
          className="rounded-xl border p-4 space-y-3 min-w-0"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
        >
          <h2 className="text-sm font-semibold">{t(lang, 'domainDistTitle')}</h2>
          <div className="space-y-2">
            {meta.domains.map((d) => (
              <button
                key={d.id}
                type="button"
                onClick={() => onFilterDomain(d.id)}
                className="w-full text-left group cursor-pointer"
              >
                <div className="flex justify-between gap-2 text-xs mb-1">
                  <span className="group-hover:underline truncate" style={{ color: 'var(--text-primary)' }}>
                    {lang === 'zh' ? d.name_zh : d.name_en}
                  </span>
                  <span className="font-mono-num shrink-0" style={{ color: 'var(--text-muted)' }}>
                    {d.count.toLocaleString()}
                  </span>
                </div>
                <div
                  aria-hidden="true"
                  className="h-2 rounded-full overflow-hidden"
                  style={{ backgroundColor: 'var(--bg-surface-alt)' }}
                >
                  <div
                    className="h-full rounded-full transition-all"
                    style={{
                      width: `${Math.max(2, (d.count / maxDom) * 100)}%`,
                      backgroundColor: 'var(--accent-primary)',
                    }}
                  />
                </div>
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-5 min-w-0">
          {/* Languages */}
          <div
            className="rounded-xl border p-4 space-y-3 min-w-0"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
          >
            <h2 className="text-sm font-semibold">{t(lang, 'langDistTitle')}</h2>
            <div className="space-y-2">
              {topLangs.map((l) => (
                <button
                  key={l.name}
                  type="button"
                  onClick={() => onFilterLang(l.name)}
                  className="w-full text-left group cursor-pointer"
                >
                  <div className="flex justify-between gap-2 text-xs mb-1">
                    <span className="group-hover:underline truncate">{l.name}</span>
                    <span className="font-mono-num shrink-0" style={{ color: 'var(--text-muted)' }}>
                      {l.count.toLocaleString()}
                    </span>
                  </div>
                  <div
                    aria-hidden="true"
                    className="h-2 rounded-full overflow-hidden"
                    style={{ backgroundColor: 'var(--bg-surface-alt)' }}
                  >
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: `${Math.max(2, (l.count / maxLang) * 100)}%`,
                        backgroundColor: 'var(--accent-teal)',
                      }}
                    />
                  </div>
                </button>
              ))}
            </div>
          </div>

          {/* Multi-Channel Coverage */}
          <div
            className="rounded-xl border p-4 space-y-3 min-w-0"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
          >
            <h2 className="text-sm font-semibold">{t(lang, 'channelDistTitle')}</h2>
            <div className="space-y-2">
              {activeSources.map((src) => {
                const cnt = meta.channel_stats?.[src] || 0;
                return (
                  <button
                    key={src}
                    type="button"
                    onClick={() => onFilterSource(src)}
                    className="w-full text-left group cursor-pointer"
                  >
                    <div className="flex justify-between gap-2 text-xs mb-1">
                      <span className="group-hover:underline truncate">{SOURCE_LABELS[src]?.[lang] || src}</span>
                      <span className="font-mono-num shrink-0" style={{ color: 'var(--text-muted)' }}>
                        {cnt.toLocaleString()}
                      </span>
                    </div>
                    <div
                      aria-hidden="true"
                      className="h-2 rounded-full overflow-hidden"
                      style={{ backgroundColor: 'var(--bg-surface-alt)' }}
                    >
                      <div
                        className="h-full rounded-full"
                        style={{
                          width: `${Math.max(2, (cnt / maxSrc) * 100)}%`,
                          backgroundColor: 'var(--accent-amber)',
                        }}
                      />
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
