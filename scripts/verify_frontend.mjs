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
    // Fallback bundling relative TypeScript imports via esbuild
    const { build } = await import('esbuild');
    const res = await build({
      entryPoints: [absPath],
      bundle: true,
      write: false,
      format: 'esm',
      platform: 'neutral',
      mainFields: ['module', 'main'],
    });
    const code = res.outputFiles[0].text;
    const dataUrl = `data:text/javascript;base64,${Buffer.from(code, 'utf8').toString('base64')}`;
    return await import(dataUrl);
  }
}

const { fetchInitialCatalogData, hydrateCatalog } = await importTsModule('src/data/loadCatalog.ts');
const { DEFAULT_FILTERS, exportReposAsCsv, filterAndSortRepos, findSimilarRepos } = await importTsModule('src/data/searchEngine.ts');
const { getBilingualDescription } = await importTsModule('src/data/bilingualDesc.ts');
const { fastHttpUrl, safeGitCloneUrl, safeHttpUrl, safeInstallCmd } = await importTsModule('src/data/safeUrl.ts');
const { computeInsightsAnalytics, resolveInsightsAnalytics } = await importTsModule('src/data/insightsAnalytics.ts');

const metaPath = path.join(root, 'public/data/meta.json');
const reposPath = path.join(root, 'public/data/repos.json');
const reposTopPath = path.join(root, 'public/data/repos_top.json');
const descZhPath = path.join(root, 'public/data/desc_zh.json');

if (!fs.existsSync(metaPath) || !fs.existsSync(reposPath) || !fs.existsSync(reposTopPath) || !fs.existsSync(descZhPath)) {
  console.error('FAIL: public/data/meta.json, repos.json, repos_top.json, or desc_zh.json is missing.');
  process.exit(1);
}

const meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));
const raw = JSON.parse(fs.readFileSync(reposPath, 'utf8'));
const rawTopText = fs.readFileSync(reposTopPath, 'utf8');
const descZhMap = JSON.parse(fs.readFileSync(descZhPath, 'utf8'));

const failures = [];
const latencies = [];

function fail(msg) {
  failures.push(msg);
  console.error(`FAIL: ${msg}`);
}

// 0a. Backward-compatibility check: 18-column v1 row without meta.platforms
{
  const v1Meta = { ...meta };
  delete v1Meta.platforms;
  const v1Row = Array.isArray(raw.rows[0]) ? raw.rows[0].slice(0, 18) : ['org/demo', 'desc', 10, 1, 0, 0, 5, '2025-01-01', 0, 0, 1, [], 1, [], '', '', 0, 50];
  const v1Cat = hydrateCatalog(v1Meta, { v: 1, fields: [], rows: [v1Row] });
  const r0 = v1Cat.repos[0];
  if (!r0 || r0.platformId !== 'github' || r0.isNonGithub !== false || !r0.url.startsWith('https://github.com/')) {
    fail('v1 18-column backward compatibility hydration failed');
  }
}

// 0a2. topicsVocab unit & regression checks (indexed rows, legacy raw string rows, out-of-bounds guards)
{
  const vocab = ['Python', 'Cheminformatics', 'RDKit'];
  const baseRow = [
    'org/topics-test', 'Sample desc', 42, 5, 0, 0, 3, '2025-01-01',
    0, 0, 1, [], 1, [0, 1, 2], '', '', 0, 80, 0, '', '',
  ];
  const rawStringRow = [...baseRow];
  rawStringRow[13] = ['Python', 'Cheminformatics', 'RDKit'];
  const oobRow = [...baseRow];
  oobRow[0] = 'org/topics-oob';
  oobRow[13] = [-1, 0, 3, 999, 1.5, null, 'Fallback-Tag', 2];

  const indexedCat = hydrateCatalog(meta, { v: 2, fields: raw.fields, topicsVocab: vocab, rows: [baseRow, oobRow] }, {});
  const legacyCat = hydrateCatalog(meta, { v: 2, fields: raw.fields, rows: [rawStringRow] }, {});

  const idxRec = indexedCat.repos[0];
  const legRec = legacyCat.repos[0];
  if (JSON.stringify(idxRec.topics) !== JSON.stringify(legRec.topics) || idxRec.topicsLower !== legRec.topicsLower) {
    fail(`topicsVocab parity mismatch: indexed=${JSON.stringify(idxRec.topics)} vs legacy=${JSON.stringify(legRec.topics)}`);
  }
  const oobRec = indexedCat.repos[1];
  if (JSON.stringify(oobRec.topics) !== JSON.stringify(['Python', 'Fallback-Tag', 'RDKit']) || oobRec.topicsLower !== 'python fallback-tag rdkit') {
    fail(`topicsVocab out-of-bounds guard failed: got ${JSON.stringify(oobRec.topics)} (${oobRec.topicsLower})`);
  }
  if (!Array.isArray(raw.topicsVocab) || raw.topicsVocab.length === 0) {
    fail('Regression: public/data/repos.json is missing non-empty topicsVocab');
  } else {
    const sampleWithTopics = raw.rows.find((row) => Array.isArray(row[13]) && row[13].length > 0);
    if (!sampleWithTopics || typeof sampleWithTopics[13][0] !== 'number') {
      fail('Regression: public/data/repos.json column 13 reverted to raw topic strings');
    }
  }
  console.log('  [topicsVocab] Indexed decoding, legacy fallback, out-of-bounds guards, and regression check passed');
}

// 0b. Hydrate Stage 1 shard (repos_top.json) and measure parse + hydration latency
const tStage1Start = performance.now();
const rawTop = JSON.parse(rawTopText);
const stage1Catalog = hydrateCatalog(meta, rawTop, descZhMap);
const stage1Ms = performance.now() - tStage1Start;
console.log(
  `Hydrated Stage 1 shard (repos_top.json): ${stage1Catalog.repos.length} rows in ${stage1Ms.toFixed(2)} ms (limit < 50ms)`
);
if (stage1Catalog.repos.length !== 200) {
  fail(`Expected 200 rows in repos_top.json, got ${stage1Catalog.repos.length}`);
}
if (stage1Ms >= 50) {
  fail(`Stage 1 parse + hydration latency >= 50ms: ${stage1Ms.toFixed(2)} ms`);
}

