import { fastHttpUrl, safeInstallCmd } from './safeUrl';
import type {
  CatalogMeta,
  PlatformMeta,
  RepoMetric,
  RepoRecord,
  SubcategoryMeta,
  WeeklyChangelog,
} from '../types/catalog';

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
  /** Lower-cased label tables a query is matched against once, instead of once per record */
  searchLabels: SearchLabels;
  /** Each record's own text (name, description, topics, curated Chinese) packed for native indexOf scans */
  searchText: SearchTextChunk[];
  /** Where record id's text sits: chunk searchText[textChunk[id]], slot textSlot[id] within it */
  textChunk: Int32Array;
  textSlot: Int32Array;
}

/** Records ids[k] joined by NUL; starts[k] is record k's offset in text. wide: holds chars above U+00FF. */
export interface SearchTextChunk {
  ids: Int32Array;
  starts: Int32Array;
  text: string;
  wide: boolean;
}

const SEARCH_CHUNK_SIZE = 1024;
const WIDE_CHAR_RE = /[^\u0000-\u00ff]/;
const TYPOGRAPHIC_RE = /[\u2010-\u2015\u2018\u2019\u201c\u201d\u2026\u2122]/g;
const TYPOGRAPHIC_ASCII: Record<string, string> = {
  '\u2018': "'",
  '\u2019': "'",
  '\u201c': '"',
  '\u201d': '"',
  '\u2026': '...',
  '\u2122': '',
};

/** Curly quotes and dashes would make a chunk two-byte in V8, which slows every indexOf over it. */
function asciiPunctuation(text: string): string {
  if (!WIDE_CHAR_RE.test(text)) return text;
  return text.replace(TYPOGRAPHIC_RE, (ch) => TYPOGRAPHIC_ASCII[ch] ?? '-');
}

function buildSearchChunks(recordText: string[]): {
  chunks: SearchTextChunk[];
  textChunk: Int32Array;
  textSlot: Int32Array;
} {
  const textChunk = new Int32Array(recordText.length);
  const textSlot = new Int32Array(recordText.length);
  const narrow: number[] = [];
  const wide: number[] = [];
  for (let i = 0; i < recordText.length; i++) {
    recordText[i] = asciiPunctuation(recordText[i]);
    (WIDE_CHAR_RE.test(recordText[i]) ? wide : narrow).push(i);
  }
  const chunks: SearchTextChunk[] = [];
  for (const [group, isWide] of [
    [narrow, false],
    [wide, true],
  ] as const) {
    for (let first = 0; first < group.length; first += SEARCH_CHUNK_SIZE) {
      const ids = Int32Array.from(group.slice(first, first + SEARCH_CHUNK_SIZE));
      const starts = new Int32Array(ids.length);
      const parts: string[] = new Array(ids.length);
      let offset = 0;
      for (let k = 0; k < ids.length; k++) {
        parts[k] = recordText[ids[k]];
        starts[k] = offset;
        textChunk[ids[k]] = chunks.length;
        textSlot[ids[k]] = k;
        offset += parts[k].length + 1;
      }
      chunks.push({ ids, starts, text: parts.join('\u0000'), wide: isWide });
    }
  }
  return { chunks, textChunk, textSlot };
}

export interface SearchLabels {
  domains: string[];
  subs: string[];
  platforms: string[];
  registrySources: { bit: number; token: string }[];
  langs: string[];
}

export interface RawReposJson {
  v: number;
  fields: string[];
  rows: any[][];
}

export interface InitialCatalogData {
  catalog: LoadedCatalog;
  changelog: WeeklyChangelog | null;
  isPartial: boolean;
}

const DEFAULT_GITHUB_PLATFORM: PlatformMeta = {
  id: 'github',
  name_zh: 'GitHub',
  name_en: 'GitHub',
  count: 0,
};

// Generic GitHub discovery channels excluded from keyword searchMetaLower to avoid noisy hits
/**
 * These registries publish no star count. A number on one of their records was merged in from
 * bio.tools or OpenAlex, where it counts paper citations.
 */
const STARLESS_PLATFORMS = new Set(['cran-bioc', 'conda-pypi', 'sourceforge', 'maven', 'zenodo', 'spectro-dir', 'academic-web']);
const CITATION_SOURCES = ['biotools', 'openalex'];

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

