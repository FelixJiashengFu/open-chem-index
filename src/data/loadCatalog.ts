import {
  hydrateCatalog,
  hydrateCatalogTimeSliced,
  parseCreatedDateNum,
  type InitialCatalogData,
  type LoadedCatalog,
  type RawReposJson,
} from './catalogHydration';
import type {
  WorkerExportResponse,
  WorkerInboundMessage,
  WorkerOutboundMessage,
  WorkerQueryResponse,
} from './catalogWorker';
import type { CatalogMeta, FilterState, InsightsAnalytics, RepoRecord, WeeklyChangelog } from '../types/catalog';

export {
  hydrateCatalog,
  parseCreatedDateNum,
  type InitialCatalogData,
  type LoadedCatalog,
  type RawReposJson,
};

export interface CatalogWorkerClient {
  query(filters: FilterState, page: number, pageSize: number): Promise<WorkerQueryResponse>;
  lookupByNames(names: string[]): Promise<Map<string, RepoRecord>>;
  getCachedRepo(fullNameLower: string): RepoRecord | undefined;
  findSimilar(fullNameLower: string, limit: number): Promise<RepoRecord[]>;
  exportMatches(filters: FilterState, format: 'csv' | 'json', limit: number): Promise<WorkerExportResponse>;
  getAnalytics(): Promise<InsightsAnalytics>;
  dispose(): void;
}

function canUseCatalogWorker(): boolean {
  return typeof Worker !== 'undefined' && typeof location !== 'undefined';
}

function createAbortError(signal?: AbortSignal): unknown {
  if (signal?.reason !== undefined) return signal.reason;
  const err = new Error('The operation was aborted.');
  err.name = 'AbortError';
  return err;
}

function createCatalogWorker(): Worker {
  return new Worker(new URL('./catalogWorker.ts', import.meta.url), { type: 'module' });
}

interface WorkerHydrationSession {
  hydrate: (meta: CatalogMeta, descZhMap: Record<string, string>) => void;
  cancel: () => void;
  promise: Promise<LoadedCatalog>;
}

interface PendingRpc {
  resolve: (value: any) => void;
  reject: (err: unknown) => void;
}