// 0c. Hydrate real v2 catalog with curated desc_zh.json
const tHydrate0 = performance.now();
const catalog = hydrateCatalog(meta, raw, descZhMap);
const hydrateMs = performance.now() - tHydrate0;

// 0d. Verify exact row parity between Stage 1 page 1 and full-catalog page 1 under DEFAULT_FILTERS
{
  const stage1DefaultHits = filterAndSortRepos(stage1Catalog, DEFAULT_FILTERS);
  const fullDefaultHits = filterAndSortRepos(catalog, DEFAULT_FILTERS);
  for (const pageSize of [30, 60, 100]) {
    const s1Slice = stage1DefaultHits.slice(0, pageSize);
    const fullSlice = fullDefaultHits.slice(0, pageSize);
    if (s1Slice.length !== pageSize || fullSlice.length !== pageSize) {
      fail(`Unexpected page 1 length for pageSize=${pageSize}: stage1=${s1Slice.length}, full=${fullSlice.length}`);
    } else {
      const mismatchIdx = s1Slice.findIndex(
        (r, idx) =>
          r.fullNameLower !== fullSlice[idx].fullNameLower ||
          r.stars !== fullSlice[idx].stars ||
          r.quality !== fullSlice[idx].quality ||
          r.platformId !== fullSlice[idx].platformId
      );
      if (mismatchIdx !== -1) {
        fail(
          `Stage 1 vs full-catalog page 1 mismatch at index ${mismatchIdx} (pageSize=${pageSize}): ` +
            `${s1Slice[mismatchIdx].fullName} != ${fullSlice[mismatchIdx].fullName}`
        );
      }
    }
  }
  console.log('  [stage1-parity] Stage 1 page 1 matches full-catalog page 1 exactly for pageSize 30/60/100');
}

// 0e. Regression test: Stage 1 loader must NOT fetch repos.json, and must fall back cleanly on 404
{
  const origFetch = globalThis.fetch;
  const requestedUrls = [];
  const makeJsonResp = (obj) => ({ ok: true, status: 200, json: async () => obj });
  try {
    globalThis.fetch = async (url) => {
      const s = String(url);
      requestedUrls.push(s);
      if (s.endsWith('meta.json')) return makeJsonResp(meta);
      if (s.endsWith('repos_top.json')) return makeJsonResp(rawTop);
      if (s.endsWith('weekly_changelog.json')) return { ok: false, status: 404, json: async () => null };
      if (s.endsWith('desc_zh.json')) return makeJsonResp(descZhMap);
      if (s.endsWith('repos.json')) {
        throw new Error('Stage 1 must not request full repos.json when repos_top.json is available');
      }
      return { ok: false, status: 404, json: async () => null };
    };
    const stage1Result = await fetchInitialCatalogData();
    if (!stage1Result.isPartial || stage1Result.catalog.repos.length !== 200) {
      fail(`Expected Stage 1 isPartial=true with 200 rows, got isPartial=${stage1Result.isPartial}, rows=${stage1Result.catalog.repos.length}`);
    }
    if (requestedUrls.some((u) => u.endsWith('repos.json'))) {
      fail('Stage 1 fetchInitialCatalogData requested repos.json despite repos_top.json being available');
    }
    if (requestedUrls.some((u) => u.endsWith('weekly_changelog.json') || u.endsWith('desc_zh.json'))) {
      fail(`Stage 1 fetchInitialCatalogData must not block on weekly_changelog.json or desc_zh.json (got ${requestedUrls.join(', ')})`);
    }

    const fallbackUrls = [];
    const miniFull = { v: raw.v, fields: raw.fields, topicsVocab: raw.topicsVocab, rows: raw.rows.slice(0, 50) };
    globalThis.fetch = async (url) => {
      const s = String(url);
      fallbackUrls.push(s);
      if (s.endsWith('meta.json')) return makeJsonResp({ ...meta, total_repos: miniFull.rows.length });
      if (s.endsWith('repos_top.json')) return { ok: false, status: 404, json: async () => null };
      if (s.endsWith('weekly_changelog.json')) return { ok: false, status: 404, json: async () => null };
      if (s.endsWith('desc_zh.json')) return makeJsonResp(descZhMap);
      if (s.endsWith('repos.json')) return makeJsonResp(miniFull);
      return { ok: false, status: 404, json: async () => null };
    };
    const fallbackResult = await fetchInitialCatalogData();
    if (fallbackResult.isPartial || fallbackResult.catalog.repos.length !== 50 || !fallbackUrls.some((u) => u.endsWith('repos.json'))) {
      fail('Stage 1 404 fallback to repos.json failed');
    }
    console.log('  [stage1-loader] Stage 1 avoids repos.json and falls back cleanly on 404');
  } finally {
    globalThis.fetch = origFetch;
  }
}

const populatedPlatforms = catalog.platforms.filter((p) => p.count > 0);
console.log(
  `Hydrated v${raw.v || 1} catalog: ${catalog.repos.length.toLocaleString()} entries (${populatedPlatforms.length}/${catalog.platforms.length} populated platforms, ${meta.domains.length} domains, ${catalog.subcategories.length} subcategories) in ${hydrateMs.toFixed(2)} ms`
);

function runQuery(label, patch) {
  const filters = { ...DEFAULT_FILTERS, ...patch };
  const t0 = performance.now();
  const hits = filterAndSortRepos(catalog, filters);
  const dt = performance.now() - t0;
  latencies.push({ label, dt, count: hits.length });
  console.log(`  [${label}] ${hits.length.toLocaleString()} hits in ${dt.toFixed(2)} ms`);
  if (dt >= 60) {
    fail(`Search latency >= 60ms for [${label}]: ${dt.toFixed(2)} ms`);
  }
  return { hits, dt };
}

