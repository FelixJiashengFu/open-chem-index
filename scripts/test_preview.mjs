// Run after npm run build. Exercise the shipped preview and the real async loader
// without network timing assumptions or another framework.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { setImmediate } from 'node:timers/promises';
import { build } from 'esbuild';

const read = name => JSON.parse(readFileSync('dist/data/' + name + '.json', 'utf8'));
const preview = read('repos_top');
const meta = read('meta');
const raw = read('repos');
const zh = read('desc_zh');
const changelogFixture = read('weekly_changelog');
assert.equal(preview.generated_at, meta.generated_at);
assert.equal(preview.v, meta.v);
assert.equal('topicsVocab' in preview, false);
assert.deepEqual(preview.fields, raw.fields);
const expectedPreviewRows = raw.rows
  .filter(row => !(row[8] & 1))
  .slice(0, 200)
  .map(row => Array.isArray(raw.topicsVocab)
    ? [...row.slice(0, 13), row[13].map(ti => raw.topicsVocab[ti]), ...row.slice(14)]
    : row);
assert.deepEqual(preview.rows, expectedPreviewRows);
const names = new Set(preview.rows.map(row => row[0].toLowerCase()));
assert.deepEqual(preview.descZhMap, Object.fromEntries(Object.entries(zh).filter(([name]) => names.has(name))));

const bundle = await build({
  entryPoints: ['src/data/loadCatalog.ts'], bundle: true, write: false, format: 'esm',
});
const {
  fetchCatalogData,
  fetchInitialCatalogData,
  fetchWeeklyChangelog,
  clearWeeklyChangelogCache,
} = await import('data:text/javascript;base64,' +
  Buffer.from(bundle.outputFiles[0].contents).toString('base64'));

// Keep one extra row in the "full" fixture to detect an accidental partial result.
raw.rows = raw.rows.slice(0, 201);
meta.total_repos = raw.rows.length;
const originalFetch = globalThis.fetch;
function start({
  prefix = preview,
  all = raw,
  descZh = zh,
  changelog = changelogFixture,
  enabled = true,
} = {}) {
  const requests = [];
  const shown = [];
  const controller = new AbortController();
  globalThis.fetch = async (url, { signal }) => {
    assert.equal(signal, controller.signal);
    requests.push(url);
    const data = {
      './data/meta.json': meta,
      './data/repos_top.json': prefix,
      './data/repos.json': all,
      './data/desc_zh.json': descZh,
      './data/weekly_changelog.json': changelog,
    }[url];
    if (!data) return { ok: false, status: 404 };
    return { ok: true, json: () => data };
  };
  const result = fetchCatalogData(
    controller.signal,
    enabled ? cat => shown.push({ rows: cat.repos.length, zhCount: Object.keys(cat.descZhMap).length }) : undefined,
  );
  return { requests, shown, controller, result };
}

