import { fastHttpUrl, safeInstallCmd } from './safeUrl';
import type {
  CatalogMeta,
  PlatformMeta,
  RepoMetric,
  RepoRecord,
  SubcategoryMeta,
} from '../types/catalog';
import type { CatalogWorkerClient } from './loadCatalog';

export const ROW_BATCH_SIZE = 1000;

export interface LoadedCatalog {
  meta: CatalogMeta;
  repos: RepoRecord[];
  /** Lower-cased full_name -> record, built once at hydration (weekly digest jumps, deep links). */
  repoByNameLower: Map<string, RepoRecord>;
  descZhMap: Record<string, string>;
  platforms: PlatformMeta[];
  subcategories: (SubcategoryMeta & { domainId: string })[];
  domainIdByIdx: string[];
  domainIdxById: Record<string, number>;
  platformIdxById: Record<string, number>;
  subIdxById: Record<string, number>;
  sourceIdxById: Record<string, number>;
  /** Present when the full hydrated catalog stays resident in catalogWorker.ts. */
  workerClient?: CatalogWorkerClient;
}

export interface RawReposJson {
  v: number;
  fields: string[];
  topicsVocab?: string[];
  rows: any[][];
}

export interface InitialCatalogData {
  catalog: LoadedCatalog;
  isPartial: boolean;
}

export interface CatalogMetaTables {
  platforms: PlatformMeta[];
  subcategories: (SubcategoryMeta & { domainId: string })[];
  domainIdByIdx: string[];
  domainIdxById: Record<string, number>;
  platformIdxById: Record<string, number>;
  subIdxById: Record<string, number>;
  sourceIdxById: Record<string, number>;
}

export interface HydrationContext {
  tables: CatalogMetaTables;
  descZhMap: Record<string, string>;
  topicsVocab: string[] | null;
  langNames: string[];
  langNamesLower: string[];
  licNames: string[];
  licNamesLower: string[];
  subSearchStrings: string[];
  platformSearchStrings: string[];
  citationSourceMask: number;
  getDomainMetaLower: (mask: number, fallbackIdx: number) => string;
  getRegistrySourcesLower: (mask: number) => string;
}

const DEFAULT_GITHUB_PLATFORM: PlatformMeta = {
  id: 'github',
  name_zh: 'GitHub',
  name_en: 'GitHub',
  count: 0,
};

/**
 * These registries publish no star count. A number on one of their records was merged in from
 * bio.tools or OpenAlex, where it counts paper citations.
 */
const STARLESS_PLATFORMS = new Set(['cran-bioc', 'conda-pypi', 'sourceforge', 'maven', 'zenodo', 'spectro-dir', 'academic-web']);
const CITATION_SOURCES = ['biotools', 'openalex'];

// Generic GitHub discovery channels excluded from keyword searchMetaLower to avoid noisy hits
const GENERIC_SOURCES = new Set(['topic', 'readme', 'org', 'seed', 'awesome']);

/** Parse a 10-char YYYY-MM-DD date into a sortable YYYYMMDD integer (0 for empty/malformed). */
export function parseCreatedDateNum(s: string): number {
  if (s.length !== 10 || s.charCodeAt(4) !== 45 || s.charCodeAt(7) !== 45) return 0;
  const y0 = s.charCodeAt(0) - 48;
  const y1 = s.charCodeAt(1) - 48;
  const y2 = s.charCodeAt(2) - 48;
  const y3 = s.charCodeAt(3) - 48;
  const m0 = s.charCodeAt(5) - 48;
  const m1 = s.charCodeAt(6) - 48;
  const d0 = s.charCodeAt(8) - 48;
  const d1 = s.charCodeAt(9) - 48;
  if (
    (y0 | y1 | y2 | y3 | m0 | m1 | d0 | d1) < 0 ||
    y0 > 9 || y1 > 9 || y2 > 9 || y3 > 9 ||
    m0 > 9 || m1 > 9 || d0 > 9 || d1 > 9
  ) {
    return 0;
  }
  return ((y0 * 1000 + y1 * 100 + y2 * 10 + y3) * 100 + (m0 * 10 + m1)) * 100 + (d0 * 10 + d1);
}

