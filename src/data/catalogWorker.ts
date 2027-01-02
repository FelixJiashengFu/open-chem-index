import {
  hydrateRow,
  prepareHydrationContext,
  type CatalogMetaTables,
  type LoadedCatalog,
  type RawReposJson,
} from './catalogHydration';
import { resolveInsightsAnalytics } from './insightsAnalytics';
import { safeHttpUrl } from './safeUrl';
import { exportReposAsCsv, filterAndSortRepos, findSimilarRepos } from './searchEngine';
import type { CatalogMeta, FilterState, InsightsAnalytics, RepoRecord } from '../types/catalog';

export interface WorkerQueryResponse {
  totalCount: number;
  pageSlice: RepoRecord[];
}

export interface WorkerExportResponse {
  content: string;
  exportedCount: number;
  totalCount: number;
}

export type WorkerInboundMessage =
  | { type: 'fetch'; url: string; retries?: number }
  | { type: 'hydrate'; meta: CatalogMeta; descZhMap: Record<string, string> }
  | { type: 'query'; requestId: number; filters: FilterState; page: number; pageSize: number }
  | { type: 'lookupByNames'; requestId: number; names: string[] }
  | { type: 'similar'; requestId: number; fullNameLower: string; limit: number }
  | { type: 'export'; requestId: number; filters: FilterState; format: 'csv' | 'json'; limit: number }
  | { type: 'analytics'; requestId: number };

export type WorkerOutboundMessage =
  | { type: 'ready'; totalRows: number; tables: CatalogMetaTables }
  | { type: 'queryResult'; requestId: number; totalCount: number; pageSlice: RepoRecord[] }
  | { type: 'lookupResult'; requestId: number; repos: Record<string, RepoRecord> }
  | { type: 'similarResult'; requestId: number; repos: RepoRecord[] }
  | { type: 'exportResult'; requestId: number; content: string; exportedCount: number; totalCount: number }
  | { type: 'analyticsResult'; requestId: number; analytics: InsightsAnalytics }
  | { type: 'error'; requestId?: number; message: string };

export interface WorkerScopeLike {
  postMessage(message: WorkerOutboundMessage, transfer?: Transferable[]): void;
  onmessage: ((event: MessageEvent<WorkerInboundMessage>) => void) | null;
}

export function formatReposAsJson(repos: RepoRecord[]): string {
  const payload = repos.map((r) => ({
    full_name: r.fullName,
    platform: r.platformId,
    url: safeHttpUrl(r.url),
    stars: r.stars,
    forks: r.forks,
    language: r.language,
    license: r.license,
    release_tag: r.releaseTag,
    install_cmd: r.installCmd,
    pushed_days_ago: r.pushedDays,
    description: r.desc,
    topics: r.topics,
  }));
  return JSON.stringify(payload, null, 2);
}

async function fetchJsonWithRetry(url: string, retries = 2): Promise<RawReposJson> {
  let lastError: unknown;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetch(url);
      if (!res.ok) {
        throw new Error(`HTTP ${res.status} (${url})`);
      }
      const text = await res.text();
      return JSON.parse(text) as RawReposJson;
    } catch (err) {
      lastError = err;
      if (attempt < retries) {
        const delayMs = 250 * Math.pow(2, attempt);
        await new Promise((resolve) => setTimeout(resolve, delayMs));
      }
    }
  }
  throw lastError instanceof Error ? lastError : new Error(String(lastError));
}

function filterCacheKey(f: FilterState): string {
  return JSON.stringify([
    f.q,
    f.domain,
    f.sub,
    f.platform,
    f.preset,
    f.lang,
    f.stars,
    f.freshness,
    f.hideArchived,
    f.source,
    f.license,
    f.sort,
  ]);
}