// 1. Catalog & v2 hydration integrity
if (catalog.repos.length === 0) {
  fail('Catalog has 0 repositories');
}
if (!Array.isArray(meta.platforms) || meta.platforms.length < 10) {
  fail(`Expected >= 10 platforms in meta.platforms, found ${meta.platforms?.length ?? 0}`);
}
if (populatedPlatforms.length < 10) {
  fail(`Expected >= 10 populated platforms, found ${populatedPlatforms.length}`);
}
const missingMeta = catalog.repos.filter((r) => !r.searchMetaLower || r.searchMetaLower.trim().length === 0).length;
if (missingMeta > 0) {
  fail(`${missingMeta} entries are missing pre-lowercased searchMetaLower`);
}
const missingUrl = catalog.repos.filter((r) => !r.url || !r.url.startsWith('http')).length;
if (missingUrl > 0) {
  fail(`${missingUrl} entries are missing valid http(s) url after hydration`);
}

// 2. "plotium" must return BOTH nmrtist/plotium AND rohankishore/Plotium
const { hits: plotiumHits } = runQuery('q="plotium"', { q: 'plotium' });
const plotiumNames = new Set(plotiumHits.map((r) => r.fullNameLower));
if (!plotiumNames.has('nmrtist/plotium')) {
  fail('Searching "plotium" did not return nmrtist/plotium');
}
if (!plotiumNames.has('rohankishore/plotium')) {
  fail('Searching "plotium" did not return rohankishore/Plotium');
}

// 3. "nmr rust" must return nmrtist/plotium
const { hits: nmrRustHits } = runQuery('q="nmr rust"', { q: 'nmr rust' });
if (!nmrRustHits.some((r) => r.fullNameLower === 'nmrtist/plotium')) {
  fail('Searching "nmr rust" did not return nmrtist/plotium');
}

// 4. Bilingual Chinese search "核磁" must return NMR repos incl. nmrtist/plotium
const { hits: nmrZhHits } = runQuery('q="核磁"', { q: '核磁' });
if (nmrZhHits.length === 0) {
  fail('Searching "核磁" returned 0 repos');
}
if (!nmrZhHits.some((r) => r.fullNameLower === 'nmrtist/plotium')) {
  fail('Searching "核磁" did not include nmrtist/plotium');
}

// 5. Additional bilingual & abbreviation queries
for (const term of ['质谱', '电化学', '量子化学', 'xrd']) {
  const { hits } = runQuery(`q="${term}"`, { q: term });
  if (hits.length === 0) {
    fail(`Bilingual/domain search "${term}" returned 0 repos`);
  }
}

// 6. Multi-platform benchmarks: gitlab (ase), xcms, ChemoSpec, Multiwfn, zenodo, huggingface
const { hits: gitlabHits } = runQuery('q="gitlab"', { q: 'gitlab' });
const hasGitlabAse = gitlabHits.some(
  (r) =>
    r.platformId === 'gitlab' &&
    (r.fullNameLower === 'ase/ase' ||
      r.fullNameLower.endsWith('/ase') ||
      r.fullNameLower === 'ase' ||
      r.url.toLowerCase().includes('gitlab.com/ase/ase'))
);
if (!hasGitlabAse) {
  fail('Searching "gitlab" did not return ASE on GitLab');
}

const { hits: xcmsHits } = runQuery('q="xcms"', { q: 'xcms' });
if (!xcmsHits.some((r) => r.fullNameLower.includes('xcms'))) {
  fail('Searching "xcms" did not return xcms');
}

const { hits: chemospecHits } = runQuery('q="ChemoSpec"', { q: 'ChemoSpec' });
if (!chemospecHits.some((r) => r.fullNameLower.includes('chemospec'))) {
  fail('Searching "ChemoSpec" did not return ChemoSpec');
}

const { hits: multiwfnHits } = runQuery('q="Multiwfn"', { q: 'Multiwfn' });
if (!multiwfnHits.some((r) => r.fullNameLower.includes('multiwfn'))) {
  fail('Searching "Multiwfn" did not return Multiwfn');
}

const { hits: zenodoHits } = runQuery('q="zenodo"', { q: 'zenodo' });
if (!zenodoHits.some((r) => r.platformId === 'zenodo')) {
  fail('Searching "zenodo" did not return Zenodo entries');
}

const { hits: hfHits } = runQuery('q="huggingface"', { q: 'huggingface' });
if (!hfHits.some((r) => r.platformId === 'huggingface')) {
  fail('Searching "huggingface" did not return Hugging Face entries');
}

// 7. Quick Presets: Niche Gems & Beyond GitHub
const { hits: nicheHits } = runQuery('preset="niche"', { preset: 'niche' });
if (nicheHits.length === 0 || !nicheHits.some((r) => r.fullNameLower === 'nmrtist/plotium')) {
  fail('Niche Gems preset missing nmrtist/plotium');
}

const { hits: beyondHits } = runQuery('preset="beyond-github"', { preset: 'beyond-github' });
if (beyondHits.length === 0) {
  fail('Beyond GitHub preset returned 0 entries');
}
const nonGhPlatformsInHits = new Set(beyondHits.map((r) => r.platformId));
if (beyondHits.some((r) => !r.isNonGithub || r.platformId === 'github')) {
  fail('Beyond GitHub preset leaked GitHub entries');
}
if (nonGhPlatformsInHits.size < 9) {
  fail(`Expected >= 9 non-GitHub platforms in beyond-github preset, got ${nonGhPlatformsInHits.size}`);
}
console.log(`  [beyond-github platforms] ${nonGhPlatformsInHits.size} non-GitHub platforms active`);

// 8. Platform facet filter
const { hits: platGitlabHits } = runQuery('platform="gitlab"', { platform: 'gitlab' });
if (platGitlabHits.length === 0 || platGitlabHits.some((r) => r.platformId !== 'gitlab')) {
  fail('Platform filter "gitlab" failed');
}

// 9. All 14 domains must have matches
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
  if (dt >= 60) {
    fail(`Domain filter latency >= 60ms for ${dom.id}: ${dt.toFixed(2)} ms`);
  }
  if (hits.length < minDomainHits) {
    minDomainHits = hits.length;
    minDomainId = dom.id;
  }
}
console.log(
  `  [all 14 domains] populated (smallest active domain: ${minDomainId} = ${minDomainHits.toLocaleString()} entries)`
);

