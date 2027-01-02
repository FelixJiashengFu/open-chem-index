import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'esbuild';

const root = process.cwd();
const tmpBundle = path.join(root, 'node_modules', '.verify-heading-hierarchy-bundle.mjs');

const entrySource = `
export { hydrateCatalog } from './src/data/loadCatalog.ts';
export { t } from './src/i18n/translations.ts';
export { LiveAnnouncerProvider } from './src/components/LiveAnnouncer.tsx';
export { LoadingView } from './src/components/StatusViews.tsx';
export { WeeklyView } from './src/components/WeeklyView.tsx';
export { InsightsView } from './src/components/InsightsView.tsx';
`;

function extractHeadings(html) {
  const headings = [];
  const re = /<h([1-6])([^>]*)>([\s\S]*?)<\/h\1>/g;
  let m;
  while ((m = re.exec(html)) !== null) {
    const level = Number(m[1]);
    const attrs = m[2];
    const idMatch = attrs.match(/\bid="([^"]+)"/);
    const text = m[3]
      .replace(/<[^>]+>/g, '')
      .replace(/&amp;/g, '&')
      .replace(/&lt;/g, '<')
      .replace(/&gt;/g, '>')
      .replace(/&quot;/g, '"')
      .replace(/&#x27;/g, "'")
      .trim();
    headings.push({ level, id: idMatch ? idMatch[1] : null, text });
  }
  return headings;
}

