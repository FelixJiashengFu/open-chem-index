import {
  hydrateRow,
  prepareHydrationContext,
  ROW_BATCH_SIZE,
  type CatalogMetaTables,
  type RawReposJson,
} from './catalogHydration';
import type { CatalogMeta, RepoRecord } from '../types/catalog';

export type WorkerInboundMessage =
  | { type: 'fetch'; url: string; retries?: number }
  | { type: 'hydrate'; meta: CatalogMeta; descZhMap: Record<string, string> };

export type WorkerOutboundMessage =
  | { type: 'meta'; totalRows: number; tables: CatalogMetaTables }
  | { type: 'rows'; offset: number; rows: RepoRecord[] }
  | { type: 'done' }
  | { type: 'error'; message: string };

interface WorkerScope {
  postMessage(message: WorkerOutboundMessage, transfer?: Transferable[]): void;
  onmessage: ((event: MessageEvent<WorkerInboundMessage>) => void) | null;
}

const workerSelf = self as unknown as WorkerScope;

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

let rawPromise: Promise<RawReposJson> | null = null;
let hydrateConfig: { meta: CatalogMeta; descZhMap: Record<string, string> } | null = null;
let startedHydration = false;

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
    workerSelf.postMessage({ type: 'meta', totalRows, tables: ctx.tables });

    for (let start = 0; start < totalRows; start += ROW_BATCH_SIZE) {
      const end = Math.min(start + ROW_BATCH_SIZE, totalRows);
      const batch: RepoRecord[] = new Array(end - start);
      for (let i = start; i < end; i++) {
        batch[i - start] = hydrateRow(ctx, raw.rows[i], i);
        raw.rows[i] = null as unknown as any[];
      }
      workerSelf.postMessage({ type: 'rows', offset: start, rows: batch });
    }
    raw.rows.length = 0;

    workerSelf.postMessage({ type: 'done' });
  } catch (err) {
    workerSelf.postMessage({
      type: 'error',
      message: err instanceof Error ? err.message : String(err),
    });
  }
}

workerSelf.onmessage = (event: MessageEvent<WorkerInboundMessage>) => {
  const msg = event.data;
  if (msg.type === 'fetch') {
    rawPromise = fetchJsonWithRetry(msg.url, msg.retries ?? 2);
    void rawPromise.catch(() => {});
    void runHydration();
  } else if (msg.type === 'hydrate') {
    hydrateConfig = { meta: msg.meta, descZhMap: msg.descZhMap };
    void runHydration();
  }
};