function startCatalogWorkerSession(url: string, signal?: AbortSignal): WorkerHydrationSession {
  if (signal?.aborted) {
    return {
      hydrate: () => {},
      cancel: () => {},
      promise: Promise.reject(createAbortError(signal)),
    };
  }

  const resolvedUrl = new URL(url, location.href).href;
  const worker = createCatalogWorker();
  let settled = false;
  let disposed = false;
  let storedMeta: CatalogMeta | null = null;
  let storedDescZhMap: Record<string, string> = {};
  let nextRequestId = 1;
  const pending = new Map<number, PendingRpc>();
  const lookupCache = new Map<string, RepoRecord>();

  let resolvePromise!: (catalog: LoadedCatalog) => void;
  let rejectPromise!: (err: unknown) => void;

  const disposeWorker = (reason?: unknown) => {
    if (disposed) return;
    disposed = true;
    worker.onmessage = null;
    worker.onerror = null;
    worker.onmessageerror = null;
    signal?.removeEventListener('abort', onAbort);
    const err = reason ?? new Error('Catalog worker was terminated');
    for (const entry of pending.values()) {
      entry.reject(err);
    }
    pending.clear();
    worker.terminate();
  };

  const fail = (err: unknown) => {
    if (!settled) {
      settled = true;
      disposeWorker(err);
      rejectPromise(err);
    } else {
      disposeWorker(err);
    }
  };

  const onAbort = () => {
    fail(createAbortError(signal));
  };

  const promise = new Promise<LoadedCatalog>((resolve, reject) => {
    resolvePromise = resolve;
    rejectPromise = reject;
  });

  if (signal) {
    signal.addEventListener('abort', onAbort, { once: true });
  }

  const sendRpc = <T,>(buildMsg: (requestId: number) => WorkerInboundMessage): Promise<T> => {
    if (disposed) {
      return Promise.reject(new Error('Catalog worker has been disposed'));
    }
    const requestId = nextRequestId++;
    return new Promise<T>((resolve, reject) => {
      pending.set(requestId, { resolve, reject });
      worker.postMessage(buildMsg(requestId));
    });
  };

  const client: CatalogWorkerClient = {
    query(filters, page, pageSize) {
      return sendRpc<WorkerQueryResponse>((requestId) => ({
        type: 'query',
        requestId,
        filters,
        page,
        pageSize,
      })).then((res) => {
        for (const r of res.pageSlice) {
          lookupCache.set(r.fullNameLower, r);
        }
        return res;
      });
    },
    lookupByNames(names) {
      const normalized = Array.from(new Set(names.map((n) => n.toLowerCase()).filter(Boolean)));
      const missing = normalized.filter((n) => !lookupCache.has(n));
      if (missing.length === 0) {
        const result = new Map<string, RepoRecord>();
        for (const n of normalized) {
          const hit = lookupCache.get(n);
          if (hit) result.set(n, hit);
        }
        return Promise.resolve(result);
      }
      return sendRpc<Record<string, RepoRecord>>((requestId) => ({
        type: 'lookupByNames',
        requestId,
        names: missing,
      })).then((repos) => {
        for (const [k, v] of Object.entries(repos)) {
          lookupCache.set(k, v);
        }
        const result = new Map<string, RepoRecord>();
        for (const n of normalized) {
          const hit = lookupCache.get(n);
          if (hit) result.set(n, hit);
        }
        return result;
      });
    },
    getCachedRepo(fullNameLower) {
      return lookupCache.get(fullNameLower.toLowerCase());
    },
    findSimilar(fullNameLower, limit) {
      return sendRpc<RepoRecord[]>((requestId) => ({
        type: 'similar',
        requestId,
        fullNameLower,
        limit,
      })).then((repos) => {
        for (const r of repos) {
          lookupCache.set(r.fullNameLower, r);
        }
        return repos;
      });
    },
    exportMatches(filters, format, limit) {
      return sendRpc<WorkerExportResponse>((requestId) => ({
        type: 'export',
        requestId,
        filters,
        format,
        limit,
      }));
    },
    getAnalytics() {
      return sendRpc<InsightsAnalytics>((requestId) => ({
        type: 'analytics',
        requestId,
      }));
    },
    dispose() {
      disposeWorker();
    },
  };

  worker.onmessage = (event: MessageEvent<WorkerOutboundMessage>) => {
    if (disposed) return;
    if (signal?.aborted) {
      onAbort();
      return;
    }

    const msg = event.data;
    switch (msg.type) {
      case 'ready': {
        if (settled) return;
        if (!storedMeta) {
          fail(new Error('Catalog worker completed without metadata'));
          return;
        }
        settled = true;
        resolvePromise({
          meta: storedMeta,
          repos: [],
          repoByNameLower: new Map<string, RepoRecord>(),
          descZhMap: storedDescZhMap,
          ...msg.tables,
          workerClient: client,
        });
        break;
      }
      case 'queryResult': {
        const entry = pending.get(msg.requestId);
        if (entry) {
          pending.delete(msg.requestId);
          entry.resolve({
            totalCount: msg.totalCount,
            pageSlice: msg.pageSlice,
          } satisfies WorkerQueryResponse);
        }
        break;
      }
      case 'lookupResult': {
        const entry = pending.get(msg.requestId);
        if (entry) {
          pending.delete(msg.requestId);
          entry.resolve(msg.repos);
        }
        break;
      }
      case 'similarResult': {
        const entry = pending.get(msg.requestId);
        if (entry) {
          pending.delete(msg.requestId);
          entry.resolve(msg.repos);
        }
        break;
      }
      case 'exportResult': {
        const entry = pending.get(msg.requestId);
        if (entry) {
          pending.delete(msg.requestId);
          entry.resolve({
            content: msg.content,
            exportedCount: msg.exportedCount,
            totalCount: msg.totalCount,
          } satisfies WorkerExportResponse);
        }
        break;
      }
      case 'analyticsResult': {
        const entry = pending.get(msg.requestId);
        if (entry) {
          pending.delete(msg.requestId);
          entry.resolve(msg.analytics);
        }
        break;
      }
      case 'error': {
        if (msg.requestId !== undefined) {
          const entry = pending.get(msg.requestId);
          if (entry) {
            pending.delete(msg.requestId);
            entry.reject(new Error(msg.message));
          }
        } else {
          fail(new Error(msg.message));
        }
        break;
      }
    }
  };

  worker.onerror = (event) => {
    fail(new Error(event.message || 'Catalog worker failed'));
  };

  worker.onmessageerror = () => {
    fail(new Error('Catalog worker message deserialization failed'));
  };

  worker.postMessage({ type: 'fetch', url: resolvedUrl, retries: 2 });

  return {
    hydrate: (meta, descZhMap) => {
      if (settled || disposed) return;
      storedMeta = meta;
      storedDescZhMap = descZhMap;
      worker.postMessage({ type: 'hydrate', meta, descZhMap });
    },
    cancel: () => {
      if (settled) return;
      settled = true;
      disposeWorker();
    },
    promise,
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

function validateFullRaw(meta: CatalogMeta, raw: RawReposJson | null): asserts raw is RawReposJson {
  if (!raw || raw.v !== meta.v || !Array.isArray(raw.rows) || raw.rows.length !== meta.total_repos) {
    throw new Error('Catalog metadata and repository rows do not match');
  }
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
  if (canUseCatalogWorker()) {
    const session = startCatalogWorkerSession('./data/repos.json', signal);
    void session.promise.catch(() => {});
    try {
      const descZhMap = await fetchJsonWithRetry<DescriptionMap>('./data/desc_zh.json', { signal, optional: true });
      signal?.throwIfAborted();
      session.hydrate(meta, descZhMap ?? {});
      const fullCatalog = await session.promise;
      signal?.throwIfAborted();
      return { catalog: fullCatalog, isPartial: false };
    } catch (err) {
      session.cancel();
      throw err;
    }
  }
  const [rawFull, descZhMap] = await Promise.all([
    fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal }),
    fetchJsonWithRetry<DescriptionMap>('./data/desc_zh.json', { signal, optional: true }),
  ]);
  signal?.throwIfAborted();
  validateFullRaw(meta, rawFull);
  return {
    catalog: await hydrateCatalogTimeSliced(meta, rawFull, descZhMap ?? {}, signal),
    isPartial: false,
  };
}

