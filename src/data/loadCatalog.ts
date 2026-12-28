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
}

export interface RawReposJson {
  v: number;
  fields: string[];
  rows: any[][];
}

export interface InitialCatalogData {
  catalog: LoadedCatalog;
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
  });

  const repoByNameLower = new Map<string, RepoRecord>();
  for (const r of repos) repoByNameLower.set(r.fullNameLower, r);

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

interface CatalogPreview extends RawReposJson {
  generated_at: string;
  descZhMap: Record<string, string>;
}

type DescriptionMap = Record<string, string>;
type CatalogData = Omit<InitialCatalogData, 'isPartial'>;

function fetchPreview(signal?: AbortSignal) {
  return fetchJsonWithRetry<CatalogPreview>('./data/repos_top.json', { signal, optional: true }, 0);
}

function hydratePreview(meta: CatalogMeta | null, preview: CatalogPreview | null) {
  if (
    !meta || !preview || preview.generated_at !== meta.generated_at || preview.v !== meta.v ||
    !Array.isArray(preview.rows) || preview.rows.length !== Math.min(200, meta.total_repos) ||
    !Array.isArray(preview.fields) || preview.fields.length !== 21 ||
    !preview.rows.every(
      (row) => Array.isArray(row) && row.length === preview.fields.length &&
        typeof row[0] === 'string' && !(Number(row[8]) & 1),
    )
  ) {
    return null;
  }
  return hydrateCatalog(meta, preview, preview.descZhMap ?? {});
}

function fetchContext(signal?: AbortSignal) {
  const metadata = fetchJsonWithRetry<CatalogMeta>('./data/meta.json', { signal });
  const context = Promise.all([
    metadata,
    fetchJsonWithRetry<DescriptionMap>('./data/desc_zh.json', { signal, optional: true }),
  ]).then(([meta, descZhMap]) => {
    if (!meta) throw new Error('Failed to load catalog metadata');
    return {
      meta,
      descZhMap: descZhMap ?? {},
    };
  });
  return { metadata, context };
}

function hydrateFull(meta: CatalogMeta, raw: RawReposJson | null, descZhMap: DescriptionMap) {
  if (!raw || raw.v !== meta.v || !Array.isArray(raw.rows) || raw.rows.length !== meta.total_repos) {
    throw new Error('Catalog metadata and repository rows do not match');
  }
  return hydrateCatalog(meta, raw, descZhMap);
}

export async function fetchInitialCatalogData(signal?: AbortSignal): Promise<InitialCatalogData> {
  const [meta, preview] = await Promise.all([
    fetchJsonWithRetry<CatalogMeta>('./data/meta.json', { signal }),
    fetchPreview(signal),
  ]);
  signal?.throwIfAborted();
  if (!meta) {
    throw new Error('Failed to load catalog metadata');
  }
  const catalog = hydratePreview(meta, preview);
  if (catalog) {
    return { catalog, isPartial: true };
  }
  const [rawFull, descZhMap] = await Promise.all([
    fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal }),
    fetchJsonWithRetry<DescriptionMap>('./data/desc_zh.json', { signal, optional: true }),
  ]);
  signal?.throwIfAborted();
  return {
    catalog: hydrateFull(meta, rawFull, descZhMap ?? {}),
    isPartial: false,
  };
}

export async function fetchFullCatalogData(
  meta: CatalogMeta,
  descZhMap: DescriptionMap = {},
  signal?: AbortSignal,
): Promise<LoadedCatalog> {
  const rawRepos = await fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal });
  signal?.throwIfAborted();
  return hydrateFull(meta, rawRepos, descZhMap);
}

export async function fetchCatalogData(
  signal?: AbortSignal,
  onPreview?: (catalog: LoadedCatalog) => void,
): Promise<CatalogData> {
  const { metadata, context } = fetchContext(signal);
  let finished = false;
  if (onPreview) {
    void Promise.all([metadata, fetchPreview(signal)]).then(([meta, preview]) => {
      if (finished || signal?.aborted) return;
      const catalog = hydratePreview(meta, preview);
      if (catalog) onPreview(catalog);
    }).catch(() => { /* A missing, stale or malformed preview must never delay the full catalog. */ });
  }

  try {
    const [{ meta, descZhMap }, raw] = await Promise.all([
      context,
      fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal }),
    ]);
    signal?.throwIfAborted();
    return { catalog: hydrateFull(meta, raw, descZhMap) };
  } finally {
    finished = true;
  }
}

interface ChangelogCacheEntry {
  key: string;
  value: WeeklyChangelog | null;
}

interface InflightChangelog {
  key: string;
  controller: AbortController;
  waiters: number;
  promise: Promise<WeeklyChangelog | null>;
}

let changelogCache: ChangelogCacheEntry | null = null;
let inflightChangelog: InflightChangelog | null = null;

export function clearWeeklyChangelogCache() {
  inflightChangelog?.controller.abort();
  inflightChangelog = null;
  changelogCache = null;
}

export function fetchWeeklyChangelog(
  meta: Pick<CatalogMeta, 'generated_at'>,
  signal?: AbortSignal,
): Promise<WeeklyChangelog | null> {
  if (signal?.aborted) {
    return Promise.reject(signal.reason ?? new DOMException('Aborted', 'AbortError'));
  }
  const key = meta.generated_at ?? '';
  if (changelogCache && changelogCache.key === key) {
    return Promise.resolve(changelogCache.value);
  }

  let entry = inflightChangelog;
  if (!entry || entry.key !== key) {
    entry?.controller.abort();
    const controller = new AbortController();
    const next: InflightChangelog = {
      key,
      controller,
      waiters: 0,
      promise: fetchJsonWithRetry<WeeklyChangelog>('./data/weekly_changelog.json', {
        signal: controller.signal,
        optional: true,
      })
        .then((raw) => {
          const validated = raw && (!key || raw.generated_at === key) ? raw : null;
          if (!controller.signal.aborted) {
            changelogCache = { key, value: validated };
          }
          return validated;
        })
        .finally(() => {
          if (inflightChangelog === next) {
            inflightChangelog = null;
          }
        }),
    };
    inflightChangelog = next;
    entry = next;
  }

  const active = entry;
  active.waiters += 1;
  return new Promise<WeeklyChangelog | null>((resolve, reject) => {
    let settled = false;
    const cleanup = () => {
      if (settled) return;
      settled = true;
      signal?.removeEventListener('abort', onAbort);
      active.waiters = Math.max(0, active.waiters - 1);
    };
    const onAbort = () => {
      cleanup();
      if (active.waiters === 0) {
        active.controller.abort();
      }
      reject(signal?.reason ?? new DOMException('Aborted', 'AbortError'));
    };
    signal?.addEventListener('abort', onAbort, { once: true });
    active.promise.then(
      (value) => {
        if (settled) return;
        cleanup();
        resolve(value);
      },
      (err) => {
        if (settled) return;
        cleanup();
        reject(err);
      },
    );
  });
}
