import type { FilterState, RepoRecord } from '../types/catalog';
import type { LoadedCatalog } from './loadCatalog';

const SYSTEMS_LANGS = new Set(['rust', 'julia', 'c++', 'c', 'zig', 'fortran']);

export const DEFAULT_FILTERS: FilterState = {
  q: '',
  domain: '',
  sub: '',
  platform: '',
  preset: 'all',
  lang: '',
  stars: 'all',
  freshness: 'all',
  hideArchived: true,
  source: '',
  license: '',
  sort: 'quality',
  viewMode: 'list',
  page: 1,
  pageSize: 30,
};

export function filterAndSortRepos(catalog: LoadedCatalog, filters: FilterState): RepoRecord[] {
  const terms = filters.q
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean);

  const domIdx = filters.domain ? catalog.domainIdxById[filters.domain] : undefined;
  const domBit = domIdx !== undefined ? 1 << domIdx : 0;

  const subIdx = filters.sub ? catalog.subIdxById[filters.sub] : undefined;

  let platIdx: number | undefined;
  if (filters.platform) {
    platIdx = catalog.platformIdxById[filters.platform];
    if (platIdx === undefined) return [];
  }

  const srcIdx = filters.source ? catalog.sourceIdxById[filters.source] : undefined;
  const srcBit = srcIdx !== undefined ? 1 << srcIdx : 0;

  const langFilter = filters.lang ? filters.lang.toLowerCase() : '';
  const licFilter = filters.license ? filters.license.toLowerCase() : '';

  const out: RepoRecord[] = [];
  const list = catalog.repos;
  const termCount = terms.length;

  for (let i = 0; i < list.length; i++) {
    const r = list[i];

    if (filters.hideArchived && r.isArchived) continue;
    if (domBit && (r.domMask & domBit) === 0) continue;
    if (subIdx !== undefined && !r.subIdxs.includes(subIdx)) continue;
    if (platIdx !== undefined && r.platformIdx !== platIdx) continue;
    if (srcBit && (r.srcMask & srcBit) === 0) continue;
    if (langFilter && r.langLower !== langFilter) continue;
    if (licFilter && r.licenseLower !== licFilter) continue;

    // Quick preset
    switch (filters.preset) {
      case 'beyond-github':
        if (!r.isNonGithub) continue;
        break;
      case 'niche':
        if (!r.isNicheGem) continue;
        break;
      case 'new':
        if (!r.isNew) continue;
        break;
      case 'active90':
        if (r.pushedDays > 90 || r.isArchived) continue;
        break;
      case 'joss':
        if (!r.isJoss) continue;
        break;
      case 'systems':
        if (!SYSTEMS_LANGS.has(r.langLower)) continue;
        break;
      case 'awesome':
        if (!r.isAwesome) continue;
        break;
    }

    // Star buckets
    switch (filters.stars) {
      case '500+':
        if (r.stars < 500) continue;
        break;
      case '100-499':
        if (r.stars < 100 || r.stars > 499) continue;
        break;
      case '20-99':
        if (r.stars < 20 || r.stars > 99) continue;
        break;
      case '1-19':
        if (r.stars < 1 || r.stars > 19) continue;
        break;
    }

    // Freshness
    if (filters.freshness === '30d' && r.pushedDays > 30) continue;
    if (filters.freshness === '180d' && r.pushedDays > 180) continue;
    if (filters.freshness === '365d' && r.pushedDays > 365) continue;

    // Multi-term keyword match across fullName, desc, topics, and bilingual domain/sub/lang metadata
    if (termCount > 0) {
      let matchedAll = true;
      for (let t = 0; t < termCount; t++) {
        const term = terms[t];
        if (
          !r.fullNameLower.includes(term) &&
          !r.descLower.includes(term) &&
          !r.topicsLower.includes(term) &&
          !r.searchMetaLower.includes(term)
        ) {
          matchedAll = false;
          break;
        }
      }
      if (!matchedAll) continue;
    }

    out.push(r);
  }

  // Sort
  if (filters.sort === 'quality') {
    if (termCount === 0) {
      // Already pre-sorted by quality desc
      return out;
    }
    // Precompute relevance boost once per match (O(M)) for instant sorting on 20k+ catalogs
    const qJoined = terms.join(' ');
    const slashQ = `/${qJoined}`;
    const boost = new Uint8Array(list.length);
    for (let i = 0; i < out.length; i++) {
      const r = out[i];
      let b = 0;
      if (r.fullNameLower === qJoined || r.fullNameLower.endsWith(slashQ)) {
        b += 60;
      } else if (r.fullNameLower.includes(qJoined)) {
        b += 40;
      }
      let nameHits = 0;
      let directAll = true;
      for (let t = 0; t < termCount; t++) {
        const term = terms[t];
        const inName = r.fullNameLower.includes(term);
        if (inName) nameHits++;
        if (
          !inName &&
          !r.descLower.includes(term) &&
          !r.topicsLower.includes(term) &&
          !r.langLower.includes(term)
        ) {
          directAll = false;
        }
      }
      b += nameHits > 3 ? 30 : nameHits * 10;
      if (directAll) b += 15;
      if (r.id >= 0 && r.id < boost.length) {
        boost[r.id] = b;
      }
    }
    out.sort((a, b) => {
      const diff = boost[b.id] - boost[a.id];
      if (diff !== 0) return diff;
      return b.quality - a.quality || b.stars - a.stars;
    });
  } else if (filters.sort === 'stars') {
    out.sort((a, b) => b.stars - a.stars || b.quality - a.quality);
  } else if (filters.sort === 'pushed') {
    out.sort((a, b) => a.pushedDays - b.pushedDays || b.stars - a.stars);
  } else if (filters.sort === 'rising') {
    out.sort((a, b) => b.starsDelta - a.starsDelta || a.pushedDays - b.pushedDays || b.stars - a.stars);
  } else if (filters.sort === 'created') {
    out.sort((a, b) => b.createdDate.localeCompare(a.createdDate) || b.stars - a.stars);
  } else if (filters.sort === 'name') {
    out.sort((a, b) => a.fullNameLower.localeCompare(b.fullNameLower));
  }

  return out;
}