export function hydrateCatalog(
  meta: CatalogMeta,
  raw: RawReposJson,
  descZhMap: Record<string, string> = {}
): LoadedCatalog {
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
      : [{ ...DEFAULT_GITHUB_PLATFORM, count: meta.total_repos || raw.rows.length }];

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

  const recordText: string[] = new Array(raw.rows.length);
  const repos: RepoRecord[] = raw.rows.map((row, idx) => {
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
    const topics = Array.isArray(row[13]) ? (row[13] as string[]) : [];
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
    const curatedZhLower = curatedZh ? curatedZh.toLowerCase() : '';
    if (curatedZhLower) {
      searchMetaLower = searchMetaLower ? `${searchMetaLower} ${curatedZhLower}` : curatedZhLower;
    }
    recordText[idx] = curatedZhLower
      ? `${fullNameLower} ${descLower} ${topicsLower} ${curatedZhLower}`
      : `${fullNameLower} ${descLower} ${topicsLower}`;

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
  });

  const repoByNameLower = new Map<string, RepoRecord>();
  for (const r of repos) repoByNameLower.set(r.fullNameLower, r);

  // Records with CJK or other wide characters get their own chunks so the rest stays one-byte in V8
  const { chunks: searchText, textChunk, textSlot } = buildSearchChunks(recordText);

  return {
    meta,
    repos,
    repoByNameLower,
    descZhMap,
    platforms,
    subcategories,
    domainIdByIdx,
    domainIdxById,
    platformIdxById,
    subIdxById,
    sourceIdxById,
    searchLabels: {
      domains: domainSearchStrings,
      subs: subSearchStrings,
      platforms: platformSearchStrings,
      registrySources: registrySourceIndices,
      langs: langNamesLower,
    },
    searchText,
    textChunk,
    textSlot,
  };
}

async function fetchJsonWithRetry<T>(
  url: string,
  options?: { signal?: AbortSignal; optional?: boolean },
  retries = 2,
): Promise<T | null> {
  let lastError: unknown;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetch(url, { signal: options?.signal });
      if (!res.ok) {
        if (options?.optional && res.status >= 400 && res.status < 500) {
          return null;
        }
        throw new Error(`HTTP ${res.status} (${url})`);
      }
      return (await res.json()) as T;
    } catch (err) {
      if (options?.signal?.aborted) throw err;
      lastError = err;
      if (attempt < retries) {
        const delayMs = 250 * Math.pow(2, attempt);
        await new Promise((resolve) => setTimeout(resolve, delayMs));
      }
    }
  }
  if (options?.optional) return null;
  throw lastError instanceof Error ? lastError : new Error(String(lastError));
}

export async function fetchInitialCatalogData(signal?: AbortSignal): Promise<InitialCatalogData> {
  const [meta, rawTop, changelog, descZhMap] = await Promise.all([
    fetchJsonWithRetry<CatalogMeta>('./data/meta.json', { signal }),
    fetchJsonWithRetry<RawReposJson>('./data/repos_top.json', { signal, optional: true }),
    fetchJsonWithRetry<WeeklyChangelog>('./data/weekly_changelog.json', { signal, optional: true }),
    fetchJsonWithRetry<Record<string, string>>('./data/desc_zh.json', { signal, optional: true }),
  ]);

  if (!meta) {
    throw new Error('Failed to load catalog metadata');
  }

  const resolvedDescZh = descZhMap ?? {};
  if (rawTop && Array.isArray(rawTop.rows) && rawTop.rows.length > 0) {
    return {
      catalog: hydrateCatalog(meta, rawTop, resolvedDescZh),
      changelog,
      isPartial: true,
    };
  }

  const rawFull = await fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal });
  if (!rawFull) {
    throw new Error('Failed to load catalog metadata or repository rows');
  }

  return {
    catalog: hydrateCatalog(meta, rawFull, resolvedDescZh),
    changelog,
    isPartial: false,
  };
}

export async function fetchFullCatalogData(
  meta: CatalogMeta,
  descZhMap: Record<string, string> = {},
  signal?: AbortSignal,
): Promise<LoadedCatalog> {
  const rawRepos = await fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal });
  if (!rawRepos) {
    throw new Error('Failed to load full catalog repository rows');
  }
  return hydrateCatalog(meta, rawRepos, descZhMap);
}

export async function fetchCatalogData(signal?: AbortSignal): Promise<{
  catalog: LoadedCatalog;
  changelog: WeeklyChangelog | null;
}> {
  const [meta, rawRepos, changelog, descZhMap] = await Promise.all([
    fetchJsonWithRetry<CatalogMeta>('./data/meta.json', { signal }),
    fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal }),
    fetchJsonWithRetry<WeeklyChangelog>('./data/weekly_changelog.json', { signal, optional: true }),
    fetchJsonWithRetry<Record<string, string>>('./data/desc_zh.json', { signal, optional: true }),
  ]);

  if (!meta || !rawRepos) {
    throw new Error('Failed to load catalog metadata or repository rows');
  }

  return {
    catalog: hydrateCatalog(meta, rawRepos, descZhMap ?? {}),
    changelog,
  };
}
