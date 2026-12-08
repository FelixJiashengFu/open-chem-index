import type {
  CatalogMeta,
  PlatformMeta,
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

interface RawReposJson {
  v: number;
  fields: string[];
  rows: any[][];
}

const DEFAULT_GITHUB_PLATFORM: PlatformMeta = {
  id: 'github',
  name_zh: 'GitHub',
  name_en: 'GitHub',
  count: 0,
};

// Generic GitHub discovery channels excluded from keyword searchMetaLower to avoid noisy hits
const GENERIC_SOURCES = new Set(['topic', 'readme', 'org', 'seed', 'awesome']);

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
    const flags = Number(row[8] || 0);
    const primaryDomIdx = Number(row[9] || 0);
    const domMask = Number(row[10] || 0);
    const subIdxs = Array.isArray(row[11]) ? (row[11] as number[]) : [];
    const srcMask = Number(row[12] || 0);
    const topics = Array.isArray(row[13]) ? (row[13] as string[]) : [];
    const homepage = String(row[14] || '');
    const releaseTag = String(row[15] || '');
    const starsDelta = Number(row[16] || 0);
    const quality = Number(row[17] || 0);

    // v2 multi-platform fields (backward-compatible with 18-column v1 rows)
    const rawPlatIdx = row.length > 18 ? Number(row[18] || 0) : 0;
    const platformIdx = rawPlatIdx >= 0 && rawPlatIdx < platforms.length ? rawPlatIdx : 0;
    const platformMeta = platforms[platformIdx] || DEFAULT_GITHUB_PLATFORM;
    const rawUrl = row.length > 19 ? String(row[19] || '') : '';
    const installCmd = row.length > 20 ? String(row[20] || '') : '';
    const url = rawUrl || (platformIdx === 0 ? `https://github.com/${fullName}` : homepage);
    const isNonGithub = (flags & 32) !== 0 || platformIdx !== 0;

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
    const curatedZh = descZhMap[fullName.toLowerCase()];
    if (curatedZh) {
      searchMetaLower = searchMetaLower ? `${searchMetaLower} ${curatedZh.toLowerCase()}` : curatedZh.toLowerCase();
    }

    return {
      id: idx,
      fullName,
      fullNameLower: fullName.toLowerCase(),
      desc,
      descLower: desc.toLowerCase(),
      stars,
      forks,
      langIdx,
      language,
      langLower,
      licIdx,
      license,
      licenseLower,
      pushedDays,
      createdDate,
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
      topicsLower: topics.join(' ').toLowerCase(),
      searchMetaLower,
      homepage,
      releaseTag,
      starsDelta,
      quality,
      platformIdx,
      platformId: platformMeta.id,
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

export async function fetchCatalogData(): Promise<{
  catalog: LoadedCatalog;
  changelog: WeeklyChangelog | null;
}> {
  const [metaRes, reposRes, changelogRes, descZhRes] = await Promise.all([
    fetch('./data/meta.json'),
    fetch('./data/repos.json'),
    fetch('./data/weekly_changelog.json').catch(() => null),
    fetch('./data/desc_zh.json').catch(() => null),
  ]);

  if (!metaRes.ok || !reposRes.ok) {
    throw new Error(`HTTP ${metaRes.status} / ${reposRes.status}`);
  }

  const [meta, rawRepos, changelog, descZhMap] = await Promise.all([
    metaRes.json() as Promise<CatalogMeta>,
    reposRes.json() as Promise<RawReposJson>,
    changelogRes && changelogRes.ok ? (changelogRes.json() as Promise<WeeklyChangelog>) : Promise.resolve(null),
    descZhRes && descZhRes.ok ? (descZhRes.json() as Promise<Record<string, string>>) : Promise.resolve({}),
  ]);

  return {
    catalog: hydrateCatalog(meta, rawRepos, descZhMap),
    changelog,
  };
}
