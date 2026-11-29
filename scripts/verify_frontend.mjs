import fs from 'node:fs';
import path from 'node:path';
import { performance } from 'node:perf_hooks';
import { pathToFileURL } from 'node:url';

const root = process.cwd();

async function importTsModule(relPath) {
  const absPath = path.join(root, relPath);
  try {
    return await import(pathToFileURL(absPath).href);
  } catch {
    // Fallback for Node versions without native TypeScript type-stripping
    const { transform } = await import('esbuild');
    const source = fs.readFileSync(absPath, 'utf8');
    const { code } = await transform(source, { loader: 'ts', format: 'esm' });
    const dataUrl = `data:text/javascript;base64,${Buffer.from(code, 'utf8').toString('base64')}`;
    return await import(dataUrl);
  }
}

const { hydrateCatalog } = await importTsModule('src/data/loadCatalog.ts');
const { DEFAULT_FILTERS, filterAndSortRepos } = await importTsModule('src/data/searchEngine.ts');

const metaPath = path.join(root, 'public/data/meta.json');
const reposPath = path.join(root, 'public/data/repos.json');

if (!fs.existsSync(metaPath) || !fs.existsSync(reposPath)) {
  console.error('FAIL: public/data/meta.json or public/data/repos.json is missing.');
  process.exit(1);
}

const meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));
const raw = JSON.parse(fs.readFileSync(reposPath, 'utf8'));

const tHydrate0 = performance.now();
const catalog = hydrateCatalog(meta, raw);
const hydrateMs = performance.now() - tHydrate0;

console.log(
  `Hydrated ${catalog.repos.length.toLocaleString()} repos (${meta.domains.length} domains, ${catalog.subcategories.length} subcategories) in ${hydrateMs.toFixed(2)} ms`
);

const failures = [];
const latencies = [];

function fail(msg) {
  failures.push(msg);
  console.error(`FAIL: ${msg}`);
}

function runQuery(label, patch) {
  const filters = { ...DEFAULT_FILTERS, ...patch };
  const t0 = performance.now();
  const hits = filterAndSortRepos(catalog, filters);
  const dt = performance.now() - t0;
  latencies.push({ label, dt, count: hits.length });
  console.log(`  [${label}] ${hits.length.toLocaleString()} hits in ${dt.toFixed(2)} ms`);
  if (dt >= 50) {
    fail(`Search latency >= 50ms for [${label}]: ${dt.toFixed(2)} ms`);
  }
  return { hits, dt };
}

// 0. Sanity: non-empty catalog & searchMetaLower populated on every repo
if (catalog.repos.length === 0) {
  fail('Catalog has 0 repositories');
}
const missingMeta = catalog.repos.filter((r) => !r.searchMetaLower || r.searchMetaLower.trim().length === 0).length;
if (missingMeta > 0) {
  fail(`${missingMeta} repos are missing pre-lowercased searchMetaLower`);
}

// 1. "plotium" must return BOTH nmrtist/plotium AND rohankishore/Plotium
const { hits: plotiumHits } = runQuery('q="plotium"', { q: 'plotium' });
const plotiumNames = new Set(plotiumHits.map((r) => r.fullNameLower));
if (!plotiumNames.has('nmrtist/plotium')) {
  fail('Searching "plotium" did not return nmrtist/plotium');
}
if (!plotiumNames.has('rohankishore/plotium')) {
  fail('Searching "plotium" did not return rohankishore/Plotium');
}

// 2. "nmr rust" must return nmrtist/plotium (even with zero GitHub topics)
const { hits: nmrRustHits } = runQuery('q="nmr rust"', { q: 'nmr rust' });
if (!nmrRustHits.some((r) => r.fullNameLower === 'nmrtist/plotium')) {
  fail('Searching "nmr rust" did not return nmrtist/plotium');
}

// 3. Bilingual Chinese search "核磁" must return NMR repos including nmrtist/plotium
const { hits: nmrZhHits } = runQuery('q="核磁"', { q: '核磁' });
if (nmrZhHits.length === 0) {
  fail('Searching "核磁" returned 0 repos');
}
if (!nmrZhHits.some((r) => r.fullNameLower === 'nmrtist/plotium')) {
  fail('Searching "核磁" did not include nmrtist/plotium');
}

// 4. Additional bilingual & abbreviation queries via searchMetaLower
for (const term of ['质谱', '电化学', '量子化学', 'xrd']) {
  const { hits } = runQuery(`q="${term}"`, { q: term });
  if (hits.length === 0) {
    fail(`Bilingual/domain search "${term}" returned 0 repos`);
  }
}

// 5. Niche Gems preset must include nmrtist/plotium
const { hits: nicheHits } = runQuery('preset="niche"', { preset: 'niche' });
if (nicheHits.length === 0) {
  fail('Niche Gems preset returned 0 repos');
}
if (!nicheHits.some((r) => r.fullNameLower === 'nmrtist/plotium')) {
  fail('Niche Gems preset did not include nmrtist/plotium');
}

// 6. All 14 domains must have matches
if (meta.domains.length !== 14) {
  fail(`Expected 14 domains in meta.json, found ${meta.domains.length}`);
}
let minDomainHits = Infinity;
let minDomainId = '';
for (const dom of meta.domains) {
  const t0 = performance.now();
  const hits = filterAndSortRepos(catalog, { ...DEFAULT_FILTERS, domain: dom.id });
  const dt = performance.now() - t0;
  latencies.push({ label: `domain=${dom.id}`, dt, count: hits.length });
  if (hits.length === 0) {
    fail(`Domain "${dom.id}" (${dom.name_en}) has 0 active matches`);
  }
  if (dt >= 50) {
    fail(`Domain filter latency >= 50ms for ${dom.id}: ${dt.toFixed(2)} ms`);
  }
  if (hits.length < minDomainHits) {
    minDomainHits = hits.length;
    minDomainId = dom.id;
  }
}
console.log(
  `  [all 14 domains] populated (smallest active domain: ${minDomainId} = ${minDomainHits.toLocaleString()} repos)`
);

const maxLatency = Math.max(...latencies.map((l) => l.dt));
const avgLatency = latencies.reduce((acc, l) => acc + l.dt, 0) / latencies.length;

console.log(
  `Latency summary across ${latencies.length} real queries: avg=${avgLatency.toFixed(2)} ms, max=${maxLatency.toFixed(2)} ms (limit < 50ms)`
);

if (failures.length > 0) {
  console.error(`\nFAILED: ${failures.length} frontend verification check(s) failed.`);
  process.exit(1);
}

console.log('PASS: Real frontend search engine, bilingual metadata, Niche Gems, 14 domains, and latency (<50ms) verified.');