export function prepareHydrationContext(
  meta: CatalogMeta,
  rowCount: number,
  descZhMap: Record<string, string> = {},
  topicsVocab?: string[] | null,
): HydrationContext {
  const domainIdByIdx = meta.domains.map((d) => d.id);
  const domainIdxById: Record<string, number> = {};
  const subcategories: (SubcategoryMeta & { domainId: string })[] = [];
  const subIdxById: Record<string, number> = {};

  meta.domains.forEach((d, idx) => {
    domainIdxById[d.id] = idx;
    for (const s of d.subcategories) {
      subIdxById[s.id] = subcategories.length;
      subcategories.push({ ...s, domainId: d.id });
    }
  });

  const platforms: PlatformMeta[] =
    Array.isArray(meta.platforms) && meta.platforms.length > 0
      ? meta.platforms
      : [{ ...DEFAULT_GITHUB_PLATFORM, count: meta.total_repos || rowCount }];

  const platformIdxById: Record<string, number> = {};
  platforms.forEach((p, idx) => {
    platformIdxById[p.id] = idx;
  });

  const sourceIdxById: Record<string, number> = {};
  meta.sources.forEach((s, idx) => {
    sourceIdxById[s] = idx;
  });

  const langNames = meta.languages.map((l) => l.name);
  const langNamesLower = langNames.map((l) => l.toLowerCase());
  const licNames = meta.licenses.map((l) => l.name);
  const licNamesLower = licNames.map((l) => l.toLowerCase());

  const domainSearchStrings = meta.domains.map((d) =>
    `${d.id} ${d.name_zh} ${d.name_en}`.toLowerCase()
  );
  const subSearchStrings = subcategories.map((s) =>
    `${s.id} ${s.name_zh} ${s.name_en}`.toLowerCase()
  );
  const platformSearchStrings = platforms.map((p) =>
    `${p.id} ${p.name_zh} ${p.name_en}`.toLowerCase()
  );

  // Pre-build mask -> lowercase metadata caches for ultra-fast hydration
  const domMetaCache = new Map<number, string>();
  const getDomainMetaLower = (mask: number, fallbackIdx: number): string => {
    const effectiveMask = mask !== 0 ? mask : 1 << fallbackIdx;
    const cached = domMetaCache.get(effectiveMask);
    if (cached !== undefined) return cached;
    const parts: string[] = [];
    for (let di = 0; di < domainSearchStrings.length; di++) {
      if ((effectiveMask & (1 << di)) !== 0) {
        parts.push(domainSearchStrings[di]);
      }
    }
    const joined = parts.join(' ');
    domMetaCache.set(effectiveMask, joined);
    return joined;
  };

  const registrySourceIndices: { bit: number; token: string }[] = [];
  for (let si = 0; si < meta.sources.length; si++) {
    const srcId = meta.sources[si].toLowerCase();
    if (!GENERIC_SOURCES.has(srcId)) {
      registrySourceIndices.push({ bit: 1 << si, token: srcId });
    }
  }
  let citationSourceMask = 0;
  for (const srcId of CITATION_SOURCES) {
    const si = meta.sources.indexOf(srcId);
    if (si >= 0) citationSourceMask |= 1 << si;
  }
  const srcMetaCache = new Map<number, string>();
  const getRegistrySourcesLower = (mask: number): string => {
    const cached = srcMetaCache.get(mask);
    if (cached !== undefined) return cached;
    const parts: string[] = [];
    for (let i = 0; i < registrySourceIndices.length; i++) {
      const entry = registrySourceIndices[i];
      if ((mask & entry.bit) !== 0) {
        parts.push(entry.token);
      }
    }
    const joined = parts.join(' ');
    srcMetaCache.set(mask, joined);
    return joined;
  };

  return {
    tables: {
      platforms,
      subcategories,
      domainIdByIdx,
      domainIdxById,
      platformIdxById,
      subIdxById,
      sourceIdxById,
    },
    descZhMap,
    topicsVocab: Array.isArray(topicsVocab) ? topicsVocab : null,
    langNames,
    langNamesLower,
    licNames,
    licNamesLower,
    subSearchStrings,
    platformSearchStrings,
    citationSourceMask,
    getDomainMetaLower,
    getRegistrySourcesLower,
  };
}