const maxLatency = Math.max(...latencies.map((l) => l.dt));
const avgLatency = latencies.reduce((acc, l) => acc + l.dt, 0) / latencies.length;

console.log(
  `Latency summary across ${latencies.length} real queries: avg=${avgLatency.toFixed(2)} ms, max=${maxLatency.toFixed(2)} ms (limit < 60ms)`
);

// 7. Bilingual description engine check (curated + synthesized long-tail)
for (const slug of ['nmrtist/plotium', 'rohankishore/plotium', 'gitlab:ase/ase', 'academic:multiwfn']) {
  const rec = catalog.repos.find((r) => r.fullNameLower === slug);
  if (!rec) {
    fail(`Missing bilingual check repo: ${slug}`);
  } else {
    const bi = getBilingualDescription(rec, catalog, catalog.descZhMap);
    if (!/[\u4e00-\u9fff]/.test(bi.zh) || !bi.en) {
      fail(`Bilingual description invalid for ${slug}: zh=${bi.zh}`);
    }
  }
}
const uncurated = catalog.repos.find((r) => !descZhMap[r.fullNameLower] && r.desc.length > 10);
if (!uncurated) {
  fail('Could not find uncurated long-tail repo for bilingual synthesis test');
} else {
  const biLong = getBilingualDescription(uncurated, catalog, catalog.descZhMap);
  if (!/[\u4e00-\u9fff]/.test(biLong.zh)) {
    fail(`Synthesized Chinese description failed for ${uncurated.fullName}`);
  }
  console.log(`  [bilingual sample] ${uncurated.fullName} -> ${biLong.zh}`);
}

// 10. Structured search operators & bilingual synonym expansion
const { hits: opLangStarsHits } = runQuery('q="lang:python stars:>500"', { q: 'lang:python stars:>500' });
if (
  opLangStarsHits.length === 0 ||
  opLangStarsHits.some((r) => r.langLower !== 'python' || r.stars <= 500)
) {
  fail('Operator query lang:python stars:>500 returned invalid records');
}

const { hits: opLicHits } = runQuery('q="license:mit"', { q: 'license:mit' });
if (opLicHits.length === 0 || opLicHits.some((r) => !r.licenseLower.includes('mit'))) {
  fail('Operator query license:mit returned invalid records');
}

const { hits: opNegHits } = runQuery('q="rdkit -awesome -archived"', {
  q: 'rdkit -awesome -archived',
  hideArchived: false,
});
if (opNegHits.length === 0 || opNegHits.some((r) => r.isArchived || r.fullNameLower.includes('awesome'))) {
  fail('Negation operator -awesome -archived leaked excluded entries');
}

const { hits: opPlatHits } = runQuery('q="platform:gitlab ase"', { q: 'platform:gitlab ase' });
if (!opPlatHits.some((r) => r.platformId === 'gitlab')) {
  fail('Operator query platform:gitlab ase missed GitLab entries');
}

for (const zhQ of ['核磁', '机器学习势', '电池', '逆合成']) {
  const { hits: synHits } = runQuery(`zh-synonym="${zhQ}"`, { q: zhQ });
  if (synHits.length === 0) {
    fail(`Bilingual synonym query "${zhQ}" returned 0 hits`);
  }
}

// 11. safeHttpUrl hardening edge cases
const safeOk = safeHttpUrl('https://rdkit.org/docs/') === 'https://rdkit.org/docs/';
const safeLocal = safeHttpUrl('http://localhost:3000/app') === 'http://localhost:3000/app';
const safeBadJs = safeHttpUrl('javascript:alert(1)') === '';
const safeBadProtoRel = safeHttpUrl('//evil.example.com') === '';
const safeBadAuth = safeHttpUrl('https://user:pass@example.com') === '';
const safeBadNoDot = safeHttpUrl('https://invalidhost/path') === '';
const safeBadSpace = safeHttpUrl('http://bad url.com') === '';
const safeBadTag = safeHttpUrl('<script>alert(1)</script>') === '';
const safeSiciDoi = safeHttpUrl('https://doi.org/10.1002/(sici)1096-987x(199803)19:4<377::aid-jcc1>3.0.co;2-p').startsWith('https://doi.org/10.1002/');
if (!safeOk || !safeLocal || !safeBadJs || !safeBadProtoRel || !safeBadAuth || !safeBadNoDot || !safeBadSpace || !safeBadTag || !safeSiciDoi) {
  fail('safeHttpUrl security/sanitization edge check failed');
}

// 11b. fastHttpUrl & hydration fallback / boundary sanitization regression checks
{
  const fastOk = fastHttpUrl('https://rdkit.org/docs/') === 'https://rdkit.org/docs/';
  const fastSchemeless = fastHttpUrl('example.org/docs') === 'https://example.org/docs';
  const fastBadJs = fastHttpUrl('javascript:alert(1)') === '';
  const fastBadSpace = fastHttpUrl('http://bad url.com') === '';
  if (!fastOk || !fastSchemeless || !fastBadJs || !fastBadSpace) {
    fail('fastHttpUrl prefix/fallback check failed');
  }

  const regRows = [
    ['org/bad-js', 'desc', 10, 1, 0, 0, 5, '2025-01-01', 0, 0, 1, [], 1, [], 'https://example.org/home', '', 0, 50, 0, 'javascript:alert(1)', ''],
    ['org/bad-space', 'desc', 10, 1, 0, 0, 5, '2025-01-01', 0, 0, 1, [], 1, [], '', '', 0, 50, 0, 'http://bad url.com', ''],
    ['gitlab:org/bad-non-gh', 'desc', 10, 1, 0, 0, 5, '2025-01-01', 32, 0, 1, [], 1, [], 'https://example.org/project', '', 0, 50, 1, 'javascript:alert(1)', ''],
    ['org/cred-url', 'desc', 10, 1, 0, 0, 5, '2025-01-01', 0, 0, 1, [], 1, [], 'https://user:pass@example.com/home', '', 0, 50, 0, 'https://user:pass@example.com/repo', ''],
  ];
  const regCat = hydrateCatalog(meta, { v: 2, fields: [], rows: regRows });
  const [rBadJs, rBadSpace, rBadNonGh, rCred] = regCat.repos;
  if (rBadJs.url !== 'https://github.com/org/bad-js') {
    fail(`Malformed GitHub rawUrl (javascript:) did not fall back to GitHub URL: got ${rBadJs.url}`);
  }
  if (rBadSpace.url !== 'https://github.com/org/bad-space') {
    fail(`Malformed GitHub rawUrl (whitespace) did not fall back to GitHub URL: got ${rBadSpace.url}`);
  }
  if (rBadNonGh.url !== 'https://example.org/project') {
    fail(`Malformed non-GitHub rawUrl did not fall back to homepage: got ${rBadNonGh.url}`);
  }
  if (safeHttpUrl(rCred.url) !== '' || safeHttpUrl(rCred.homepage) !== '') {
    fail('Unsafe credential URLs were not stripped by safeHttpUrl at output boundary');
  }
  const csvLines = exportReposAsCsv(regCat, [rCred]).split('\r\n');
  if (!csvLines[1] || !csvLines[1].startsWith('"org/cred-url","github","",')) {
    fail(`exportReposAsCsv did not strip unsafe credential URL: ${csvLines[1]}`);
  }
}

