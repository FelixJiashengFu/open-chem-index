import type { FilterState, RepoRecord, SortKey } from '../types/catalog';
import type { LoadedCatalog } from './loadCatalog';
import { safeHttpUrl } from './safeUrl';

const SYSTEMS_LANGS = new Set(['rust', 'julia', 'c++', 'c', 'zig', 'fortran']);

const SYNONYM_GROUPS: string[][] = [
  ['dft', '密度泛函', '密度泛函理论'],
  ['nmr', '核磁', '核磁共振'],
  ['mass spectrometry', '质谱', 'mzml'],
  ['molecular dynamics', '分子动力学'],
  ['mlip', 'interatomic potential', '机器学习势'],
  ['mof', 'metal-organic framework', '金属有机框架'],
  ['zeolite', '沸石', '分子筛'],
  ['xrd', 'powder diffraction', 'x射线衍射'],
  ['eis', 'impedance', '电化学阻抗谱'],
  ['cv', 'cyclic voltammetry', '循环伏安'],
  ['docking', '分子对接'],
  ['retrosynthesis', '逆合成'],
  ['catalysis', '催化'],
  ['battery', '锂电池', '电池'],
  ['eln', 'electronic lab notebook', '电子实验记录本'],
  ['polymer', '高分子', '聚合物'],
  ['raman', '拉曼'],
  ['xps', '光电子能谱'],
  ['xas', 'xanes', 'exafs'],
  ['calphad', '相图'],
  ['smiles', 'inchi', 'selfies'],
  ['alphafold', 'co-folding', '蛋白折叠'],
  ['admet', '药代动力学'],
  ['qsar', '构效关系'],
  ['force field', '力场'],
  ['thermodynamics', '热力学'],
  ['kinetics', '动力学'],
  ['chromatography', 'hplc', '色谱'],
  ['crystallography', '晶体学'],
  ['quantum computing', 'vqe', '量子计算'],
  ['electrocatalysis', 'fuel cell', '电催化', '燃料电池'],
  ['self-driving lab', '自动驾驶实验室', '自驱动实验室'],
  ['free energy', 'alchemical', '自由能'],
  ['protonation', 'pka'],
  ['rna', 'dna', '核酸'],
  ['glycan', '糖化学', '糖链'],
  ['solvation', '溶剂化'],
  ['phonon', '声子'],
  ['xtb', 'dftb', '紧束缚'],
  ['chemdraw', 'cdxml'],
];

const SYNONYM_MAP = new Map<string, string[]>();
for (const group of SYNONYM_GROUPS) {
  for (const term of group) {
    const existing = SYNONYM_MAP.get(term) || [];
    for (const peer of group) {
      if (peer !== term && !existing.includes(peer)) existing.push(peer);
    }
    SYNONYM_MAP.set(term, existing);
  }
}

interface ParsedQuery {
  termGroups: string[][];
  negTerms: string[];
  opLang: string;
  opLicense: string;
  opPlatform: string;
  opDomainBit: number;
  opDomainImpossible: boolean;
  starsMin: number;
  starsMax: number;
  excludeArchivedOp: boolean;
}