export function hydrateRow(ctx: HydrationContext, row: any[], idx: number): RepoRecord {
  const {
    tables: { platforms },
    descZhMap,
    langNames,
    langNamesLower,
    licNames,
    licNamesLower,
    subSearchStrings,
    platformSearchStrings,
    citationSourceMask,
    getDomainMetaLower,
    getRegistrySourcesLower,
  } = ctx;

  const fullName = String(row[0] || '');
  const desc = String(row[1] || '');
  const stars = Number(row[2] || 0);
  const forks = Number(row[3] || 0);
  const langIdx = Number(row[4] || 0);
  const licIdx = Number(row[5] || 0);
  const pushedDays = Number(row[6] ?? 9999);
  const createdDate = String(row[7] || '');
  const createdDateNum = parseCreatedDateNum(createdDate);
  const flags = Number(row[8] || 0);
  const primaryDomIdx = Number(row[9] || 0);
  const domMask = Number(row[10] || 0);
  const subIdxs = Array.isArray(row[11]) ? (row[11] as number[]) : [];
  const srcMask = Number(row[12] || 0);
  const rawTopics = row[13];
  const rawTopicsVocab = ctx.topicsVocab;
  let topics: string[];
  if (!Array.isArray(rawTopics) || rawTopics.length === 0) {
    topics = [];
  } else if (rawTopicsVocab) {
    const topicsVocabLen = rawTopicsVocab.length;
    topics = [];
    for (let ti = 0; ti < rawTopics.length; ti++) {
      const entry = rawTopics[ti];
      if (typeof entry === 'number') {
        if (Number.isInteger(entry) && entry >= 0 && entry < topicsVocabLen) {
          const term = rawTopicsVocab[entry];
          if (typeof term === 'string') topics.push(term);
        }
      } else if (typeof entry === 'string') {
        topics.push(entry);
      }
    }
  } else {
    topics = rawTopics as string[];
  }
  const rawHomepage = String(row[14] || '');
  const homepage = rawHomepage.trim();
  const releaseTag = String(row[15] || '');
  const starsDelta = Number(row[16] || 0);
  const quality = Number(row[17] || 0);

  // v2 multi-platform fields (backward-compatible with 18-column v1 rows)
  const rawPlatIdx = row.length > 18 ? Number(row[18] || 0) : 0;
  const platformIdx = rawPlatIdx >= 0 && rawPlatIdx < platforms.length ? rawPlatIdx : 0;
  const platformMeta = platforms[platformIdx] || DEFAULT_GITHUB_PLATFORM;
  const rawUrl = row.length > 19 ? String(row[19] || '') : '';
  const installCmd = row.length > 20 ? safeInstallCmd(String(row[20] || '')) : '';
  const url =
    (rawUrl ? fastHttpUrl(rawUrl) : '') ||
    (platformIdx === 0 ? `https://github.com/${fullName}` : fastHttpUrl(homepage));
  const isNonGithub = (flags & 32) !== 0 || platformIdx !== 0;
  const platformId = platformMeta.id;
  const metric: RepoMetric =
    platformId === 'journals' ||
    fullName.startsWith('biotools/') ||
    (STARLESS_PLATFORMS.has(platformId) && (srcMask & citationSourceMask) !== 0)
      ? 'citations'
      : platformId === 'huggingface'
        ? 'likes'
        : 'stars';

  const language = langNames[langIdx] || 'Other';
  const langLower = langNamesLower[langIdx] || 'other';
  const license = licIdx > 0 ? licNames[licIdx] || '' : '';
  const licenseLower = licIdx > 0 ? licNamesLower[licIdx] || '' : '';

  const domMeta = getDomainMetaLower(domMask, primaryDomIdx);
  const platMeta = platformSearchStrings[platformIdx] || '';
  const srcMeta = getRegistrySourcesLower(srcMask);
  let searchMetaLower = domMeta;
  if (subIdxs.length > 0) {
    let subMeta = '';
    for (let k = 0; k < subIdxs.length; k++) {
      const sStr = subSearchStrings[subIdxs[k]];
      if (sStr) subMeta = subMeta ? `${subMeta} ${sStr}` : sStr;
    }
    if (subMeta) {
      searchMetaLower = searchMetaLower ? `${searchMetaLower} ${subMeta}` : subMeta;
    }
  }
  if (platMeta) {
    searchMetaLower = searchMetaLower ? `${searchMetaLower} ${platMeta}` : platMeta;
  }
  if (srcMeta) {
    searchMetaLower = searchMetaLower ? `${searchMetaLower} ${srcMeta}` : srcMeta;
  }
  if (langLower) {
    searchMetaLower = searchMetaLower ? `${searchMetaLower} ${langLower}` : langLower;
  }
  const fullNameLower = fullName.toLowerCase();
  const descLower = desc.toLowerCase();
  const topicsLower = topics.join(' ').toLowerCase();
  const curatedZh = descZhMap[fullNameLower];
  if (curatedZh) {
    searchMetaLower = searchMetaLower ? `${searchMetaLower} ${curatedZh.toLowerCase()}` : curatedZh.toLowerCase();
  }
  const searchAllLower = `${fullNameLower} ${descLower} ${topicsLower} ${searchMetaLower}`;

  return {
    id: idx,
    fullName,
    fullNameLower,
    desc,
    descLower,
    stars,
    metric,
    forks,
    langIdx,
    language,
    langLower,
    licIdx,
    license,
    licenseLower,
    pushedDays,
    createdDate,
    createdDateNum,
    flags,
    isArchived: (flags & 1) !== 0,
    isNew: (flags & 2) !== 0,
    isNicheGem: (flags & 4) !== 0,
    isJoss: (flags & 8) !== 0,
    isAwesome: (flags & 16) !== 0,
    isNonGithub,
    primaryDomIdx,
    domMask,
    subIdxs,
    srcMask,
    topics,
    topicsLower,
    searchMetaLower,
    searchAllLower,
    homepage,
    releaseTag,
    starsDelta,
    quality,
    platformIdx,
    platformId,
    platformNameZh: platformMeta.name_zh,
    platformNameEn: platformMeta.name_en,
    url,
    installCmd,
  };
}