export function createCatalogWorkerHandler(
  postMessage: (message: WorkerOutboundMessage, transfer?: Transferable[]) => void,
  fetchRaw: (url: string, retries: number) => Promise<RawReposJson> = fetchJsonWithRetry,
) {
  let rawPromise: Promise<RawReposJson> | null = null;
  let hydrateConfig: { meta: CatalogMeta; descZhMap: Record<string, string> } | null = null;
  let startedHydration = false;
  let catalog: LoadedCatalog | null = null;
  let lastFilterKey = '';
  let lastFiltered: RepoRecord[] = [];

  function getFiltered(active: LoadedCatalog, filters: FilterState): RepoRecord[] {
    const key = filterCacheKey(filters);
    if (key === lastFilterKey) {
      return lastFiltered;
    }
    const filtered = filterAndSortRepos(active, filters);
    lastFilterKey = key;
    lastFiltered = filtered;
    return filtered;
  }

  async function runHydration() {
    if (startedHydration || !rawPromise || !hydrateConfig) return;
    startedHydration = true;
    try {
      const raw = await rawPromise;
      rawPromise = null;
      const { meta, descZhMap } = hydrateConfig;
      hydrateConfig = null;

      if (!raw || raw.v !== meta.v || !Array.isArray(raw.rows) || raw.rows.length !== meta.total_repos) {
        throw new Error('Catalog metadata and repository rows do not match');
      }

      const totalRows = raw.rows.length;
      const ctx = prepareHydrationContext(meta, totalRows, descZhMap, raw.topicsVocab);
      const repos: RepoRecord[] = new Array(totalRows);
      const repoByNameLower = new Map<string, RepoRecord>();

      for (let i = 0; i < totalRows; i++) {
        const r = hydrateRow(ctx, raw.rows[i], i);
        repos[i] = r;
        repoByNameLower.set(r.fullNameLower, r);
        raw.rows[i] = null as unknown as any[];
      }
      raw.rows.length = 0;

      catalog = {
        meta,
        repos,
        repoByNameLower,
        descZhMap,
        ...ctx.tables,
      };
      lastFilterKey = '';
      lastFiltered = [];

      postMessage({ type: 'ready', totalRows, tables: ctx.tables });
    } catch (err) {
      postMessage({
        type: 'error',
        message: err instanceof Error ? err.message : String(err),
      });
    }
  }

  return function handleMessage(msg: WorkerInboundMessage) {
    if (msg.type === 'fetch') {
      rawPromise = fetchRaw(msg.url, msg.retries ?? 2);
      void rawPromise.catch(() => {});
      void runHydration();
      return;
    }
    if (msg.type === 'hydrate') {
      hydrateConfig = { meta: msg.meta, descZhMap: msg.descZhMap };
      void runHydration();
      return;
    }

    if (!catalog) {
      postMessage({
        type: 'error',
        requestId: msg.requestId,
        message: 'Catalog worker is not ready',
      });
      return;
    }

    try {
      switch (msg.type) {
        case 'query': {
          const filtered = getFiltered(catalog, msg.filters);
          const totalCount = filtered.length;
          const totalPages = Math.max(1, Math.ceil(totalCount / Math.max(1, msg.pageSize)));
          const safePage = Math.max(1, Math.min(msg.page, totalPages));
          const start = (safePage - 1) * msg.pageSize;
          const pageSlice = filtered.slice(start, start + msg.pageSize);
          postMessage({
            type: 'queryResult',
            requestId: msg.requestId,
            totalCount,
            pageSlice,
          });
          break;
        }
        case 'lookupByNames': {
          const repos: Record<string, RepoRecord> = {};
          for (const rawName of msg.names) {
            const key = rawName.toLowerCase();
            const found = catalog.repoByNameLower.get(key);
            if (found) repos[key] = found;
          }
          postMessage({
            type: 'lookupResult',
            requestId: msg.requestId,
            repos,
          });
          break;
        }
        case 'similar': {
          const target = catalog.repoByNameLower.get(msg.fullNameLower.toLowerCase());
          const repos = target ? findSimilarRepos(catalog, target, msg.limit) : [];
          postMessage({
            type: 'similarResult',
            requestId: msg.requestId,
            repos,
          });
          break;
        }
        case 'export': {
          const filtered = getFiltered(catalog, msg.filters);
          const totalCount = filtered.length;
          const slice = filtered.slice(0, msg.limit);
          const content =
            msg.format === 'csv'
              ? exportReposAsCsv(catalog, slice)
              : formatReposAsJson(slice);
          postMessage({
            type: 'exportResult',
            requestId: msg.requestId,
            content,
            exportedCount: slice.length,
            totalCount,
          });
          break;
        }
        case 'analytics': {
          const analytics = resolveInsightsAnalytics(catalog.meta, catalog.repos);
          postMessage({
            type: 'analyticsResult',
            requestId: msg.requestId,
            analytics,
          });
          break;
        }
      }
    } catch (err) {
      postMessage({
        type: 'error',
        requestId: msg.requestId,
        message: err instanceof Error ? err.message : String(err),
      });
    }
  };
}

if (typeof self !== 'undefined' && typeof (self as unknown as { document?: unknown }).document === 'undefined') {
  const workerSelf = self as unknown as WorkerScopeLike;
  const handle = createCatalogWorkerHandler((message, transfer) => workerSelf.postMessage(message, transfer));
  workerSelf.onmessage = (event: MessageEvent<WorkerInboundMessage>) => {
    handle(event.data);
  };
}