// 12. safeInstallCmd, safeGitCloneUrl, hydrateCatalog, and RepoDrawer command injection checks
{
  const poisonedCmds = [
    'pip install demo-pkg\necho INERT_MARKER_NEWLINE',
    'pip install demo-pkg\recho INERT_MARKER_CR',
    'pip install demo-pkg; echo INERT_MARKER_SEMI',
    'pip install demo-pkg && echo INERT_MARKER_AND',
    'pip install demo-pkg | cat',
    'pip install `whoami`',
    'pip install $(id)',
    'pip install demo-pkg > /tmp/out',
    'pip install demo-pkg < /etc/passwd',
    'pip install demo-pkg\\necho evil',
    'git clone https://gitlab.example.org/org/repo.git;echo_INERT_MARKER_SEMI',
    'julia -e \'using Pkg; Pkg.add("Molly"); run(`id`)\'',
    'bash -c "echo evil"',
    'pip install --index-url https://example.invalid/simple inert-pkg',
    'pip install inert-pkg --extra-index-url https://example.invalid/simple',
    'install.packages("inert", message("INERT_MARKER"))',
    'BiocManager::install("inert", update = FALSE)',
    'Pkg.add("inert"), println("INERT_MARKER")',
    'gem install inert -s https://example.invalid',
    'curl -O https://example.invalid/payload.sh',
    'hf download org/repo --local-dir /tmp/evil',
    'npm install --registry=https://example.invalid inert',
  ];
  for (const bad of poisonedCmds) {
    if (safeInstallCmd(bad) !== '') {
      fail(`safeInstallCmd accepted poisoned input: ${JSON.stringify(bad)}`);
    }
  }
  const safeCmds = [
    'pip install pysam',
    'pip install pysam --index-url https://pypi.org/simple',
    'conda install -c bioconda samtools',
    'gem install bio -s https://gem.coop',
    'hf download org/dataset --repo-type dataset',
    'nextflow run nf-core/rnaseq -profile docker -r 3.14.0',
    'shed-tools install --name fastqc --owner devteam',
    'install.packages("quanteda")',
    'BiocManager::install("DESeq2")',
    'Pkg.add("Molly")',
    'git clone https://gitlab.cern.ch/lhcb/Moore.git',
    'julia -e \'using Pkg; Pkg.add("Molly")\'',
    'DOI: 10.1021/acs.jcim.3c00100',
  ];
  for (const good of safeCmds) {
    if (safeInstallCmd(good) !== good) {
      fail(`safeInstallCmd rejected legitimate input: ${JSON.stringify(good)}`);
    }
  }

  const badCloneUrls = [
    'https://gitlab.example.org/biolab/seq-tool;echo_INERT_MARKER_URL',
    'https://gitlab.example.org/biolab/seq-tool&id',
    'https://gitlab.example.org/biolab/seq-tool|sh',
    'https://gitlab.example.org/biolab/$(id)',
    'https://gitlab.example.org/biolab/`id`',
    'https://gitlab.example.org/biolab/repo "extra"',
    'http://gitlab.example.org/biolab/seq-tool',
  ];
  for (const badUrl of badCloneUrls) {
    if (safeGitCloneUrl(badUrl) !== '') {
      fail(`safeGitCloneUrl accepted unsafe URL: ${JSON.stringify(badUrl)}`);
    }
  }
  if (safeGitCloneUrl('https://gitlab.cern.ch/lhcb/Moore/') !== 'https://gitlab.cern.ch/lhcb/Moore.git') {
    fail('safeGitCloneUrl failed on legitimate HTTPS GitLab URL');
  }

  // hydrateCatalog must clear poisoned row[20]
  const sampleRow = [...(raw.rows.find((row) => Number(row[18] || 0) !== 0) || raw.rows[0])];
  sampleRow[20] = 'pip install demo-pkg\necho INERT_MARKER_HYDRATE';
  const hydratedBad = hydrateCatalog(meta, { v: 2, fields: raw.fields, rows: [sampleRow] }, {});
  if (hydratedBad.repos[0]?.installCmd !== '') {
    fail(`hydrateCatalog leaked unsafe installCmd: ${JSON.stringify(hydratedBad.repos[0]?.installCmd)}`);
  }

  // RepoDrawer must omit unsafe installCmd and unsafe GitLab clone URLs
  const { build } = await import('esbuild');
  const tmpDrawerFile = path.join(root, `node_modules/.verify-repo-drawer-${process.pid}.mjs`);
  await build({
    entryPoints: [path.join(root, 'src/components/RepoDrawer.tsx')],
    bundle: true,
    outfile: tmpDrawerFile,
    format: 'esm',
    platform: 'node',
    jsx: 'automatic',
    alias: { '@': path.join(root, 'src') },
    external: ['react', 'react-dom', 'react/jsx-runtime', 'lucide-react'],
  });
  let RepoDrawer;
  try {
    ({ RepoDrawer } = await import(pathToFileURL(tmpDrawerFile).href));
  } finally {
    fs.rmSync(tmpDrawerFile, { force: true });
  }
  const React = await import('react');
  const ReactDOMServer = await import('react-dom/server');

  const baseRepo = catalog.repos.find((r) => r.isNonGithub) || catalog.repos[0];
  const poisonedCmdRepo = {
    ...baseRepo,
    isNonGithub: true,
    platformId: 'conda-pypi',
    installCmd: 'pip install demo-pkg\necho INERT_MARKER_DRAWER_CMD',
  };
  const htmlBadCmd = ReactDOMServer.renderToStaticMarkup(
    React.createElement(RepoDrawer, {
      repo: poisonedCmdRepo,
      catalog,
      lang: 'en',
      onClose: () => {},
      onInspect: () => {},
      onSelectDomain: () => {},
    })
  );
  if (htmlBadCmd.includes('INERT_MARKER_DRAWER_CMD')) {
    fail('RepoDrawer rendered unsafe installCmd');
  }

  const poisonedGitlabRepo = {
    ...baseRepo,
    isNonGithub: true,
    platformId: 'gitlab',
    installCmd: '',
    url: 'https://gitlab.example.org/biolab/seq-tool;echo_INERT_MARKER_URL',
  };
  const htmlBadGitlab = ReactDOMServer.renderToStaticMarkup(
    React.createElement(RepoDrawer, {
      repo: poisonedGitlabRepo,
      catalog,
      lang: 'en',
      onClose: () => {},
      onInspect: () => {},
      onSelectDomain: () => {},
    })
  );
  if (htmlBadGitlab.includes('git clone')) {
    fail('RepoDrawer rendered unsafe GitLab fallback git clone URL');
  }

  const safeGitlabRepo = {
    ...baseRepo,
    isNonGithub: true,
    platformId: 'gitlab',
    installCmd: '',
    url: 'https://gitlab.cern.ch/lhcb/Moore',
  };
  const htmlSafeGitlab = ReactDOMServer.renderToStaticMarkup(
    React.createElement(RepoDrawer, {
      repo: safeGitlabRepo,
      catalog,
      lang: 'en',
      onClose: () => {},
      onInspect: () => {},
      onSelectDomain: () => {},
    })
  );
  if (!htmlSafeGitlab.includes('git clone https://gitlab.cern.ch/lhcb/Moore.git')) {
    fail('RepoDrawer omitted legitimate GitLab fallback git clone command');
  }
}

