import type { CatalogMeta, InsightsAnalytics, RepoRecord } from '../types/catalog';
import { fastHttpUrl } from './safeUrl';

const analyticsCache = new WeakMap<RepoRecord[], InsightsAnalytics>();

function isFiniteNumber(v: unknown): v is number {
  return typeof v === 'number' && Number.isFinite(v);
}

export function isValidInsightsAnalytics(value: unknown): value is InsightsAnalytics {
  if (!value || typeof value !== 'object') return false;
  const obj = value as Record<string, unknown>;
  if (
    !isFiniteNumber(obj.gini) ||
    !isFiniteNumber(obj.top1Share) ||
    !isFiniteNumber(obj.nichePct) ||
    !isFiniteNumber(obj.maxBin) ||
    !isFiniteNumber(obj.meanQ) ||
    !isFiniteNumber(obj.medianQ) ||
    !isFiniteNumber(obj.licensedPct) ||
    !isFiniteNumber(obj.identifiedLangPct) ||
    !isFiniteNumber(obj.validHomepagePct) ||
    !isFiniteNumber(obj.multiChannelPct) ||
    !isFiniteNumber(obj.beyondGithubPct) ||
    !isFiniteNumber(obj.active365Pct)
  ) {
    return false;
  }
  const bins = obj.bins;
  if (!Array.isArray(bins) || bins.length !== 10) return false;
  for (let i = 0; i < 10; i++) {
    if (!isFiniteNumber(bins[i])) return false;
  }
  const pts = obj.lorenzPts;
  if (!Array.isArray(pts) || pts.length < 2) return false;
  for (let i = 0; i < pts.length; i++) {
    const pt = pts[i];
    if (!Array.isArray(pt) || pt.length !== 2 || !isFiniteNumber(pt[0]) || !isFiniteNumber(pt[1])) {
      return false;
    }
  }
  return true;
}

export function computeInsightsAnalytics(repos: RepoRecord[]): InsightsAnalytics {
  const cached = analyticsCache.get(repos);
  if (cached) return cached;

  const n = repos.length;
  const ghStarsBuf = new Int32Array(n);
  let nGh = 0;

  const bins = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  let qSum = 0;
  let isQualityDesc = true;
  let prevQ = Infinity;

  let licensedCount = 0;
  let identifiedLangCount = 0;
  let validHomepageCount = 0;
  let multiChannelCount = 0;
  let beyondGithubCount = 0;
  let active365Count = 0;

  for (let i = 0; i < n; i++) {
    const r = repos[i];
    if (!r.isNonGithub) {
      ghStarsBuf[nGh++] = r.stars;
    } else {
      beyondGithubCount++;
    }

    const q = r.quality;
    qSum += q;
    if (q > prevQ) isQualityDesc = false;
    prevQ = q;
    const b = q <= 0 ? 0 : q >= 90 ? 9 : (q / 10) | 0;
    bins[b]++;

    if (r.license && r.license !== 'Unspecified') licensedCount++;
    if (r.language && r.language !== 'Other') identifiedLangCount++;
    if (fastHttpUrl(r.homepage)) validHomepageCount++;
    const m = r.srcMask;
    if (m !== 0 && (m & (m - 1)) !== 0) multiChannelCount++;
    if (r.pushedDays <= 365) active365Count++;
  }

  const ghStars = ghStarsBuf.subarray(0, nGh);
  ghStars.sort();

  let totalStars = 0;
  let weightedSum = 0;
  let nicheCount = 0;
  for (let i = 0; i < nGh; i++) {
    const s = ghStars[i];
    totalStars += s;
    weightedSum += (2 * (i + 1) - nGh - 1) * s;
    if (s < 60) nicheCount++;
  }

  const gini = nGh > 0 && totalStars > 0 ? weightedSum / (nGh * totalStars) : 0;
  const top1Count = Math.max(1, Math.floor(nGh * 0.01));
  let top1Stars = 0;
  for (let i = Math.max(0, nGh - top1Count); i < nGh; i++) {
    top1Stars += ghStars[i];
  }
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

  const meanQ = n > 0 ? qSum / n : 0;
  let medianQ = 0;
  if (n > 0) {
    const ascMid = Math.floor(n / 2);
    if (isQualityDesc) {
      medianQ = repos[n - 1 - ascMid].quality;
    } else {
      const qArr = new Float64Array(n);
      for (let i = 0; i < n; i++) qArr[i] = repos[i].quality;
      qArr.sort();
      medianQ = qArr[ascMid];
    }
  }

  let maxBin = 1;
  for (let i = 0; i < 10; i++) {
    if (bins[i] > maxBin) maxBin = bins[i];
  }

  const denom = Math.max(1, n);
  const result: InsightsAnalytics = {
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

  analyticsCache.set(repos, result);
  return result;
}

export function resolveInsightsAnalytics(meta: CatalogMeta, repos: RepoRecord[]): InsightsAnalytics {
  if (isValidInsightsAnalytics(meta.insights)) {
    return meta.insights;
  }
  return computeInsightsAnalytics(repos);
}
