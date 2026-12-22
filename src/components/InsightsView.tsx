import { useId, useMemo } from 'react';
import { ArrowUpRight, Calendar, Sparkles, Star, Tag, TrendingUp } from 'lucide-react';
import {
  AccessibleChartData,
  buildHistogramTableData,
  formatChartPercent,
  sampleLorenzDeciles,
} from './AccessibleChartData';
import { metricGlyph } from './MetricValue';
import { getBilingualDescription } from '../data/bilingualDesc';
import type { LoadedCatalog } from '../data/loadCatalog';
import { safeHttpUrl } from '../data/safeUrl';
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
  const repoByName = catalog.repoByNameLower;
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
                <a
                  href={safeHttpUrl(item.url) || `https://github.com/${item.full_name}`}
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
                  <span>
                    {metricGlyph(
                      item.platform === 'journals' || item.full_name.startsWith('biotools/')
                        ? 'citations'
                        : item.platform === 'huggingface'
                          ? 'likes'
                          : 'stars',
                    )}{' '}
                    {item.stars.toLocaleString()}
                  </span>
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
      <div className="relative max-w-[1360px] mx-auto px-4 sm:px-8 py-12 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
        {t(lang, 'weeklyUnavailable')}
      </div>
    );
  }

  return (
    <div className="relative max-w-[1360px] mx-auto px-4 sm:px-8 py-10 space-y-6">
      <div>
        <p className="eyebrow">Weekly · {changelog.generated_at?.slice(0, 10)}</p>
        <h1 className="font-display mt-2 text-3xl sm:text-[2.75rem] leading-tight">{t(lang, 'weeklyTitle')}</h1>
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

interface InsightsViewProps {
  catalog: LoadedCatalog;
  lang: Lang;
  onFilterPlatform: (platformId: string) => void;
  onFilterDomain: (domId: string) => void;
  onFilterLang: (langName: string) => void;
  onFilterSource: (src: string) => void;
  onFilterLicense?: (licName: string) => void;
}

export function InsightsView({
  catalog,
  lang,
  onFilterPlatform,
  onFilterDomain,
  onFilterLang,
  onFilterSource,
  onFilterLicense,
}: InsightsViewProps) {
  const { meta, platforms, repos } = catalog;
  const activePlatforms = [...platforms].filter((p) => p.count > 0).sort((a, b) => b.count - a.count);
  const maxPlat = Math.max(1, ...activePlatforms.map((p) => p.count));
  const maxDom = Math.max(1, ...meta.domains.map((d) => d.count));
  const topLangs = meta.languages.slice(0, 15);
  const maxLang = Math.max(1, ...topLangs.map((l) => l.count));
  const topLicenses = useMemo(() => meta.licenses.filter((l) => l.count > 0).slice(0, 10), [meta.licenses]);
  const maxLic = Math.max(1, ...topLicenses.map((l) => l.count));
  const activeSources = [...meta.sources]
    .filter((s) => (meta.channel_stats?.[s] || 0) > 0)
    .sort((a, b) => (meta.channel_stats?.[b] || 0) - (meta.channel_stats?.[a] || 0))
    .slice(0, 15);
  const maxSrc = Math.max(1, ...activeSources.map((s) => meta.channel_stats?.[s] || 0));

  const analytics = useMemo(() => {
    const ghStars = repos
      .filter((r) => !r.isNonGithub)
      .map((r) => r.stars)
      .sort((a, b) => a - b);
    const nGh = ghStars.length;
    const totalStars = ghStars.reduce((acc, s) => acc + s, 0);
    let weightedSum = 0;
    let nicheCount = 0;
    for (let i = 0; i < nGh; i++) {
      weightedSum += (2 * (i + 1) - nGh - 1) * ghStars[i];
      if (ghStars[i] < 60) nicheCount++;
    }
    const gini = nGh > 0 && totalStars > 0 ? weightedSum / (nGh * totalStars) : 0;
    const top1Count = Math.max(1, Math.floor(nGh * 0.01));
    const top1Stars = ghStars.slice(nGh - top1Count).reduce((a, b) => a + b, 0);
    const top1Share = totalStars > 0 ? (top1Stars / totalStars) * 100 : 0;
    const nichePct = nGh > 0 ? (nicheCount / nGh) * 100 : 0;

    // 25-point Lorenz curve
    const lorenzPts: [number, number][] = [[0, 0]];
    if (nGh > 0 && totalStars > 0) {
      let running = 0;
      const samples = 25;
      let nextStep = 1;
      for (let i = 0; i < nGh; i++) {
        running += ghStars[i];
        const fracX = (i + 1) / nGh;
        if (fracX >= nextStep / samples || i === nGh - 1) {
          lorenzPts.push([fracX, running / totalStars]);
          nextStep++;
        }
      }
    } else {
      lorenzPts.push([1, 1]);
    }

    // 10-bin Quality Histogram [0,10)..[90,100]
    const bins = new Array<number>(10).fill(0);
    let qSum = 0;
    const qSorted = repos.map((r) => {
      qSum += r.quality;
      const b = Math.min(9, Math.max(0, Math.floor(r.quality / 10)));
      bins[b]++;
      return r.quality;
    });
    qSorted.sort((a, b) => a - b);
    const meanQ = repos.length > 0 ? qSum / repos.length : 0;
    const medianQ = repos.length > 0 ? qSorted[Math.floor(repos.length / 2)] : 0;
    const maxBin = Math.max(1, ...bins);

    // Live metadata reliability & provenance telemetry
    let licensedCount = 0;
    let identifiedLangCount = 0;
    let validHomepageCount = 0;
    let multiChannelCount = 0;
    let beyondGithubCount = 0;
    let active365Count = 0;
    for (let i = 0; i < repos.length; i++) {
      const r = repos[i];
      if (r.license && r.license !== 'Unspecified') licensedCount++;
      if (r.language && r.language !== 'Other') identifiedLangCount++;
      if (r.homepage) validHomepageCount++;
      // Popcount of srcMask >= 2
      const m = r.srcMask;
      if (m !== 0 && (m & (m - 1)) !== 0) multiChannelCount++;
      if (r.isNonGithub) beyondGithubCount++;
      if (r.pushedDays <= 365) active365Count++;
    }
    const denom = Math.max(1, repos.length);

    return {
      gini,
      top1Share,
      nichePct,
      lorenzPts,
      bins,
      maxBin,
      meanQ,
      medianQ,
      licensedPct: (licensedCount / denom) * 100,
      identifiedLangPct: (identifiedLangCount / denom) * 100,
      validHomepagePct: (validHomepageCount / denom) * 100,
      multiChannelPct: (multiChannelCount / denom) * 100,
      beyondGithubPct: (beyondGithubCount / denom) * 100,
      active365Pct: (active365Count / denom) * 100,
    };
  }, [repos]);

  // SVG coordinate helpers for Lorenz chart (viewBox 0 0 360 180)
  const lorenzPath = useMemo(() => {
    const x0 = 38;
    const y0 = 148;
    const w = 302;
    const h = 126;
    const coords = analytics.lorenzPts.map(([fx, fy]) => [
      (x0 + fx * w).toFixed(1),
      (y0 - fy * h).toFixed(1),
    ]);
    const lineD = coords.map((pt, idx) => `${idx === 0 ? 'M' : 'L'}${pt[0]},${pt[1]}`).join(' ');
    const areaD = `${lineD} L${(x0 + w).toFixed(1)},${y0} L${x0},${y0} Z`;
    return { lineD, areaD, x0, y0, w, h };
  }, [analytics.lorenzPts]);

  const lorenzHeadingId = useId();
  const lorenzSummaryId = useId();
  const qualityHeadingId = useId();
  const qualitySummaryId = useId();
  const locale = lang === 'zh' ? 'zh-CN' : 'en-US';

  const lorenzTableRows = useMemo(
    () =>
      sampleLorenzDeciles(analytics.lorenzPts).map(([fx, fy], idx) => ({
        key: `decile-${idx}`,
        cells: [formatChartPercent(fx), formatChartPercent(fy)],
      })),
    [analytics.lorenzPts],
  );

  const lorenzSummary = t(lang, 'lorenzSummary', {
    gini: analytics.gini.toFixed(3),
    top1: analytics.top1Share.toFixed(1),
    niche: analytics.nichePct.toFixed(1),
  });

  const histogramTable = useMemo(
    () => buildHistogramTableData(analytics.bins, repos.length, locale),
    [analytics.bins, repos.length, locale],
  );

  const qualityHistSummary = t(lang, 'qualityHistSummary', {
    total: repos.length,
    mean: analytics.meanQ.toFixed(1),
    median: analytics.medianQ.toFixed(1),
    peakRange: histogramTable.peakRange,
    peakCount: histogramTable.peakCount,
  });

  return (
    <div className="relative max-w-[1360px] mx-auto px-4 sm:px-8 py-10 space-y-6">
      <div>
        <p className="eyebrow">Insights · {meta.generated_at?.slice(0, 10)}</p>
        <h1 className="font-display mt-2 text-3xl sm:text-[2.75rem] leading-tight">{t(lang, 'insightsTitle')}</h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
          {t(lang, 'insightsSubtitle')}
        </p>
      </div>

      {/* Multi-Platform Distribution */}
      {activePlatforms.length > 0 && (
        <div
          className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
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
          className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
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
            className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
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
            className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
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

      {/* Quantitative Ecosystem Analytics: Lorenz Curve, Quality Distribution & Licenses */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Lorenz Curve & Gini */}
        <div
          className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
        >
          <div>
            <h2 id={lorenzHeadingId} className="text-sm font-semibold">{t(lang, 'lorenzCardTitle')}</h2>
            <p className="text-[11px] mt-0.5" style={{ color: 'var(--text-muted)' }}>
              {t(lang, 'lorenzSubtitle')}
            </p>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-2xl px-2 py-2.5" style={{ backgroundColor: 'var(--bg-surface-alt)' }}>
              <div className="text-sm font-bold font-mono-num" style={{ color: 'var(--accent-primary)' }}>
                {analytics.gini.toFixed(3)}
              </div>
              <div className="text-[10px]" style={{ color: 'var(--text-muted)' }}>
                {t(lang, 'giniLabel')}
              </div>
            </div>
            <div className="rounded-2xl px-2 py-2.5" style={{ backgroundColor: 'var(--bg-surface-alt)' }}>
              <div className="text-sm font-bold font-mono-num" style={{ color: 'var(--accent-amber)' }}>
                {analytics.top1Share.toFixed(1)}%
              </div>
              <div className="text-[10px]" style={{ color: 'var(--text-muted)' }}>
                {t(lang, 'top1PctLabel')}
              </div>
            </div>
            <div className="rounded-2xl px-2 py-2.5" style={{ backgroundColor: 'var(--bg-surface-alt)' }}>
              <div className="text-sm font-bold font-mono-num" style={{ color: 'var(--accent-teal)' }}>
                {analytics.nichePct.toFixed(1)}%
              </div>
              <div className="text-[10px]" style={{ color: 'var(--text-muted)' }}>
                {t(lang, 'nicheShareLabel')}
              </div>
            </div>
          </div>
          <AccessibleChartData
            summaryId={lorenzSummaryId}
            summary={lorenzSummary}
            caption={t(lang, 'lorenzTableCaption')}
            columns={[
              { key: 'repoShare', label: t(lang, 'lorenzRepoShareCol') },
              { key: 'starShare', label: t(lang, 'lorenzStarShareCol') },
            ]}
            rows={lorenzTableRows}
          >
            <svg
              viewBox="0 0 360 180"
              className="w-full h-auto"
              role="img"
              aria-labelledby={lorenzHeadingId}
              aria-describedby={lorenzSummaryId}
            >
              <line
                x1={lorenzPath.x0}
                y1={lorenzPath.y0}
                x2={lorenzPath.x0 + lorenzPath.w}
                y2={lorenzPath.y0 - lorenzPath.h}
                stroke="var(--border-strong)"
                strokeDasharray="4 3"
                strokeWidth="1.2"
              />
              <line
                x1={lorenzPath.x0}
                y1={lorenzPath.y0}
                x2={lorenzPath.x0 + lorenzPath.w}
                y2={lorenzPath.y0}
                stroke="var(--border-default)"
                strokeWidth="1"
              />
              <line
                x1={lorenzPath.x0}
                y1={lorenzPath.y0 - lorenzPath.h}
                x2={lorenzPath.x0}
                y2={lorenzPath.y0}
                stroke="var(--border-default)"
                strokeWidth="1"
              />
              <path d={lorenzPath.areaD} fill="var(--accent-teal)" fillOpacity="0.16" />
              <path d={lorenzPath.lineD} fill="none" stroke="var(--accent-teal)" strokeWidth="2.4" />
              <text x={lorenzPath.x0} y="164" fontSize="9.5" fill="var(--text-muted)">
                0%
              </text>
              <text x={lorenzPath.x0 + lorenzPath.w - 18} y="164" fontSize="9.5" fill="var(--text-muted)">
                100%
              </text>
              <text x="8" y={lorenzPath.y0 - lorenzPath.h + 8} fontSize="9.5" fill="var(--text-muted)">
                100%
              </text>
              <text x="16" y={lorenzPath.y0} fontSize="9.5" fill="var(--text-muted)">
                0%
              </text>
              <text x="140" y="54" fontSize="9.5" fill="var(--text-muted)">
                {t(lang, 'equalityLine')}
              </text>
              <text x="176" y="136" fontSize="9.5" fontWeight="600" fill="var(--accent-teal)">
                {t(lang, 'empiricalCurve')}
              </text>
            </svg>
          </AccessibleChartData>
        </div>

        {/* Quality Distribution Histogram */}
        <div
          className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
        >
          <div>
            <h2 id={qualityHeadingId} className="text-sm font-semibold">{t(lang, 'qualityHistTitle')}</h2>
            <p className="text-[11px] mt-0.5" style={{ color: 'var(--text-muted)' }}>
              {t(lang, 'qualityHistSubtitle')}
            </p>
          </div>
          <div className="grid grid-cols-2 gap-2 text-center">
            <div className="rounded-2xl px-2 py-2.5" style={{ backgroundColor: 'var(--bg-surface-alt)' }}>
              <div className="text-sm font-bold font-mono-num" style={{ color: 'var(--accent-primary)' }}>
                {analytics.meanQ.toFixed(1)}
              </div>
              <div className="text-[10px]" style={{ color: 'var(--text-muted)' }}>
                {t(lang, 'meanLabel')}
              </div>
            </div>
            <div className="rounded-2xl px-2 py-2.5" style={{ backgroundColor: 'var(--bg-surface-alt)' }}>
              <div className="text-sm font-bold font-mono-num" style={{ color: 'var(--accent-teal)' }}>
                {analytics.medianQ.toFixed(1)}
              </div>
              <div className="text-[10px]" style={{ color: 'var(--text-muted)' }}>
                {t(lang, 'medianLabel')}
              </div>
            </div>
          </div>
          <AccessibleChartData
            summaryId={qualitySummaryId}
            summary={qualityHistSummary}
            caption={t(lang, 'qualityHistTableCaption')}
            columns={[
              { key: 'scoreRange', label: t(lang, 'qualityScoreRangeCol') },
              { key: 'repoCount', label: t(lang, 'qualityRepoCountCol') },
              { key: 'catalogShare', label: t(lang, 'qualityCatalogShareCol') },
            ]}
            rows={histogramTable.rows}
          >
            <svg
              viewBox="0 0 360 180"
              className="w-full h-auto"
              role="img"
              aria-labelledby={qualityHeadingId}
              aria-describedby={qualitySummaryId}
            >
              {analytics.bins.map((cnt, idx) => {
                const barW = 24;
                const gap = 7;
                const x = 24 + idx * (barW + gap);
                const maxH = 122;
                const barH = Math.max(2, (cnt / analytics.maxBin) * maxH);
                const y = 148 - barH;
                const fill = idx >= 7 ? 'var(--accent-teal)' : 'var(--accent-primary)';
                return (
                  <g key={idx}>
                    <rect x={x} y={y} width={barW} height={barH} rx="3" fill={fill} fillOpacity="0.88" />
                    <text
                      x={x + barW / 2}
                      y="164"
                      textAnchor="middle"
                      fontSize="8.5"
                      fill="var(--text-muted)"
                    >
                      {idx * 10}
                    </text>
                    {cnt > 0 && (
                      <text
                        x={x + barW / 2}
                        y={y - 4}
                        textAnchor="middle"
                        fontSize="8"
                        fill="var(--text-secondary)"
                      >
                        {cnt >= 1000 ? `${(cnt / 1000).toFixed(1)}k` : cnt}
                      </text>
                    )}
                  </g>
                );
              })}
              <line x1="20" y1="148" x2="342" y2="148" stroke="var(--border-default)" strokeWidth="1" />
            </svg>
          </AccessibleChartData>
        </div>

        {/* Open-Source Licenses */}
        <div
          className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
        >
          <h2 className="text-sm font-semibold">{t(lang, 'licenseDistTitle')}</h2>
          <div className="space-y-2">
            {topLicenses.map((lic) => {
              const isUnspecified = lic.name === 'Unspecified';
              const rowContent = (
                <>
                  <div className="flex justify-between gap-2 text-xs mb-1">
                    <span
                      className={isUnspecified ? 'truncate' : 'group-hover:underline truncate'}
                      style={{ color: isUnspecified ? 'var(--text-muted)' : 'var(--text-primary)' }}
                    >
                      {lic.name}
                    </span>
                    <span className="font-mono-num shrink-0" style={{ color: 'var(--text-muted)' }}>
                      {lic.count.toLocaleString()}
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
                        width: `${Math.max(2, (lic.count / maxLic) * 100)}%`,
                        backgroundColor: isUnspecified ? 'var(--border-strong)' : 'var(--accent-primary)',
                      }}
                    />
                  </div>
                </>
              );
              if (isUnspecified || !onFilterLicense) {
                return (
                  <div key={lic.name} className="w-full text-left">
                    {rowContent}
                  </div>
                );
              }
              return (
                <button
                  key={lic.name}
                  type="button"
                  onClick={() => onFilterLicense(lic.name)}
                  className="w-full text-left group cursor-pointer"
                >
                  {rowContent}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Catalog Reliability & Metadata Hygiene */}
      <div
        className="rounded-3xl border p-5 sm:p-6 space-y-4 min-w-0 atlas-panel"
        style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
      >
        <div>
          <h2 className="text-sm font-semibold">{t(lang, 'reliabilityTitle')}</h2>
          <p className="text-[11px] mt-0.5" style={{ color: 'var(--text-muted)' }}>
            {t(lang, 'reliabilitySubtitle')}
          </p>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[
            { label: t(lang, 'relLicensed'), pct: analytics.licensedPct, color: 'var(--accent-primary)' },
            { label: t(lang, 'relIdentifiedLang'), pct: analytics.identifiedLangPct, color: 'var(--accent-teal)' },
            { label: t(lang, 'relValidHomepage'), pct: analytics.validHomepagePct, color: 'var(--accent-amber)' },
            { label: t(lang, 'relMultiChannel'), pct: analytics.multiChannelPct, color: 'var(--accent-teal)' },
            { label: t(lang, 'relBeyondGithub'), pct: analytics.beyondGithubPct, color: 'var(--accent-primary)' },
            { label: t(lang, 'relActive365'), pct: analytics.active365Pct, color: 'var(--accent-green)' },
          ].map((item) => (
            <div
              key={item.label}
              className="rounded-2xl border p-3.5 space-y-2"
              style={{ backgroundColor: 'var(--bg-canvas)', borderColor: 'var(--border-default)' }}
            >
              <div className="text-lg font-bold font-mono-num" style={{ color: item.color }}>
                {item.pct.toFixed(1)}%
              </div>
              <div className="text-[11px] leading-snug" style={{ color: 'var(--text-secondary)' }}>
                {item.label}
              </div>
              <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--bg-surface-alt)' }}>
                <div
                  className="h-full rounded-full"
                  style={{ width: `${Math.min(100, Math.max(2, item.pct))}%`, backgroundColor: item.color }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