function parseSearchQuery(rawQ: string, catalog: LoadedCatalog): ParsedQuery {
  const parsed: ParsedQuery = {
    termGroups: [],
    negTerms: [],
    opLang: '',
    opLicense: '',
    opPlatform: '',
    opDomainBit: 0,
    opDomainImpossible: false,
    starsMin: -1,
    starsMax: Infinity,
    excludeArchivedOp: false,
  };
  const trimmed = rawQ.trim();
  if (!trimmed) return parsed;

  const tokens: string[] = [];
  const tokenRe = /"([^"]+)"|(\S+)/g;
  let m: RegExpExecArray | null;
  while ((m = tokenRe.exec(trimmed)) !== null) {
    const val = (m[1] ?? m[2] ?? '').trim().toLowerCase();
    if (val) tokens.push(val);
  }

  for (const tok of tokens) {
    if (tok === '-archived' || tok === 'is:unarchived') {
      parsed.excludeArchivedOp = true;
      continue;
    }
    const colonIdx = tok.indexOf(':');
    if (colonIdx > 0 && !tok.startsWith('-')) {
      const op = tok.slice(0, colonIdx);
      const val = tok.slice(colonIdx + 1);
      if (val) {
        if (op === 'lang' || op === 'language') {
          parsed.opLang = val === 'cpp' ? 'c++' : val === 'js' ? 'javascript' : val === 'ts' ? 'typescript' : val;
          continue;
        }
        if (op === 'license' || op === 'lic') {
          parsed.opLicense = val;
          continue;
        }
        if (op === 'platform' || op === 'plat') {
          parsed.opPlatform = val;
          continue;
        }
        if (op === 'domain' || op === 'dom') {
          let domIdx = catalog.domainIdxById[val];
          if (domIdx === undefined) {
            const found = catalog.meta.domains.find(
              (d) => d.id.includes(val) || d.name_en.toLowerCase().includes(val) || d.name_zh.toLowerCase().includes(val),
            );
            if (found) domIdx = catalog.domainIdxById[found.id];
          }
          if (domIdx !== undefined) {
            parsed.opDomainBit = 1 << domIdx;
          } else {
            parsed.opDomainImpossible = true;
          }
          continue;
        }
        if (op === 'stars' || op === 'star') {
          const sm = /^(>=|<=|>|<)?(\d+)$/.exec(val);
          if (sm) {
            const cmp = sm[1] || '>=';
            const n = Number(sm[2]);
            if (cmp === '>') parsed.starsMin = Math.max(parsed.starsMin, n + 1);
            else if (cmp === '>=') parsed.starsMin = Math.max(parsed.starsMin, n);
            else if (cmp === '<') parsed.starsMax = Math.min(parsed.starsMax, n - 1);
            else if (cmp === '<=') parsed.starsMax = Math.min(parsed.starsMax, n);
            continue;
          }
        }
      }
    }

    if (tok.startsWith('-') && tok.length > 1) {
      parsed.negTerms.push(tok.slice(1));
      continue;
    }

    const syns = SYNONYM_MAP.get(tok);
    parsed.termGroups.push(syns ? [tok, ...syns] : [tok]);
  }

  return parsed;
}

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

const SORT_CACHE_THRESHOLD = 1024;
type CachedSortKey = Exclude<SortKey, 'quality'>;
const sortOrderCache = new WeakMap<LoadedCatalog, Partial<Record<CachedSortKey, Int32Array>>>();
let sortMaskScratch = new Uint8Array(0);
function getSortMaskBuffer(len: number): Uint8Array {
  if (sortMaskScratch.length < len) sortMaskScratch = new Uint8Array(len);
  return sortMaskScratch;
}

function compareRecords(a: RepoRecord, b: RepoRecord, sort: CachedSortKey): number {
  if (sort === 'stars') {
    // Stars and citations are different units: rank repository stars/likes first, papers by citations after.
    const sa = a.metric === 'citations' ? -1 : a.stars;
    const sb = b.metric === 'citations' ? -1 : b.stars;
    return sb - sa || b.quality - a.quality;
  }
  if (sort === 'citations') {
    const ca = a.metric === 'citations' ? a.stars : -1;
    const cb = b.metric === 'citations' ? b.stars : -1;
    return cb - ca || b.quality - a.quality;
  }
  if (sort === 'pushed') {
    return a.pushedDays - b.pushedDays || b.stars - a.stars;
  }
  if (sort === 'rising') {
    return b.starsDelta - a.starsDelta || a.pushedDays - b.pushedDays || b.stars - a.stars;
  }
  if (sort === 'created') {
    return b.createdDateNum - a.createdDateNum || b.stars - a.stars;
  }
  if (sort === 'name') {
    // Plain code-unit order: localeCompare costs ~100+ ms on large catalogs
    return a.fullNameLower < b.fullNameLower ? -1 : a.fullNameLower > b.fullNameLower ? 1 : 0;
  }
  return 0;
}

function getSortedOrder(catalog: LoadedCatalog, sort: CachedSortKey): Int32Array {
  let byMode = sortOrderCache.get(catalog);
  const cached = byMode?.[sort];
  if (cached) return cached;
  const list = catalog.repos;
  const order = new Int32Array(list.length);
  for (let i = 0; i < list.length; i++) order[i] = i;
  order.sort((a, b) => compareRecords(list[a], list[b], sort) || a - b);
  if (!byMode) {
    byMode = {};
    sortOrderCache.set(catalog, byMode);
  }
  byMode[sort] = order;
  return order;
}

function sortWithCachedOrder(catalog: LoadedCatalog, out: RepoRecord[], sort: CachedSortKey): RepoRecord[] {
  const list = catalog.repos;
  const order = getSortedOrder(catalog, sort);
  if (out.length === list.length) {
    for (let i = 0; i < order.length; i++) out[i] = list[order[i]];
    return out;
  }
  const mask = getSortMaskBuffer(list.length);
  mask.fill(0, 0, list.length);
  for (let i = 0; i < out.length; i++) mask[out[i].id] = 1;
  for (let i = 0, k = 0; i < order.length; i++) {
    const id = order[i];
    if (mask[id]) out[k++] = list[id];
  }
  return out;
}

