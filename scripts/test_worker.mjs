import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import esbuild from 'esbuild';

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'oci-worker-test-'));

async function buildModule(entry, outfile) {
  await esbuild.build({
    entryPoints: [path.join(root, entry)],
    bundle: true,
    format: 'esm',
    platform: 'neutral',
    mainFields: ['module', 'main'],
    target: 'es2022',
    outfile,
    logLevel: 'silent',
  });
  return import(pathToFileURL(outfile).href);
}

function makeFixture(count) {
  const meta = {
    v: 2,
    generated_at: '2026-01-01T00:00:00Z',
    next_scheduled_sync: '2026-01-08T00:00:00Z',
    run_mode: 'full',
    total_repos: count,
    total_candidates_scanned: count,
    filtered_out_count: 0,
    weekly_new_count: 1,
    weekly_rising_count: 1,
    niche_gems_count: 1,
    domains: [
      {
        id: 'cheminformatics',
        name_zh: '化学信息学',
        name_en: 'Cheminformatics',
        desc_zh: '化学信息学',
        desc_en: 'Cheminformatics',
        icon: 'cpu',
        count,
        subcategories: [{ id: 'qsar', name_zh: '构效关系', name_en: 'QSAR', count }],
      },
    ],
    platforms: [{ id: 'github', name_zh: 'GitHub', name_en: 'GitHub', count }],
    languages: [{ name: 'Python', count }],
    licenses: [{ name: 'MIT', count }],
    sources: ['github_search'],
    channel_stats: { github_search: count },
  };
  const rows = Array.from({ length: count }, (_, i) => [
    `org/chem-repo-${i}`,
    i % 10 === 0 ? `分子对接引擎 ${i}` : `Cheminformatics package ${i}`,
    1000 - i,
    20 + i,
    0,
    0,
    5 + i,
    '2025-02-14',
    0,
    0,
    1,
    [0],
    1,
    ['chemistry', 'molecules'],
    'https://example.org',
    'v1.0.0',
    3,
    80,
    0,
    `https://github.com/org/chem-repo-${i}`,
    '',
  ]);
  return { meta, raw: { v: 2, fields: new Array(21).fill('f'), rows }, descZhMap: { 'org/chem-repo-0': '分子模拟核心库' } };
}