try {
  // 1. Parallel boot: preview fires while both repos.json and desc_zh.json are still pending,
  //    with embedded Chinese descriptions, and zero weekly_changelog.json requests.
  const full = Promise.withResolvers();
  const slowZh = Promise.withResolvers();
  const first = start({ all: full.promise, descZh: slowZh.promise });
  await setImmediate();
  assert.equal(first.shown.length, 1);
  assert.equal(first.shown[0].rows, 200);
  assert.equal(first.shown[0].zhCount, Object.keys(preview.descZhMap).length);
  assert.ok(first.requests.includes('./data/meta.json'));
  assert.ok(first.requests.includes('./data/repos_top.json'));
  assert.ok(first.requests.includes('./data/repos.json'));
  assert.ok(first.requests.includes('./data/desc_zh.json'));
  assert.ok(!first.requests.includes('./data/weekly_changelog.json'));
  full.resolve(raw);
  slowZh.resolve(zh);
  assert.equal((await first.result).catalog.repos.length, 201);

  // 2. Stage 1 fetchInitialCatalogData must not request repos.json, desc_zh.json, or weekly_changelog.json.
  {
    const stage1Reqs = [];
    globalThis.fetch = async (url) => {
      stage1Reqs.push(url);
      if (url === './data/meta.json') return { ok: true, json: async () => meta };
      if (url === './data/repos_top.json') return { ok: true, json: async () => preview };
      throw new Error(`Unexpected Stage 1 request: ${url}`);
    };
    const stage1 = await fetchInitialCatalogData();
    assert.equal(stage1.isPartial, true);
    assert.equal(stage1.catalog.repos.length, 200);
    assert.deepEqual(stage1Reqs.sort(), ['./data/meta.json', './data/repos_top.json']);
  }

  // 3. Deep link skips repos_top.json and weekly_changelog.json.
  const deepLink = start({ enabled: false });
  await deepLink.result;
  assert.ok(!deepLink.requests.includes('./data/repos_top.json'));
  assert.ok(!deepLink.requests.includes('./data/weekly_changelog.json'));

  // 4. Missing, stale, or malformed preview falls back cleanly.
  for (const prefix of [null, { ...preview, generated_at: 'stale' }, { ...preview, rows: [null] }]) {
    const fallback = start({ prefix });
    assert.equal((await fallback.result).catalog.repos.length, 201);
    assert.deepEqual(fallback.shown, []);
  }

  // 5. Late preview after full catalog finishes is suppressed.
  const late = Promise.withResolvers();
  const fast = start({ prefix: late.promise });
  assert.equal((await fast.result).catalog.repos.length, 201);
  late.resolve(preview);
  await setImmediate();
  assert.deepEqual(fast.shown, []);

  // 6. Abort cancels cleanly without preview callback.
  const cancelled = start();
  cancelled.controller.abort();
  await assert.rejects(cancelled.result, { name: 'AbortError' });
  assert.deepEqual(cancelled.shown, []);

  // 7. Mismatched full payload throws; retry succeeds.
  const partial = start({ all: preview });
  await assert.rejects(partial.result, /do not match/);
  assert.equal((await start().result).catalog.repos.length, 201);

  // 8. Lazy weekly_changelog.json: fetches once, deduplicates concurrent calls, caches by generated_at,
  //    validates generated_at, handles 404, and aborts cleanly.
  {
    clearWeeklyChangelogCache();
    let weeklyFetches = 0;
    const gate = Promise.withResolvers();
    globalThis.fetch = async (url, { signal }) => {
      assert.equal(url, './data/weekly_changelog.json');
      weeklyFetches += 1;
      return new Promise((resolve, reject) => {
        signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')), { once: true });
        gate.promise.then(() => resolve({ ok: true, json: async () => changelogFixture }), reject);
      });
    };
    const [p1, p2] = [fetchWeeklyChangelog(meta), fetchWeeklyChangelog(meta)];
    gate.resolve();
    const [r1, r2] = await Promise.all([p1, p2]);
    assert.equal(weeklyFetches, 1);
    assert.equal(r1?.generated_at, meta.generated_at);
    assert.equal(r2?.generated_at, meta.generated_at);

    const r3 = await fetchWeeklyChangelog(meta);
    assert.equal(weeklyFetches, 1);
    assert.equal(r3?.generated_at, meta.generated_at);

    clearWeeklyChangelogCache();
    globalThis.fetch = async () => ({ ok: true, json: async () => ({ ...changelogFixture, generated_at: 'stale' }) });
    assert.equal(await fetchWeeklyChangelog(meta), null);

    clearWeeklyChangelogCache();
    globalThis.fetch = async () => ({ ok: false, status: 404 });
    assert.equal(await fetchWeeklyChangelog(meta), null);

    clearWeeklyChangelogCache();
    let abortedUnderlying = false;
    globalThis.fetch = async (_url, { signal }) => new Promise((_resolve, reject) => {
      signal?.addEventListener('abort', () => {
        abortedUnderlying = true;
        reject(new DOMException('Aborted', 'AbortError'));
      }, { once: true });
    });
    const ac = new AbortController();
    const pendingWeekly = fetchWeeklyChangelog(meta, ac.signal);
    ac.abort();
    await assert.rejects(pendingWeekly, { name: 'AbortError' });
    assert.equal(abortedUnderlying, true);
  }

  console.log('Catalog preview, parallel boot, fallback, race, cancellation, and lazy weekly changelog checks passed.');
} finally {
  clearWeeklyChangelogCache();
  globalThis.fetch = originalFetch;
}