// 12. BCP 47 lang attributes and localized RepoDrawer labels
try {
  const { verifyLangAttributes } = await import('./verify_lang_attrs.mjs');
  await verifyLangAttributes();
} catch (err) {
  fail(err instanceof Error ? err.message : String(err));
}

// 12. Precomputed meta.insights parity and latency guardrails
if (!meta.insights || typeof meta.insights !== 'object') {
  fail('meta.insights is missing from public/data/meta.json');
} else {
  // Warm V8 JIT before measuring so timings reflect algorithm speed rather than bytecode tier-up
  const warmupSlice = catalog.repos.slice(0, Math.min(2000, catalog.repos.length));
  computeInsightsAnalytics(warmupSlice);
  resolveInsightsAnalytics(meta, catalog.repos);

  const tPre0 = performance.now();
  const precomputed = resolveInsightsAnalytics(meta, catalog.repos);
  const preMs = performance.now() - tPre0;

  const metaWithoutInsights = { ...meta };
  delete metaWithoutInsights.insights;

  let fallback = null;
  let coldMs = Infinity;
  let lastColdRepos = null;
  for (let run = 0; run < 3; run++) {
    const coldRepos = catalog.repos.slice();
    const tCold0 = performance.now();
    const res = resolveInsightsAnalytics(metaWithoutInsights, coldRepos);
    const dt = performance.now() - tCold0;
    if (dt < coldMs) coldMs = dt;
    fallback = res;
    lastColdRepos = coldRepos;
  }

  const tWarm0 = performance.now();
  const warm = resolveInsightsAnalytics(metaWithoutInsights, lastColdRepos);
  const warmMs = performance.now() - tWarm0;

  const direct = computeInsightsAnalytics(lastColdRepos);

  console.log(
    `  [insights analytics] precomputed=${preMs.toFixed(4)} ms (<1ms), coldFallback=${coldMs.toFixed(2)} ms (<60ms), warmFallback=${warmMs.toFixed(4)} ms (<1ms)`
  );

  if (preMs >= 1) {
    fail(`Precomputed meta.insights resolution took ${preMs.toFixed(4)} ms (limit < 1 ms)`);
  }
  if (coldMs >= 60) {
    fail(`Cold fallback computeInsightsAnalytics took ${coldMs.toFixed(2)} ms (limit < 60 ms)`);
  }
  if (warmMs >= 1 || warm !== fallback || direct !== fallback) {
    fail(`WeakMap-cached fallback resolution failed (warmMs=${warmMs.toFixed(4)} ms)`);
  }

  const scalarKeys = [
    'gini',
    'top1Share',
    'nichePct',
    'maxBin',
    'meanQ',
    'medianQ',
    'licensedPct',
    'identifiedLangPct',
    'validHomepagePct',
    'multiChannelPct',
    'beyondGithubPct',
    'active365Pct',
  ];
  for (const key of scalarKeys) {
    const a = precomputed[key];
    const b = fallback[key];
    if (typeof a !== 'number' || typeof b !== 'number' || Math.abs(a - b) > 1e-9) {
      fail(`meta.insights.${key} mismatch: precomputed=${a}, fallback=${b}`);
    }
  }
  if (
    !Array.isArray(precomputed.bins) ||
    precomputed.bins.length !== fallback.bins.length ||
    precomputed.bins.some((v, idx) => v !== fallback.bins[idx])
  ) {
    fail(`meta.insights.bins mismatch: precomputed=${JSON.stringify(precomputed.bins)}, fallback=${JSON.stringify(fallback.bins)}`);
  }
  if (
    !Array.isArray(precomputed.lorenzPts) ||
    precomputed.lorenzPts.length !== fallback.lorenzPts.length ||
    precomputed.lorenzPts.some(
      (pt, idx) =>
        Math.abs(pt[0] - fallback.lorenzPts[idx][0]) > 1e-9 ||
        Math.abs(pt[1] - fallback.lorenzPts[idx][1]) > 1e-9
    )
  ) {
    fail('meta.insights.lorenzPts diverged from fallback computation');
  }
}