try {
  const hydration = await buildModule('src/data/catalogHydration.ts', path.join(tmpDir, 'hydration.mjs'));
  const workerMod = await buildModule('src/data/catalogWorker.ts', path.join(tmpDir, 'worker.mjs'));
  const loadMod = await buildModule('src/data/loadCatalog.ts', path.join(tmpDir, 'load.mjs'));
  const searchMod = await buildModule('src/data/searchEngine.ts', path.join(tmpDir, 'search.mjs'));
  const insightsMod = await buildModule('src/data/insightsAnalytics.ts', path.join(tmpDir, 'insights.mjs'));

  globalThis.location = { href: 'https://example.test/index.html' };

  // 1. Worker-resident hydration: zero bulk rows messages, full RPC parity, post-ready AbortSignal cleanup
  {
    const { meta, raw, descZhMap } = makeFixture(30);
    const expected = hydration.hydrateCatalog(meta, raw, descZhMap);
    const outboundMessages = [];
    let terminateCount = 0;

    globalThis.Worker = class MockWorker {
      onmessage = null;
      onerror = null;
      onmessageerror = null;
      terminate() {
        terminateCount++;
      }
      constructor() {
        this.handle = workerMod.createCatalogWorkerHandler(
          (msg) => {
            outboundMessages.push(msg);
            const cloned = structuredClone(msg);
            queueMicrotask(() => this.onmessage?.({ data: cloned }));
          },
          async () => structuredClone(raw),
        );
      }
      postMessage(msg) {
        this.handle(structuredClone(msg));
      }
    };

    const controller = new AbortController();
    const loaded = await loadMod.fetchFullCatalogData(meta, descZhMap, controller.signal);

    assert.deepEqual(outboundMessages.map((m) => m.type), ['ready']);
    assert.equal(loaded.repos.length, 0);
    assert.equal(loaded.repoByNameLower.size, 0);
    assert.ok(loaded.workerClient);
    assert.equal(terminateCount, 0);

    const queryFilters = { ...searchMod.DEFAULT_FILTERS, q: '分子' };
    const queryRes = await loaded.workerClient.query(queryFilters, 1, 10);
    const expectedFiltered = searchMod.filterAndSortRepos(expected, queryFilters);
    assert.equal(queryRes.totalCount, expectedFiltered.length);
    assert.deepEqual(queryRes.pageSlice, expectedFiltered.slice(0, 10));

    const lookedUp = await loaded.workerClient.lookupByNames(['ORG/CHEM-REPO-0', 'org/chem-repo-12', 'missing/repo']);
    assert.equal(lookedUp.size, 2);
    assert.deepEqual(lookedUp.get('org/chem-repo-0'), expected.repoByNameLower.get('org/chem-repo-0'));
    assert.deepEqual(lookedUp.get('org/chem-repo-12'), expected.repoByNameLower.get('org/chem-repo-12'));

    const similar = await loaded.workerClient.findSimilar('org/chem-repo-0', 6);
    assert.deepEqual(similar, searchMod.findSimilarRepos(expected, expected.repos[0], 6));

    const csvExport = await loaded.workerClient.exportMatches(queryFilters, 'csv', 5000);
    assert.equal(csvExport.exportedCount, expectedFiltered.length);
    assert.equal(csvExport.totalCount, expectedFiltered.length);
    assert.equal(csvExport.content, searchMod.exportReposAsCsv(expected, expectedFiltered));

    const jsonExport = await loaded.workerClient.exportMatches(queryFilters, 'json', 5000);
    assert.equal(jsonExport.content, workerMod.formatReposAsJson(expectedFiltered));

    const analytics = await loaded.workerClient.getAnalytics();
    assert.deepEqual(analytics, insightsMod.resolveInsightsAnalytics(expected.meta, expected.repos));

    controller.abort();
    assert.equal(terminateCount, 1);
    await assert.rejects(() => loaded.workerClient.query(searchMod.DEFAULT_FILTERS, 1, 10));
  }

  // 2. Out-of-order RPC responses matched strictly by requestId
  {
    const { meta, raw, descZhMap } = makeFixture(20);
    let terminateCount = 0;

    globalThis.Worker = class OutOfOrderWorker {
      onmessage = null;
      onerror = null;
      onmessageerror = null;
      delayed = null;
      terminate() {
        terminateCount++;
      }
      constructor() {
        this.handle = workerMod.createCatalogWorkerHandler(
          (msg) => {
            const cloned = structuredClone(msg);
            if (cloned.type === 'queryResult' && cloned.requestId === 1) {
              this.delayed = cloned;
              return;
            }
            queueMicrotask(() => {
              this.onmessage?.({ data: cloned });
              if (cloned.type === 'queryResult' && cloned.requestId === 2 && this.delayed) {
                const first = this.delayed;
                this.delayed = null;
                queueMicrotask(() => this.onmessage?.({ data: first }));
              }
            });
          },
          async () => structuredClone(raw),
        );
      }
      postMessage(msg) {
        this.handle(structuredClone(msg));
      }
    };

    const loaded = await loadMod.fetchFullCatalogData(meta, descZhMap);
    const p1 = loaded.workerClient.query({ ...searchMod.DEFAULT_FILTERS, q: 'chem-repo-0' }, 1, 10);
    const p2 = loaded.workerClient.query({ ...searchMod.DEFAULT_FILTERS, q: 'package' }, 1, 10);
    const [r1, r2] = await Promise.all([p1, p2]);
    assert.equal(r1.totalCount, 1);
    assert.equal(r2.totalCount, 18);
    loaded.workerClient.dispose();
    assert.equal(terminateCount, 1);
  }

  // 3. Pre-ready AbortSignal terminates worker immediately and rejects with AbortError
  {
    const { meta, descZhMap } = makeFixture(10);
    let terminateCount = 0;
    globalThis.Worker = class HangingWorker {
      onmessage = null;
      onerror = null;
      onmessageerror = null;
      terminate() {
        terminateCount++;
      }
      postMessage() {}
    };
    const controller = new AbortController();
    const promise = loadMod.fetchFullCatalogData(meta, descZhMap, controller.signal);
    controller.abort();
    await assert.rejects(promise, (err) => err && err.name === 'AbortError');
    assert.equal(terminateCount, 1);
  }

  console.log('PASS: open-chem-index worker-resident catalog RPC, out-of-order requestId, and AbortSignal lifecycle checks passed.');
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
