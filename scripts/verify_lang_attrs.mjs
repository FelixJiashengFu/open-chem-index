import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'esbuild';

const root = process.cwd();
const tmpBundle = path.join(root, 'node_modules', '.verify-lang-attrs-bundle.mjs');

const entrySource = `
export { hydrateCatalog } from './src/data/loadCatalog.ts';
export { getBilingualDescription } from './src/data/bilingualDesc.ts';
export { t, toBcp47 } from './src/i18n/translations.ts';
export { BilingualDescription, resolveBilingualDescription } from './src/components/BilingualDescription.tsx';
export { RepoRow } from './src/components/RepoRow.tsx';
export { RepoCard } from './src/components/RepoCard.tsx';
export { RepoDrawer } from './src/components/RepoDrawer.tsx';
export { WeeklyView } from './src/components/InsightsView.tsx';
export { SiteFooter } from './src/components/SiteFooter.tsx';
export { Header } from './src/components/Header.tsx';
export { GuidesView } from './src/components/GuidesView.tsx';
export { guidesForTool } from './src/data/guides.ts';
`;

export async function verifyLangAttributes() {
  const failures = [];
  const assert = (cond, msg) => {
    if (!cond) {
      failures.push(msg);
      console.error(`FAIL [lang]: ${msg}`);
    }
  };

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
    const {
      hydrateCatalog,
      getBilingualDescription,
      toBcp47,
      BilingualDescription,
      RepoRow,
      RepoCard,
      RepoDrawer,
      WeeklyView,
      SiteFooter,
      Header,
      GuidesView,
      guidesForTool,
    } = mod;

    // 1. toBcp47 helper
    assert(toBcp47('zh') === 'zh-CN', `Expected toBcp47('zh') === 'zh-CN', got ${toBcp47('zh')}`);
    assert(toBcp47('en') === 'en', `Expected toBcp47('en') === 'en', got ${toBcp47('en')}`);

    const meta = JSON.parse(fs.readFileSync(path.join(root, 'public/data/meta.json'), 'utf8'));
    const raw = JSON.parse(fs.readFileSync(path.join(root, 'public/data/repos.json'), 'utf8'));
    const descZhMap = JSON.parse(fs.readFileSync(path.join(root, 'public/data/desc_zh.json'), 'utf8'));
    const catalog = hydrateCatalog(meta, raw, descZhMap);

    // Find a GitHub repo with distinct zh and en descriptions
    const bilingualRepo = catalog.repos.find((r) => {
      if (r.isNonGithub) return false;
      const bi = getBilingualDescription(r, catalog, catalog.descZhMap);
      return bi.zh && bi.en && bi.zh !== bi.en;
    });
    assert(Boolean(bilingualRepo), 'Could not find a GitHub repo with distinct zh and en descriptions');

    // Construct a Chinese-only fallback repo (biDesc.en === '')
    const zhOnlyRepo = {
      ...bilingualRepo,
      id: 99999999,
      fullName: 'example/zh-only-tool',
      fullNameLower: 'example/zh-only-tool',
      desc: '仅中文描述的开源科研工具',
      descLower: '仅中文描述的开源科研工具',
    };
    const zhOnlyBi = getBilingualDescription(zhOnlyRepo, catalog, catalog.descZhMap);
    assert(zhOnlyBi.en === '' && zhOnlyBi.zh === '仅中文描述的开源科研工具', 'Expected zh-only repo to produce empty en');

    const noop = () => {};

    // Helper to extract <p ...> opening tags
    const extractParagraphs = (html) => [...html.matchAll(/<p([^>]*)>([\s\S]*?)<\/p>/g)];

    // 2. BilingualDescription direct checks
    {
      const htmlZh = renderToStaticMarkup(
        React.createElement(BilingualDescription, {
          repo: bilingualRepo,
          catalog,
          lang: 'zh',
          bilingualDesc: true,
        })
      );
      const psZh = extractParagraphs(htmlZh);
      assert(psZh.length === 2, `BilingualDescription (zh) expected 2 <p>, got ${psZh.length}`);
      assert(!/\blang=/.test(psZh[0][1]), `BilingualDescription (zh) primary <p> should omit lang attr: ${psZh[0][1]}`);
      assert(/\blang="en"/.test(psZh[1][1]), `BilingualDescription (zh) secondary <p> should have lang="en": ${psZh[1][1]}`);

      const htmlEn = renderToStaticMarkup(
        React.createElement(BilingualDescription, {
          repo: bilingualRepo,
          catalog,
          lang: 'en',
          bilingualDesc: true,
        })
      );
      const psEn = extractParagraphs(htmlEn);
      assert(psEn.length === 2, `BilingualDescription (en) expected 2 <p>, got ${psEn.length}`);
      assert(!/\blang=/.test(psEn[0][1]), `BilingualDescription (en) primary <p> should omit lang attr: ${psEn[0][1]}`);
      assert(/\blang="zh-CN"/.test(psEn[1][1]), `BilingualDescription (en) secondary <p> should have lang="zh-CN": ${psEn[1][1]}`);

      // Chinese-only fallback in English mode
      const htmlFallback = renderToStaticMarkup(
        React.createElement(BilingualDescription, {
          repo: zhOnlyRepo,
          catalog,
          lang: 'en',
          bilingualDesc: true,
        })
      );
      const psFallback = extractParagraphs(htmlFallback);
      assert(psFallback.length === 1, `BilingualDescription (en fallback) expected 1 <p>, got ${psFallback.length}`);
      assert(
        /\blang="zh-CN"/.test(psFallback[0][1]),
        `BilingualDescription (en fallback) primary <p> should have lang="zh-CN": ${psFallback[0][1]}`
      );
    }

    // 3. RepoRow & RepoCard in zh, en, and en-fallback modes
    for (const [name, Comp] of [
      ['RepoRow', RepoRow],
      ['RepoCard', RepoCard],
    ]) {
      const htmlZh = renderToStaticMarkup(
        React.createElement(Comp, {
          repo: bilingualRepo,
          catalog,
          lang: 'zh',
          bilingualDesc: true,
          query: '',
          onInspect: noop,
          onSelectDomain: noop,
        })
      );
      assert(/<p[^>]*\blang="en"/.test(htmlZh), `${name} (zh) missing lang="en" on secondary description`);
      assert(!/<p[^>]*\blang="zh-CN"/.test(htmlZh), `${name} (zh) should not add redundant lang="zh-CN"`);

      const htmlEn = renderToStaticMarkup(
        React.createElement(Comp, {
          repo: bilingualRepo,
          catalog,
          lang: 'en',
          bilingualDesc: true,
          query: '',
          onInspect: noop,
          onSelectDomain: noop,
        })
      );
      assert(/<p[^>]*\blang="zh-CN"/.test(htmlEn), `${name} (en) missing lang="zh-CN" on secondary description`);
      assert(!/<p[^>]*\blang="en"/.test(htmlEn), `${name} (en) should not add redundant lang="en"`);

      const htmlFallback = renderToStaticMarkup(
        React.createElement(Comp, {
          repo: zhOnlyRepo,
          catalog,
          lang: 'en',
          bilingualDesc: true,
          query: '',
          onInspect: noop,
          onSelectDomain: noop,
        })
      );
      assert(/<p[^>]*\blang="zh-CN"[^>]*>仅中文描述的开源科研工具<\/p>/.test(htmlFallback), `${name} (en fallback) missing lang="zh-CN" on Chinese primary paragraph`);
    }

    // 4. RepoDrawer in zh and en modes (bilingual description + localized metric labels)
    {
      const drawerZh = renderToStaticMarkup(
        React.createElement(RepoDrawer, {
          repo: bilingualRepo,
          catalog,
          lang: 'zh',
          onClose: noop,
          onInspect: noop,
          onSelectDomain: noop,
        })
      );
      assert(/<p[^>]*\blang="en"/.test(drawerZh), 'RepoDrawer (zh) missing lang="en" on secondary description');
      for (const label of ['星标', '复刻', '编程语言', '开源协议']) {
        assert(drawerZh.includes(`>${label}<`), `RepoDrawer (zh) missing localized label "${label}"`);
      }
      for (const rawEn of ['Stars', 'Forks', 'Language', 'License']) {
        assert(!drawerZh.includes(`>${rawEn}<`), `RepoDrawer (zh) still renders hardcoded English label "${rawEn}"`);
      }

      const drawerEn = renderToStaticMarkup(
        React.createElement(RepoDrawer, {
          repo: bilingualRepo,
          catalog,
          lang: 'en',
          onClose: noop,
          onInspect: noop,
          onSelectDomain: noop,
        })
      );
      assert(/<p[^>]*\blang="zh-CN"/.test(drawerEn), 'RepoDrawer (en) missing lang="zh-CN" on secondary description');
      for (const label of ['Stars', 'Forks', 'Language', 'License']) {
        assert(drawerEn.includes(`>${label}<`), `RepoDrawer (en) missing English label "${label}"`);
      }

      const drawerFallback = renderToStaticMarkup(
        React.createElement(RepoDrawer, {
          repo: zhOnlyRepo,
          catalog,
          lang: 'en',
          onClose: noop,
          onInspect: noop,
          onSelectDomain: noop,
        })
      );
      assert(
        /<p[^>]*\blang="zh-CN"[^>]*>仅中文描述的开源科研工具<\/p>/.test(drawerFallback),
        'RepoDrawer (en fallback) missing lang="zh-CN" on Chinese primary paragraph'
      );
    }

    // 5. WeeklyView (InsightsView.tsx)
    {
      const entry = {
        full_name: bilingualRepo.fullName,
        desc: bilingualRepo.desc,
        stars: bilingualRepo.stars,
        stars_delta: 5,
        language: bilingualRepo.language,
        domain: '',
        release_tag: '',
        release_date: '',
        pushed_days: 1,
        created_date: '2025-01-01',
        flags: 0,
      };
      const changelog = {
        generated_at: '2026-01-01T00:00:00Z',
        run_mode: 'weekly',
        summary: { date: '2026-01-01', mode: 'weekly', total_repos: 1, new_count: 1, rising_count: 1 },
        new_repos: [entry],
        rising_repos: [],
        recent_releases: [],
        niche_highlights: [],
        sync_history: [],
      };

      const weeklyZh = renderToStaticMarkup(
        React.createElement(WeeklyView, {
          changelog,
          catalog,
          lang: 'zh',
          bilingualDesc: true,
          onJumpToRepo: noop,
        })
      );
      assert(/<p[^>]*\blang="en"/.test(weeklyZh), 'WeeklyView (zh) missing lang="en" on secondary description');

      const weeklyEn = renderToStaticMarkup(
        React.createElement(WeeklyView, {
          changelog,
          catalog,
          lang: 'en',
          bilingualDesc: true,
          onJumpToRepo: noop,
        })
      );
      assert(/<p[^>]*\blang="zh-CN"/.test(weeklyEn), 'WeeklyView (en) missing lang="zh-CN" on secondary description');
    }

    // 6. SiteFooter language switcher buttons
    for (const lang of ['zh', 'en']) {
      const footerHtml = renderToStaticMarkup(
        React.createElement(SiteFooter, {
          lang,
          version: '1.0.0',
          meta,
          onChangeTab: noop,
          onToggleLang: noop,
        })
      );
      assert(
        /<button[^>]*\blang="zh-CN"[^>]*>简体中文<\/button>/.test(footerHtml),
        `SiteFooter (${lang}) missing lang="zh-CN" on 简体中文 button`
      );
      assert(
        /<button[^>]*\blang="en"[^>]*>English<\/button>/.test(footerHtml),
        `SiteFooter (${lang}) missing lang="en" on English button`
      );
    }

    // 7. Header language toggle span
    {
      const headerZh = renderToStaticMarkup(
        React.createElement(Header, {
          lang: 'zh',
          onToggleLang: noop,
          dark: false,
          onToggleTheme: noop,
          activeTab: 'catalog',
          onChangeTab: noop,
          onHome: noop,
          onOpenSearch: noop,
        })
      );
      assert(/<span[^>]*\blang="en"[^>]*>EN<\/span>/.test(headerZh), 'Header (zh) missing lang="en" on EN toggle span');

      const headerEn = renderToStaticMarkup(
        React.createElement(Header, {
          lang: 'en',
          onToggleLang: noop,
          dark: false,
          onToggleTheme: noop,
          activeTab: 'catalog',
          onChangeTab: noop,
          onHome: noop,
          onOpenSearch: noop,
        })
      );
      assert(/<span[^>]*\blang="zh-CN"[^>]*>中文<\/span>/.test(headerEn), 'Header (en) missing lang="zh-CN" on 中文 toggle span');
    }

    // 8. Task guides: every tool hydrates, and the other language is marked in bilingual mode
    {
      const guides = JSON.parse(fs.readFileSync(path.join(root, 'data/guides.json'), 'utf8')).guides;
      const missing = guides.flatMap((g) => g.steps.filter((s) => !catalog.repoByNameLower.get(s.tool.toLowerCase())).map((s) => `${g.id}:${s.tool}`));
      assert(missing.length === 0, `Guide tools missing from the hydrated catalog: ${missing.slice(0, 5).join(', ')}`);
      assert(guidesForTool(guides, 'rdkit/rdkit').length >= 1, 'guidesForTool found no guide for rdkit/rdkit');
      const props = { guides, failed: false, catalog, bilingualDesc: true, isHydratingFull: false, onSelectGuide: noop, onInspect: noop, onBrowseDomain: noop, onRetry: noop };
      for (const lang of ['zh', 'en']) {
        const listHtml = renderToStaticMarkup(React.createElement(GuidesView, { ...props, lang, selectedId: '' }));
        assert(listHtml.includes(guides[0].title[lang]), `GuidesView (${lang}) list lacks the first guide title`);
        const detailHtml = renderToStaticMarkup(React.createElement(GuidesView, { ...props, lang, selectedId: 'docking' }));
        const otherTag = lang === 'zh' ? 'en' : 'zh-CN';
        assert(new RegExp(`<p[^>]*\\blang="${otherTag}"`).test(detailHtml), `GuidesView (${lang}) missing lang="${otherTag}" on the second-language text`);
        assert((detailHtml.match(/<li /g) || []).length === guides.find((g) => g.id === 'docking').steps.length, `GuidesView (${lang}) step count mismatch`);
      }
    }
  } finally {
    fs.rmSync(tmpBundle, { force: true });
  }

  if (failures.length > 0) {
    throw new Error(`${failures.length} BCP 47 lang attribute check(s) failed.`);
  }
  console.log('PASS [lang]: BCP 47 lang attributes and localized RepoDrawer labels verified in zh and en modes.');
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  verifyLangAttributes().catch((err) => {
    console.error(err.message);
    process.exit(1);
  });
}
