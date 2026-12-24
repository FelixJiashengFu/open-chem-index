import type { CSSProperties } from 'react';
import { GitFork, Heart, Quote, Star } from 'lucide-react';
import { t } from '../i18n/translations';
import type { Lang } from '../types/catalog';

export type RepoMetric = 'stars' | 'citations' | 'likes';
export type MetricKind = RepoMetric | 'forks';

/** Localised title label for a record's popularity or fork counter. */
export function metricLabel(metric: MetricKind, lang: Lang): string {
  if (metric === 'citations') return lang === 'zh' ? '被引' : 'Citations';
  if (metric === 'likes') return lang === 'zh' ? '点赞' : 'Likes';
  if (metric === 'forks') return t(lang, 'forksLabel');
  return t(lang, 'starsLabel');
}

/** Localised accessible unit label announced alongside a numeric metric value. */
export function metricUnitLabel(metric: MetricKind, lang: Lang, count?: number): string {
  const singular = count === 1;
  if (metric === 'citations') return lang === 'zh' ? '被引' : singular ? 'citation' : 'citations';
  if (metric === 'likes') return lang === 'zh' ? '点赞' : singular ? 'like' : 'likes';
  if (metric === 'forks') return lang === 'zh' ? '复刻' : singular ? 'fork' : 'forks';
  return lang === 'zh' ? '星标' : singular ? 'star' : 'stars';
}

/** Localised accessible suffix for weekly metric deltas. */
export function weeklyDeltaLabel(metric: MetricKind, lang: Lang, delta?: number): string {
  const unit = metricUnitLabel(metric, lang, delta);
  return lang === 'zh' ? `本周新增${unit}` : `${unit} this week`;
}

export function MetricIcon({ metric, className }: { metric: MetricKind; className?: string }) {
  if (metric === 'citations') {
    return <Quote className={className} style={{ color: 'var(--accent-teal)' }} aria-hidden="true" />;
  }
  if (metric === 'likes') {
    return <Heart className={className} style={{ color: 'var(--accent-rose, #e0607e)' }} aria-hidden="true" />;
  }
  if (metric === 'forks') {
    return <GitFork className={className} aria-hidden="true" />;
  }
  return <Star className={className} style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />;
}

/** Plain-text prefix used in compact lists ("★ 1,234", "❝ 1,234", "♥ 1,234"). */
export function metricGlyph(metric: MetricKind): string {
  if (metric === 'citations') return '❝';
  if (metric === 'likes') return '♥';
  if (metric === 'forks') return '⑂';
  return '★';
}

export interface MetricCounterProps {
  metric: MetricKind;
  value: number;
  lang: Lang;
  display?: 'icon' | 'glyph';
  delta?: number;
  iconClassName?: string;
  className?: string;
  deltaClassName?: string;
  style?: CSSProperties;
  title?: string;
  showTitle?: boolean;
}

/**
 * Accessible metric counter that hides decorative icons/glyphs from assistive
 * technology and pairs each formatted count (and optional weekly delta) with
 * localised visually hidden unit text.
 */
export function MetricCounter({
  metric,
  value,
  lang,
  display = 'icon',
  delta,
  iconClassName = 'w-3 h-3',
  className,
  deltaClassName,
  style,
  title,
  showTitle = false,
}: MetricCounterProps) {
  const formattedValue = value.toLocaleString();
  const unitText = metricUnitLabel(metric, lang, value);
  const resolvedTitle = title ?? (showTitle ? metricLabel(metric, lang) : undefined);
  const hasDelta = typeof delta === 'number' && delta > 0;
  const deltaNode = hasDelta ? (
    <span className={deltaClassName} style={{ color: 'var(--accent-teal)' }}>
      +{delta.toLocaleString()}
      <span className="sr-only"> {weeklyDeltaLabel(metric, lang, delta)}</span>
    </span>
  ) : null;

  if (display === 'glyph') {
    const countNode = (
      <span title={resolvedTitle} className={className} style={style}>
        <span aria-hidden="true">{metricGlyph(metric)}</span>{' '}
        {formattedValue}
        <span className="sr-only"> {unitText}</span>
      </span>
    );
    if (!deltaNode) return countNode;
    return (
      <>
        {countNode}
        {deltaNode}
      </>
    );
  }

  const baseClass = className ? `inline-flex items-center gap-1 ${className}` : 'inline-flex items-center gap-1';

  if (deltaNode) {
    return (
      <span className={baseClass} style={style}>
        <span title={resolvedTitle} className="inline-flex items-center gap-1">
          <MetricIcon metric={metric} className={iconClassName} />
          <span>
            {formattedValue}
            <span className="sr-only"> {unitText}</span>
          </span>
        </span>
        {deltaNode}
      </span>
    );
  }

  return (
    <span title={resolvedTitle} className={baseClass} style={style}>
      <MetricIcon metric={metric} className={iconClassName} />
      <span>
        {formattedValue}
        <span className="sr-only"> {unitText}</span>
      </span>
    </span>
  );
}