export async function verifyHeadingHierarchy() {
  const failures = [];
  const assert = (cond, msg) => {
    if (!cond) {
      failures.push(msg);
      console.error(`FAIL [headings]: ${msg}`);
    }
  };

  // 1. Verify App.tsx passes inline to every tab Suspense LoadingView fallback
  const appSource = fs.readFileSync(path.join(root, 'src/App.tsx'), 'utf8');
  const suspenseFallbacks = [...appSource.matchAll(/<Suspense\s+fallback=\{(<LoadingView\b[^>]*\/?>)\}>/g)];
  assert(suspenseFallbacks.length === 3, `Expected 3 Suspense LoadingView fallbacks in src/App.tsx, found ${suspenseFallbacks.length}`);
  for (const [, tag] of suspenseFallbacks) {
    assert(/\binline\b/.test(tag), `Suspense fallback must pass inline prop: ${tag}`);
  }
  assert(
    /<LoadingView\s+lang=\{lang\}\s+announceOnMount=\{retryingLoad\}\s*\/>/.test(appSource),
    'Initial boot LoadingView in src/App.tsx should omit inline so it renders h1'
  );

  await build({
    stdin: {
      contents: entrySource,
      resolveDir: root,
      loader: 'tsx',
    },
    bundle: true,
    format: 'esm',
    platform: 'node',
    jsx: 'automatic',
    packages: 'external',
    alias: { '@': path.join(root, 'src') },
    outfile: tmpBundle,
  });

  try {
    const mod = await import(`${pathToFileURL(tmpBundle).href}?t=${Date.now()}`);
    const { hydrateCatalog, t, LiveAnnouncerProvider, LoadingView, WeeklyView, InsightsView } = mod;

    // 2. LoadingView default (h1) vs inline (h2)
    {
      const fullPageHtml = renderToStaticMarkup(
        React.createElement(
          LiveAnnouncerProvider,
          null,
          React.createElement(LoadingView, { lang: 'en' })
        )
      );
      const fullHeadings = extractHeadings(fullPageHtml);
      assert(
        fullHeadings.length === 1 && fullHeadings[0].level === 1 && fullHeadings[0].text === t('en', 'loadingTitle'),
        `Default LoadingView expected single h1 ("${t('en', 'loadingTitle')}"), got ${JSON.stringify(fullHeadings)}`
      );

      const inlineHtml = renderToStaticMarkup(
        React.createElement(
          LiveAnnouncerProvider,
          null,
          React.createElement(LoadingView, { lang: 'en', inline: true })
        )
      );
      const inlineHeadings = extractHeadings(inlineHtml);
      assert(
        inlineHeadings.length === 1 && inlineHeadings[0].level === 2 && inlineHeadings[0].text === t('en', 'loadingTitle'),
        `Inline LoadingView expected single h2 ("${t('en', 'loadingTitle')}"), got ${JSON.stringify(inlineHeadings)}`
      );
    }

    const meta = JSON.parse(fs.readFileSync(path.join(root, 'public/data/meta.json'), 'utf8'));
    const raw = JSON.parse(fs.readFileSync(path.join(root, 'public/data/repos.json'), 'utf8'));
    const descZhMap = JSON.parse(fs.readFileSync(path.join(root, 'public/data/desc_zh.json'), 'utf8'));
    const catalog = hydrateCatalog(meta, raw, descZhMap);
    const noop = () => {};

    // 3. WeeklyView: h2 view title -> 5 h3 child headings (4 DigestColumn + syncHistoryTitle)
    {
      const changelog = {
        generated_at: '2026-01-01T00:00:00Z',
        run_mode: 'weekly',
        summary: { date: '2026-01-01', mode: 'weekly', total_repos: 1, new_count: 1, rising_count: 1 },
        new_repos: [],
        rising_repos: [],
        recent_releases: [],
        niche_highlights: [],
        sync_history: [{ date: '2026-01-01', mode: 'weekly', total_repos: 1, new_count: 1, rising_count: 1 }],
      };
      const weeklyHtml = renderToStaticMarkup(
        React.createElement(WeeklyView, {
          changelog,
          catalog,
          lang: 'en',
          bilingualDesc: false,
          onJumpToRepo: noop,
        })
      );
      const headings = extractHeadings(weeklyHtml);
      const h1s = headings.filter((h) => h.level === 1);
      const h2s = headings.filter((h) => h.level === 2);
      const h3s = headings.filter((h) => h.level === 3);
      assert(h1s.length === 0, `WeeklyView should render 0 h1 elements, got ${h1s.length}`);
      assert(
        h2s.length === 1 && h2s[0].text === t('en', 'weeklyTitle'),
        `WeeklyView expected single h2 ("${t('en', 'weeklyTitle')}"), got ${JSON.stringify(h2s)}`
      );
      const expectedWeeklyH3s = [
        t('en', 'weeklyRisingSection'),
        t('en', 'weeklyReleaseSection'),
        t('en', 'weeklyNicheSection'),
        t('en', 'weeklyNewSection'),
        t('en', 'syncHistoryTitle'),
      ];
      assert(
        JSON.stringify(h3s.map((h) => h.text)) === JSON.stringify(expectedWeeklyH3s),
        `WeeklyView h3 headings mismatch: got ${JSON.stringify(h3s.map((h) => h.text))}`
      );
    }

    // 4. InsightsView: h2 view title -> 8 h3 child analytics cards + valid aria-labelledby links
    {
      const insightsHtml = renderToStaticMarkup(
        React.createElement(InsightsView, {
          catalog,
          lang: 'en',
          onFilterPlatform: noop,
          onFilterDomain: noop,
          onFilterLang: noop,
          onFilterSource: noop,
          onFilterLicense: noop,
        })
      );
      const headings = extractHeadings(insightsHtml);
      const h1s = headings.filter((h) => h.level === 1);
      const h2s = headings.filter((h) => h.level === 2);
      const h3s = headings.filter((h) => h.level === 3);
      assert(h1s.length === 0, `InsightsView should render 0 h1 elements, got ${h1s.length}`);
      assert(
        h2s.length === 1 && h2s[0].text === t('en', 'insightsTitle'),
        `InsightsView expected single h2 ("${t('en', 'insightsTitle')}"), got ${JSON.stringify(h2s)}`
      );
      const expectedInsightsH3s = [
        t('en', 'platformDistTitle'),
        t('en', 'domainDistTitle'),
        t('en', 'langDistTitle'),
        t('en', 'channelDistTitle'),
        t('en', 'lorenzCardTitle'),
        t('en', 'qualityHistTitle'),
        t('en', 'licenseDistTitle'),
        t('en', 'reliabilityTitle'),
      ];
      assert(
        JSON.stringify(h3s.map((h) => h.text)) === JSON.stringify(expectedInsightsH3s),
        `InsightsView h3 headings mismatch: got ${JSON.stringify(h3s.map((h) => h.text))}`
      );

      // Verify SVG aria-labelledby attributes resolve to valid h3 ids
      const svgMatches = [...insightsHtml.matchAll(/<svg[^>]*role="img"[^>]*aria-labelledby="([^"]+)"[^>]*>/g)];
      assert(svgMatches.length === 2, `Expected 2 accessible chart SVGs in InsightsView, found ${svgMatches.length}`);
      const h3ById = new Map(h3s.filter((h) => h.id).map((h) => [h.id, h.text]));
      for (const [, labelledBy] of svgMatches) {
        assert(h3ById.has(labelledBy), `SVG aria-labelledby="${labelledBy}" does not resolve to an h3 heading`);
      }
    }
  } finally {
    fs.rmSync(tmpBundle, { force: true });
  }

  if (failures.length > 0) {
    throw new Error(`${failures.length} heading hierarchy check(s) failed.`);
  }
  console.log('PASS [headings]: LoadingView inline mode and h1 -> h2 -> h3 heading hierarchy verified.');
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  verifyHeadingHierarchy().catch((err) => {
    console.error(err.message);
    process.exit(1);
  });
}