export async function fetchFullCatalogData(
  meta: CatalogMeta,
  descZhMap: DescriptionMap = {},
  signal?: AbortSignal,
): Promise<LoadedCatalog> {
  signal?.throwIfAborted();
  if (canUseCatalogWorker()) {
    const session = startCatalogWorkerSession('./data/repos.json', signal);
    session.hydrate(meta, descZhMap);
    return session.promise;
  }
  const rawRepos = await fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal });
  signal?.throwIfAborted();
  validateFullRaw(meta, rawRepos);
  return hydrateCatalogTimeSliced(meta, rawRepos, descZhMap, signal);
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

  if (canUseCatalogWorker()) {
    const session = startCatalogWorkerSession('./data/repos.json', signal);
    void session.promise.catch(() => {});
    try {
      const { meta, descZhMap } = await context;
      signal?.throwIfAborted();
      session.hydrate(meta, descZhMap);
      const catalog = await session.promise;
      signal?.throwIfAborted();
      return { catalog };
    } catch (err) {
      session.cancel();
      throw err;
    } finally {
      finished = true;
    }
  }

  try {
    const [{ meta, descZhMap }, raw] = await Promise.all([
      context,
      fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal }),
    ]);
    signal?.throwIfAborted();
    validateFullRaw(meta, raw);
    return { catalog: await hydrateCatalogTimeSliced(meta, raw, descZhMap, signal) };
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
