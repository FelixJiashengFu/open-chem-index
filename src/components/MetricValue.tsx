import { Heart, Quote, Star } from 'lucide-react';
import { t } from '../i18n/translations';
import type { Lang, RepoMetric } from '../types/catalog';

/** Localised name of a record's popularity number: GitHub-style stars, paper citations, or Hub likes. */
export function metricLabel(metric: RepoMetric, lang: Lang): string {
  if (metric === 'citations') return lang === 'zh' ? '被引' : 'Citations';
  if (metric === 'likes') return lang === 'zh' ? '点赞' : 'Likes';
  return t(lang, 'starsLabel');
}

export function MetricIcon({ metric, className }: { metric: RepoMetric; className?: string }) {
  if (metric === 'citations') {
    return <Quote className={className} style={{ color: 'var(--accent-teal)' }} aria-hidden="true" />;
  }
  if (metric === 'likes') {
    return <Heart className={className} style={{ color: 'var(--accent-rose, #e0607e)' }} aria-hidden="true" />;
  }
  return <Star className={className} style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />;
}

/** Plain-text prefix used in compact lists ("★ 1,234", "❝ 1,234", "♥ 1,234"). */
export function metricGlyph(metric: RepoMetric): string {
  if (metric === 'citations') return '❝';
  if (metric === 'likes') return '♥';
  return '★';
}
