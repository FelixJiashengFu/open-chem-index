import {
  hydrateCatalog,
  hydrateCatalogTimeSliced,
  parseCreatedDateNum,
  type CatalogMetaTables,
  type InitialCatalogData,
  type LoadedCatalog,
  type RawReposJson,
} from './catalogHydration';
import type { WorkerOutboundMessage } from './catalogWorker';
import type { CatalogMeta, RepoRecord, WeeklyChangelog } from '../types/catalog';

export {
  hydrateCatalog,
  parseCreatedDateNum,
  type InitialCatalogData,
  type LoadedCatalog,
  type RawReposJson,
};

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
  let storedMeta: CatalogMeta | null = null;
  let storedDescZhMap: Record<string, string> = {};
  let tables: CatalogMetaTables | null = null;
  let repos: RepoRecord[] = [];
  const repoByNameLower = new Map<string, RepoRecord>();

  let resolvePromise!: (catalog: LoadedCatalog) => void;
  let rejectPromise!: (err: unknown) => void;

  const cleanup = () => {
    worker.onmessage = null;
    worker.onerror = null;
    worker.onmessageerror = null;
    signal?.removeEventListener('abort', onAbort);
    worker.terminate();
  };

  const fail = (err: unknown) => {
    if (settled) return;
    settled = true;
    cleanup();
    rejectPromise(err);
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

  worker.onmessage = (event: MessageEvent<WorkerOutboundMessage>) => {
    if (settled) return;
    if (signal?.aborted) {
      onAbort();
      return;
    }

    const msg = event.data;
    switch (msg.type) {
      case 'meta':
        tables = msg.tables;
        repos = new Array<RepoRecord>(msg.totalRows);
        break;
      case 'rows': {
        const { offset, rows } = msg;
        for (let i = 0; i < rows.length; i++) {
          const r = rows[i];
          repos[offset + i] = r;
          repoByNameLower.set(r.fullNameLower, r);
        }
        break;
      }
      case 'done': {
        if (!storedMeta || !tables) {
          fail(new Error('Catalog worker completed without metadata'));
          return;
        }
        settled = true;
        cleanup();
        resolvePromise({
          meta: storedMeta,
          repos,
          repoByNameLower,
          descZhMap: storedDescZhMap,
          ...tables,
        });
        break;
      }
      case 'error':
        fail(new Error(msg.message));
        break;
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
      if (settled) return;
      storedMeta = meta;
      storedDescZhMap = descZhMap;
      worker.postMessage({ type: 'hydrate', meta, descZhMap });
    },
    cancel: () => {
      if (settled) return;
      settled = true;
      cleanup();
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
>>>>>>> pr-35
}