export function filterAndSortRepos(catalog: LoadedCatalog, filters: FilterState): RepoRecord[] {
  const pq = parseSearchQuery(filters.q, catalog);
  if (pq.opDomainImpossible) return [];

  const domIdx = filters.domain ? catalog.domainIdxById[filters.domain] : undefined;
  const domBit = domIdx !== undefined ? 1 << domIdx : 0;

  const subIdx = filters.sub ? catalog.subIdxById[filters.sub] : undefined;

  let platIdx: number | undefined;
  if (filters.platform) {
    platIdx = catalog.platformIdxById[filters.platform];
    if (platIdx === undefined) return [];
  }

  let opPlatIdx: number | undefined;
  if (pq.opPlatform) {
    opPlatIdx = catalog.platformIdxById[pq.opPlatform];
    if (opPlatIdx === undefined) {
      const matchedPlat = catalog.platforms.find((p) => p.id.includes(pq.opPlatform));
      if (matchedPlat) opPlatIdx = catalog.platformIdxById[matchedPlat.id];
      else return [];
    }
  }

  const srcIdx = filters.source ? catalog.sourceIdxById[filters.source] : undefined;
  const srcBit = srcIdx !== undefined ? 1 << srcIdx : 0;

  const langFilter = filters.lang ? filters.lang.toLowerCase() : '';
  const licFilter = filters.license ? filters.license.toLowerCase() : '';

  const out: RepoRecord[] = [];
  const list = catalog.repos;
  const termGroupCount = pq.termGroups.length;
  const negCount = pq.negTerms.length;
  const hasStarOp = pq.starsMin >= 0 || pq.starsMax < Infinity;

  for (let i = 0; i < list.length; i++) {
    const r = list[i];

    if ((filters.hideArchived || pq.excludeArchivedOp) && r.isArchived) continue;
    if (domBit && (r.domMask & domBit) === 0) continue;
    if (pq.opDomainBit && (r.domMask & pq.opDomainBit) === 0) continue;
    if (subIdx !== undefined && !r.subIdxs.includes(subIdx)) continue;
    if (platIdx !== undefined && r.platformIdx !== platIdx) continue;
    if (opPlatIdx !== undefined && r.platformIdx !== opPlatIdx) continue;
    if (srcBit && (r.srcMask & srcBit) === 0) continue;
    if (langFilter && r.langLower !== langFilter) continue;
    if (pq.opLang && (pq.opLang.length < 3 ? r.langLower !== pq.opLang : !r.langLower.includes(pq.opLang))) continue;
    if (licFilter && r.licenseLower !== licFilter) continue;
    if (pq.opLicense && r.licenseLower !== pq.opLicense && !r.licenseLower.includes(pq.opLicense)) continue;
    // `stars` holds citations for papers: star filters only apply to repository stars / likes.
    const sv = r.metric === 'citations' ? -1 : r.stars;
    if (hasStarOp && (sv < 0 || sv < pq.starsMin || sv > pq.starsMax)) continue;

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
        if (sv < 500) continue;
        break;
      case '100-499':
        if (sv < 100 || sv > 499) continue;
        break;
      case '20-99':
        if (sv < 20 || sv > 99) continue;
        break;
      case '1-19':
        if (sv < 1 || sv > 19) continue;
        break;
    }

    // Freshness
    if (filters.freshness === '30d' && r.pushedDays > 30) continue;
    if (filters.freshness === '180d' && r.pushedDays > 180) continue;
    if (filters.freshness === '365d' && r.pushedDays > 365) continue;

    if (negCount > 0) {
      let hitNeg = false;
      for (let n = 0; n < negCount; n++) {
        const neg = pq.negTerms[n];
        if (
          r.fullNameLower.includes(neg) ||
          r.descLower.includes(neg) ||
          r.topicsLower.includes(neg)
        ) {
          hitNeg = true;
          break;
        }
      }
      if (hitNeg) continue;
    }

    // Multi-term keyword + bilingual synonym match across pre-joined searchAllLower haystack
    if (termGroupCount > 0) {
      const hay = r.searchAllLower;
      let matchedAll = true;
      for (let g = 0; g < termGroupCount; g++) {
        const variants = pq.termGroups[g];
        let matchedGroup = false;
        for (let v = 0; v < variants.length; v++) {
          if (hay.includes(variants[v])) {
            matchedGroup = true;
            break;
          }
        }
        if (!matchedGroup) {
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
    if (termGroupCount === 0) {
      // Already pre-sorted by quality desc
      return out;
    }
    // Precompute relevance boost once per match (O(M)) for instant sorting on 20k+ catalogs
    const primaryTerms = pq.termGroups.map((g) => g[0]);
    const qJoined = primaryTerms.join(' ');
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
      for (let t = 0; t < termGroupCount; t++) {
        const primary = pq.termGroups[t][0];
        if (r.fullNameLower.includes(primary)) {
          nameHits++;
        } else if (!r.descLower.includes(primary) && !r.topicsLower.includes(primary) && !r.langLower.includes(primary)) {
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
  } else {
    const sort = filters.sort;
    if (out.length > SORT_CACHE_THRESHOLD) {
      return sortWithCachedOrder(catalog, out, sort);
    }
    out.sort((a, b) => compareRecords(a, b, sort));
  }

  return out;
}

// Build posting lists lazily. Most users never open the related-repos drawer, and a
// preview catalog must not contribute candidates to the full catalog.
interface RelatedIndex {
  domains: number[][];
  subs: number[][];
}
const relatedIndexes = new WeakMap<LoadedCatalog, RelatedIndex>();

function getRelatedIndex(catalog: LoadedCatalog): RelatedIndex {
  const cached = relatedIndexes.get(catalog);
  if (cached) return cached;
  const domains: number[][] = [];
  const subs: number[][] = [];
  for (let idx = 0; idx < catalog.repos.length; idx++) {
    const r = catalog.repos[idx];
    (domains[r.primaryDomIdx] ??= []).push(idx);
    for (const sub of r.subIdxs) {
      (subs[sub] ??= []).push(idx);
    }
  }
  const index = { domains, subs };
  relatedIndexes.set(catalog, index);
  return index;
}

export function findSimilarRepos(catalog: LoadedCatalog, target: RepoRecord, limit = 6): RepoRecord[] {
  if (!Number.isFinite(limit) || limit < 1) return [];
  limit = Math.floor(limit);

  const repos = catalog.repos;
  const { domains, subs } = getRelatedIndex(catalog);
  const overlap = new Uint8Array(repos.length);
  const subCandidates: number[] = [];

  for (const sub of new Set(target.subIdxs)) {
    const bucket = subs[sub];
    if (!bucket) continue;
    for (let i = 0; i < bucket.length; i++) {
      const idx = bucket[i];
      if (overlap[idx]++ === 0) subCandidates.push(idx);
    }
  }

  const top: { repo: RepoRecord; sim: number; idx: number }[] = [];
  const insertTop = (repo: RepoRecord, sim: number, idx: number) => {
    if (top.length === limit) {
      const tail = top[limit - 1];
      if (sim < tail.sim || (sim === tail.sim && idx >= tail.idx)) return;
    }
    let at = top.length;
    while (at > 0 && (sim > top[at - 1].sim || (sim === top[at - 1].sim && idx < top[at - 1].idx))) {
      at--;
    }
    if (at >= limit) return;
    top.splice(at, 0, { repo, sim, idx });
    if (top.length > limit) top.pop();
  };

  for (let i = 0; i < subCandidates.length; i++) {
    const idx = subCandidates[i];
    const r = repos[idx];
    if (r.id === target.id) continue;
    const baseSim = (r.primaryDomIdx === target.primaryDomIdx ? 3 : 0) + overlap[idx] * 4;
    if (top.length === limit && baseSim * 10 + 10 < top[limit - 1].sim) continue;
    const score = baseSim * 10 + Math.min(10, Math.log10(r.stars + 1) * 2);
    insertTop(r, score, idx);
  }

  // Maximum possible domain-only score is 3 * 10 + 10 = 40.
  if (top.length < limit || top[limit - 1].sim <= 40) {
    const domBucket = domains[target.primaryDomIdx];
    if (domBucket) {
      for (let i = 0; i < domBucket.length; i++) {
        const idx = domBucket[i];
        if (overlap[idx] !== 0) continue;
        const r = repos[idx];
        if (r.id === target.id) continue;
        const score = 30 + Math.min(10, Math.log10(r.stars + 1) * 2);
        insertTop(r, score, idx);
      }
    }
  }

  return top.map((x) => x.repo);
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
        esc(safeHttpUrl(r.url)),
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
