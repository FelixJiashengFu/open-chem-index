import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

const SECONDARY_VIEWS = [
  'InsightsView',
  'WeeklyView',
  'GuidesView',
  'RepoDrawer',
];

export function verifyLazyViews() {
  const appPath = path.join(ROOT, 'src/App.tsx');
  const appSource = fs.readFileSync(appPath, 'utf8');

  for (const view of SECONDARY_VIEWS) {
    const staticImportRe = new RegExp(
      `^\\s*import\\s+(?!type\\b)[^;\\n]*from\\s+['"]\\./components/${view}(?:\\.tsx?)?['"]`,
      'm'
    );
    if (staticImportRe.test(appSource)) {
      throw new Error(`Secondary view "${view}" must not be statically imported in src/App.tsx`);
    }

    const dynamicImportRe = new RegExp(`import\\s*\\(\\s*['"]\\./components/${view}(?:\\.tsx?)?['"]\\s*\\)`);
    if (!dynamicImportRe.test(appSource)) {
      throw new Error(`Secondary view "${view}" must be lazily imported via dynamic import() in src/App.tsx`);
    }
  }

  const assetsDir = path.join(ROOT, 'dist/assets');
  if (fs.existsSync(assetsDir)) {
    const files = fs.readdirSync(assetsDir).filter((f) => f.endsWith('.js'));
    for (const view of SECONDARY_VIEWS) {
      if (!files.some((f) => f.startsWith(`${view}-`))) {
        throw new Error(`Expected async chunk "${view}-*.js" in dist/assets (found: ${files.join(', ')})`);
      }
    }

    const entryFile = files.find((f) => f.startsWith('index-'));
    if (entryFile) {
      const entryCode = fs.readFileSync(path.join(assetsDir, entryFile), 'utf8');
      for (const forbidden of ['computeInsightsAnalytics', 'buildEntryCommands']) {
        if (entryCode.includes(forbidden)) {
          throw new Error(`Initial entry chunk ${entryFile} must not include "${forbidden}"`);
        }
      }
    }

    const weeklyFile = files.find((f) => f.startsWith('WeeklyView-'));
    if (weeklyFile) {
      const weeklyCode = fs.readFileSync(path.join(assetsDir, weeklyFile), 'utf8');
      if (weeklyCode.includes('computeInsightsAnalytics')) {
        throw new Error(`WeeklyView chunk ${weeklyFile} must not include insightsAnalytics`);
      }
    }
  }

  console.log(`PASS [lazy]: verified lazy loading and chunk separation for ${SECONDARY_VIEWS.join(', ')}.`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  verifyLazyViews();
}