export function hydrateCatalog(
  meta: CatalogMeta,
  raw: RawReposJson,
  descZhMap: Record<string, string> = {},
): LoadedCatalog {
  const ctx = prepareHydrationContext(meta, raw.rows.length, descZhMap, raw.topicsVocab);
  const repos: RepoRecord[] = new Array(raw.rows.length);
  const repoByNameLower = new Map<string, RepoRecord>();

  for (let idx = 0; idx < raw.rows.length; idx++) {
    const r = hydrateRow(ctx, raw.rows[idx], idx);
    repos[idx] = r;
    repoByNameLower.set(r.fullNameLower, r);
  }

  return {
    meta,
    repos,
    repoByNameLower,
    descZhMap,
    ...ctx.tables,
  };
}

function yieldToEventLoop(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

export async function hydrateCatalogTimeSliced(
  meta: CatalogMeta,
  raw: RawReposJson,
  descZhMap: Record<string, string> = {},
  signal?: AbortSignal,
): Promise<LoadedCatalog> {
  const total = raw.rows.length;
  if (total <= ROW_BATCH_SIZE) {
    signal?.throwIfAborted();
    return hydrateCatalog(meta, raw, descZhMap);
  }

  const ctx = prepareHydrationContext(meta, total, descZhMap, raw.topicsVocab);
  const repos: RepoRecord[] = new Array(total);
  const repoByNameLower = new Map<string, RepoRecord>();

  for (let start = 0; start < total; start += ROW_BATCH_SIZE) {
    signal?.throwIfAborted();
    const end = Math.min(start + ROW_BATCH_SIZE, total);
    for (let idx = start; idx < end; idx++) {
      const r = hydrateRow(ctx, raw.rows[idx], idx);
      repos[idx] = r;
      repoByNameLower.set(r.fullNameLower, r);
    }
    if (end < total) {
      await yieldToEventLoop();
    }
  }

  return {
    meta,
    repos,
    repoByNameLower,
    descZhMap,
    ...ctx.tables,
  };
}