// 16. findSimilarRepos posting-list & bounded top-K parity + edge cases
{
  const bruteForceSimilar = (cat, target, limit = 6) => {
    if (!Number.isFinite(limit) || limit < 1) return [];
    const cap = Math.floor(limit);
    const targetSubSet = new Set(target.subIdxs);
    const scored = [];
    for (const r of cat.repos) {
      if (r.id === target.id) continue;
      let sim = 0;
      if (r.primaryDomIdx === target.primaryDomIdx) sim += 3;
      for (const s of r.subIdxs) {
        if (targetSubSet.has(s)) sim += 4;
      }
      if (sim > 0) {
        scored.push({ repo: r, sim: sim * 10 + Math.min(10, Math.log10(r.stars + 1) * 2) });
      }
    }
    scored.sort((a, b) => b.sim - a.sim);
    return scored.slice(0, cap).map((x) => x.repo);
  };

  // Sample 50 real catalog records for exact top-6 parity and warm latency check
  const sampleCount = 50;
  const step = Math.max(1, Math.floor(catalog.repos.length / sampleCount));
  const sampleTargets = [];
  for (let i = 0; i < catalog.repos.length && sampleTargets.length < sampleCount; i += step) {
    sampleTargets.push(catalog.repos[i]);
  }
  findSimilarRepos(catalog, sampleTargets[0], 6);
  const simTimes = [];
  for (const target of sampleTargets) {
    const t0 = performance.now();
    const got = findSimilarRepos(catalog, target, 6);
    simTimes.push(performance.now() - t0);
    const exp = bruteForceSimilar(catalog, target, 6);
    if (got.length !== exp.length || got.some((r, idx) => r.id !== exp[idx].id)) {
      fail(`findSimilarRepos top-6 parity mismatch for repo id=${target.id} (${target.fullName})`);
      break;
    }
  }
  simTimes.sort((a, b) => a - b);
  const warmMedian = simTimes[Math.floor(simTimes.length / 2)];
  console.log(`  [findSimilarRepos] 50/50 top-6 parity verified, warm median=${warmMedian.toFixed(2)} ms`);

  // Edge cases: limit <= 0, NaN, duplicate subIdxs, empty subIdxs, score=40 cross-posting-list tie, non-contiguous IDs
  const baseRepo = catalog.repos[0];
  if (
    findSimilarRepos(catalog, baseRepo, 0).length !== 0 ||
    findSimilarRepos(catalog, baseRepo, -2).length !== 0 ||
    findSimilarRepos(catalog, baseRepo, Number.NaN).length !== 0
  ) {
    fail('findSimilarRepos did not return [] for limit <= 0 or NaN');
  }

  const mkSynth = (id, primaryDomIdx, subIdxs, stars) => ({
    ...baseRepo,
    id,
    primaryDomIdx,
    subIdxs,
    stars,
  });
  const synthCatalog = {
    ...catalog,
    repos: [
      mkSynth(500, 0, [], 150000), // idx 0, domain-only score=40
      mkSynth(900, 1, [1], 0), // idx 1, subfield-only score=40
      mkSynth(120, 0, [], 200000), // idx 2, domain-only score=40
      mkSynth(777, 0, [1, 1, 999], 50), // idx 3, target (duplicate + missing sub)
      mkSynth(888, 1, [], 10), // idx 4, empty subIdxs target
    ],
  };
  for (const idx of [3, 4]) {
    for (const lim of [1, 2, 6]) {
      const got = findSimilarRepos(synthCatalog, synthCatalog.repos[idx], lim);
      const exp = bruteForceSimilar(synthCatalog, synthCatalog.repos[idx], lim);
      if (got.length !== exp.length || got.some((r, i) => r.id !== exp[i].id)) {
        fail(`findSimilarRepos synthetic tie/edge-case mismatch (targetIdx=${idx}, limit=${lim})`);
      }
    }
  }

  // Preview-to-full catalog isolation
  const s1Hits = findSimilarRepos(stage1Catalog, stage1Catalog.repos[0], 6);
  const s1Exp = bruteForceSimilar(stage1Catalog, stage1Catalog.repos[0], 6);
  if (s1Hits.length !== s1Exp.length || s1Hits.some((r, i) => r.id !== s1Exp[i].id)) {
    fail('findSimilarRepos stage1Catalog parity failed');
  }
  const fullTarget = catalog.repos.find((r) => r.fullNameLower === stage1Catalog.repos[0].fullNameLower);
  if (fullTarget) {
    const fullHits = findSimilarRepos(catalog, fullTarget, 6);
    const fullExp = bruteForceSimilar(catalog, fullTarget, 6);
    if (fullHits.length !== fullExp.length || fullHits.some((r, i) => r.id !== fullExp[i].id)) {
      fail('findSimilarRepos preview-to-full catalog isolation failed');
    }
  }
}

