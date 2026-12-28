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

  return {
    catalog: await fetchFullCatalogData(meta, resolvedDescZh, signal),
    changelog,
    isPartial: false,
  };
}

export async function fetchFullCatalogData(
  meta: CatalogMeta,
  descZhMap: Record<string, string> = {},
  signal?: AbortSignal,
): Promise<LoadedCatalog> {
  signal?.throwIfAborted();
  if (canUseCatalogWorker()) {
    const session = startCatalogWorkerSession('./data/repos.json', signal);
    session.hydrate(meta, descZhMap);
    return session.promise;
  }
  const rawRepos = await fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal });
  if (!rawRepos) {
    throw new Error('Failed to load full catalog repository rows');
  }
  signal?.throwIfAborted();
  return hydrateCatalogTimeSliced(meta, rawRepos, descZhMap, signal);
}

export async function fetchCatalogData(signal?: AbortSignal): Promise<{
  catalog: LoadedCatalog;
  changelog: WeeklyChangelog | null;
}> {
  if (canUseCatalogWorker()) {
    const session = startCatalogWorkerSession('./data/repos.json', signal);
    void session.promise.catch(() => {});
    try {
      const [meta, changelog, descZhMap] = await Promise.all([
        fetchJsonWithRetry<CatalogMeta>('./data/meta.json', { signal }),
        fetchJsonWithRetry<WeeklyChangelog>('./data/weekly_changelog.json', { signal, optional: true }),
        fetchJsonWithRetry<Record<string, string>>('./data/desc_zh.json', { signal, optional: true }),
      ]);
      if (!meta) {
        throw new Error('Failed to load catalog metadata or repository rows');
      }
      signal?.throwIfAborted();
      session.hydrate(meta, descZhMap ?? {});
      const catalog = await session.promise;
      signal?.throwIfAborted();
      return { catalog, changelog };
    } catch (err) {
      session.cancel();
      throw err;
    }
  }

  const [meta, rawRepos, changelog, descZhMap] = await Promise.all([
    fetchJsonWithRetry<CatalogMeta>('./data/meta.json', { signal }),
    fetchJsonWithRetry<RawReposJson>('./data/repos.json', { signal }),
    fetchJsonWithRetry<WeeklyChangelog>('./data/weekly_changelog.json', { signal, optional: true }),
    fetchJsonWithRetry<Record<string, string>>('./data/desc_zh.json', { signal, optional: true }),
  ]);

  if (!meta || !rawRepos) {
    throw new Error('Failed to load catalog metadata or repository rows');
  }

  signal?.throwIfAborted();
  return {
    catalog: await hydrateCatalogTimeSliced(meta, rawRepos, descZhMap ?? {}, signal),
    changelog,
  };
}
