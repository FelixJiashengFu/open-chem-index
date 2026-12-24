export type Lang = 'zh' | 'en';
export type ViewTab = 'catalog' | 'guides' | 'weekly' | 'insights';
export type ViewMode = 'list' | 'grid';
export type SortKey = 'quality' | 'stars' | 'citations' | 'pushed' | 'rising' | 'created' | 'name';

/** What the record's `stars` number means: repository stars, paper citations, or Hugging Face likes. */
export type RepoMetric = 'stars' | 'citations' | 'likes';
export type QuickPreset =
  | 'all'
  | 'beyond-github'
  | 'niche'
  | 'new'
  | 'active90'
  | 'joss'
  | 'systems'
  | 'awesome';
export type StarBucket = 'all' | '500+' | '100-499' | '20-99' | '1-19';
export type FreshnessFilter = 'all' | '30d' | '180d' | '365d';

export interface PlatformMeta {
  id: string;
  name_zh: string;
  name_en: string;
  count: number;
}

export interface SubcategoryMeta {
  id: string;
  name_zh: string;
  name_en: string;
  count: number;
}

export interface DomainMeta {
  id: string;
  name_zh: string;
  name_en: string;
  desc_zh: string;
  desc_en: string;
  icon: string;
  count: number;
  subcategories: SubcategoryMeta[];
}

export interface CountEntry {
  name: string;
  count: number;
}

export interface InsightsAnalytics {
  gini: number;
  top1Share: number;
  nichePct: number;
  lorenzPts: [number, number][];
  bins: number[];
  maxBin: number;
  meanQ: number;
  medianQ: number;
  licensedPct: number;
  identifiedLangPct: number;
  validHomepagePct: number;
  multiChannelPct: number;
  beyondGithubPct: number;
  active365Pct: number;
}

export interface CatalogMeta {
  v: number;
  generated_at: string;
  next_scheduled_sync: string;
  run_mode: string;
  total_repos: number;
  total_candidates_scanned: number;
  filtered_out_count: number;
  weekly_new_count: number;
  weekly_rising_count: number;
  niche_gems_count: number;
  domains: DomainMeta[];
  platforms?: PlatformMeta[];
  languages: CountEntry[];
  licenses: CountEntry[];
  sources: string[];
  channel_stats: Record<string, number>;
  insights?: InsightsAnalytics;
}

export interface RepoRecord {
  id: number;
  fullName: string;
  fullNameLower: string;
  desc: string;
  descLower: string;
  stars: number;
  /** Meaning of `stars` for this record (citations for journal papers & bio.tools, likes on Hugging Face). */
  metric: RepoMetric;
  forks: number;
  langIdx: number;
  language: string;
  langLower: string;
  licIdx: number;
  license: string;
  licenseLower: string;
  pushedDays: number;
  createdDate: string;
  createdDateNum: number;
  flags: number;
  isArchived: boolean;
  isNew: boolean;
  isNicheGem: boolean;
  isJoss: boolean;
  isAwesome: boolean;
  isNonGithub: boolean;
  primaryDomIdx: number;
  domMask: number;
  subIdxs: number[];
  srcMask: number;
  topics: string[];
  topicsLower: string;
  searchMetaLower: string;
  searchAllLower: string;
  homepage: string;
  releaseTag: string;
  starsDelta: number;
  quality: number;
  platformIdx: number;
  platformId: string;
  platformNameZh: string;
  platformNameEn: string;
  url: string;
  installCmd: string;
}

export interface DigestEntry {
  full_name: string;
  desc: string;
  stars: number;
  stars_delta: number;
  language: string;
  domain: string;
  release_tag: string;
  release_date: string;
  pushed_days: number;
  created_date: string;
  flags: number;
  platform?: string;
  url?: string;
}

export interface SyncHistoryItem {
  date: string;
  mode: string;
  total_repos: number;
  new_count: number;
  rising_count: number;
}

export interface WeeklyChangelog {
  generated_at: string;
  run_mode: string;
  summary: SyncHistoryItem;
  new_repos: DigestEntry[];
  rising_repos: DigestEntry[];
  recent_releases: DigestEntry[];
  niche_highlights: DigestEntry[];
  sync_history: SyncHistoryItem[];
}

export interface FilterState {
  q: string;
  domain: string;
  sub: string;
  platform: string;
  preset: QuickPreset;
  lang: string;
  stars: StarBucket;
  freshness: FreshnessFilter;
  hideArchived: boolean;
  source: string;
  license: string;
  sort: SortKey;
  viewMode: ViewMode;
  page: number;
  pageSize: number;
}

/** A pair of texts, one per interface language. */
export interface BiText {
  zh: string;
  en: string;
}

export interface GuideStep {
  stage: BiText;
  /** full_name of a catalog record */
  tool: string;
  why: BiText;
}

/** A curated, task-first route through the catalog (data/guides.json). */
export interface Guide {
  id: string;
  domain: string;
  title: BiText;
  ask: BiText;
  summary: BiText;
  tip?: BiText;
  steps: GuideStep[];
}

/** The same tool published by a package registry or directory: [registry, name, url, installCmd]. */
export type PackageListing = [string, string, string, string];