// 14. Lazy pre-sorted Int32Array cache parity, zero-sort regression, preview isolation & warm latency
{
  const nonQualityModes = ['stars', 'citations', 'pushed', 'rising', 'created', 'name'];
  const refCompare = (a, b, mode) => {
    if (mode === 'stars') {
      const sa = a.metric === 'citations' ? -1 : a.stars;
      const sb = b.metric === 'citations' ? -1 : b.stars;
      return sb - sa || b.quality - a.quality;
    }
    if (mode === 'citations') {
      const ca = a.metric === 'citations' ? a.stars : -1;
      const cb = b.metric === 'citations' ? b.stars : -1;
      return cb - ca || b.quality - a.quality;
    }
    if (mode === 'pushed') return a.pushedDays - b.pushedDays || b.stars - a.stars;
    if (mode === 'rising') return b.starsDelta - a.starsDelta || a.pushedDays - b.pushedDays || b.stars - a.stars;
    if (mode === 'created') return b.createdDateNum - a.createdDateNum || b.stars - a.stars;
    if (mode === 'name') return a.fullNameLower < b.fullNameLower ? -1 : a.fullNameLower > b.fullNameLower ? 1 : 0;
    return 0;
  };

  // Preview catalog must never pollute full catalog sort cache
  const previewByName = filterAndSortRepos(stage1Catalog, { ...DEFAULT_FILTERS, sort: 'name' });
  if (previewByName.length === 0 || previewByName.some((r) => r.id >= stage1Catalog.repos.length)) {
    fail('Preview catalog non-quality sort returned invalid records');
  }

  // Narrow queries (M <= 1024) must not build full-catalog Int32Array index
  {
    const freshCatalog = { ...catalog };
    const origTypedSort = Int32Array.prototype.sort;
    let typedSortCalls = 0;
    Int32Array.prototype.sort = function (...args) {
      typedSortCalls++;
      return origTypedSort.apply(this, args);
    };
    try {
      const narrowHits = filterAndSortRepos(freshCatalog, { ...DEFAULT_FILTERS, q: 'rdkit', sort: 'name' });
      if (narrowHits.length === 0 || narrowHits.length > 1024) {
        fail(`Expected narrow query for sort-cache threshold test (got ${narrowHits.length})`);
      }
      if (typedSortCalls !== 0) {
        fail(`Narrow query (M=${narrowHits.length}) unexpectedly triggered Int32Array.prototype.sort (${typedSortCalls}x)`);
      }
    } finally {
      Int32Array.prototype.sort = origTypedSort;
    }
  }

  const baseDefault = filterAndSortRepos(catalog, DEFAULT_FILTERS);
  const baseAll = filterAndSortRepos(catalog, { ...DEFAULT_FILTERS, hideArchived: false });
  const baseDomain = filterAndSortRepos(catalog, { ...DEFAULT_FILTERS, domain: meta.domains[0].id });

  const sortSummary = [];
  for (const mode of nonQualityModes) {
    const warmDefault = filterAndSortRepos(catalog, { ...DEFAULT_FILTERS, sort: mode });

    const expectedDefault = baseDefault.slice().sort((a, b) => refCompare(a, b, mode));
    if (
      warmDefault.length !== expectedDefault.length ||
      warmDefault.some((r, idx) => r.id !== expectedDefault[idx].id)
    ) {
      fail(`Sort parity mismatch for DEFAULT_FILTERS sort="${mode}"`);
    }

    const warmAll = filterAndSortRepos(catalog, { ...DEFAULT_FILTERS, hideArchived: false, sort: mode });
    const expectedAll = baseAll.slice().sort((a, b) => refCompare(a, b, mode));
    if (warmAll.length !== expectedAll.length || warmAll.some((r, idx) => r.id !== expectedAll[idx].id)) {
      fail(`Sort parity mismatch for hideArchived=false sort="${mode}"`);
    }

    const warmDomain = filterAndSortRepos(catalog, { ...DEFAULT_FILTERS, domain: meta.domains[0].id, sort: mode });
    const expectedDomain = baseDomain.slice().sort((a, b) => refCompare(a, b, mode));
    if (
      warmDomain.length !== expectedDomain.length ||
      warmDomain.some((r, idx) => r.id !== expectedDomain[idx].id)
    ) {
      fail(`Sort parity mismatch for domain=${meta.domains[0].id} sort="${mode}"`);
    }

    const origArrSort = Array.prototype.sort;
    const origTypedSort = Int32Array.prototype.sort;
    let arrSortCalls = 0;
    let typedSortCalls = 0;
    Array.prototype.sort = function (...args) {
      arrSortCalls++;
      return origArrSort.apply(this, args);
    };
    Int32Array.prototype.sort = function (...args) {
      typedSortCalls++;
      return origTypedSort.apply(this, args);
    };
    const samples = [];
    try {
      for (let iter = 0; iter < 5; iter++) {
        const t0 = performance.now();
        filterAndSortRepos(catalog, { ...DEFAULT_FILTERS, sort: mode });
        samples.push(performance.now() - t0);
      }
    } finally {
      Array.prototype.sort = origArrSort;
      Int32Array.prototype.sort = origTypedSort;
    }

    if (arrSortCalls !== 0 || typedSortCalls !== 0) {
      fail(
        `Warm broad sort="${mode}" invoked sort (Array=${arrSortCalls}, Int32Array=${typedSortCalls}); expected 0`
      );
    }

    samples.sort((a, b) => a - b);
    const medianMs = samples[Math.floor(samples.length / 2)];
    sortSummary.push(`${mode}=${medianMs.toFixed(2)}ms`);
    if (medianMs >= 60) {
      fail(`Warm sort="${mode}" median latency >= 60ms: ${medianMs.toFixed(2)} ms`);
    }
  }
  console.log(`  [sort-cache] parity & 0-sort verified; warm medians: ${sortSummary.join(', ')}`);
}

// Lazy-loaded secondary views regression check
try {
  const { verifyLazyViews } = await import('./verify_lazy_views.mjs');
  verifyLazyViews();
} catch (err) {
  fail(err instanceof Error ? err.message : String(err));
}

// Heading hierarchy (WCAG 2.2 SC 1.3.1) regression check
try {
  const { verifyHeadingHierarchy } = await import('./verify_heading_hierarchy.mjs');
  await verifyHeadingHierarchy();
} catch (err) {
  fail(err instanceof Error ? err.message : String(err));
}

if (failures.length > 0) {
  console.error(`\nFAILED: ${failures.length} frontend v2 verification check(s) failed.`);
  process.exit(1);
}

console.log(
  'PASS: v2 multi-platform hydration, Plotium, GitLab/ASE, xcms, ChemoSpec, Multiwfn, Zenodo, Hugging Face, Beyond GitHub, bilingual search, 14 domains, and latency (<60ms) verified.'
);