export function findSimilarRepos(catalog: LoadedCatalog, target: RepoRecord, limit = 6): RepoRecord[] {
  const targetSubSet = new Set(target.subIdxs);
  const scored: { repo: RepoRecord; sim: number }[] = [];

  for (const r of catalog.repos) {
    if (r.id === target.id) continue;
    let sim = 0;
    if (r.primaryDomIdx === target.primaryDomIdx) sim += 3;
    for (const s of r.subIdxs) {
      if (targetSubSet.has(s)) sim += 4;
    }
    if (sim > 0) {
      scored.push({ repo: r, sim: sim * 10 + Math.min(10, Math.log10(r.stars + 1) * 2) });
    }
  }

  scored.sort((a, b) => b.sim - a.sim);
  return scored.slice(0, limit).map((x) => x.repo);
}

/**
 * CSV for spreadsheets. Descriptions and names are crawled third-party text, so a cell that starts
 * with = + - @ (or a tab/CR) is prefixed with ' to stop Excel/Sheets from running it as a formula.
 * A UTF-8 BOM makes Excel read Chinese and other non-ASCII text correctly.
 */
export function exportReposAsCsv(catalog: LoadedCatalog, repos: RepoRecord[]): string {
  const esc = (raw: string) => {
    const v = /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw;
    return `"${v.replace(/"/g, '""')}"`;
  };
  const lines = [
    'full_name,platform,url,stars,forks,language,license,primary_domain,release_tag,install_cmd,pushed_days_ago,description',
  ];
  for (const r of repos) {
    const dom = catalog.domainIdByIdx[r.primaryDomIdx] || '';
    lines.push(
      [
        esc(r.fullName),
        esc(r.platformId),
        esc(r.url),
        r.stars,
        r.forks,
        esc(r.language),
        esc(r.license),
        esc(dom),
        esc(r.releaseTag),
        esc(r.installCmd),
        r.pushedDays,
        esc(r.desc),
      ].join(',')
    );
  }
  return '\uFEFF' + lines.join('\r\n');
}
