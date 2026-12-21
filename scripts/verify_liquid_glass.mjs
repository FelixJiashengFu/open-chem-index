import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const root = process.cwd();

async function importTsModule(relPath) {
  const absPath = path.join(root, relPath);
  const { build } = await import('esbuild');
  const stubReact = {
    name: 'stub-react',
    setup(b) {
      b.onResolve({ filter: /^react(\/jsx-runtime)?$/ }, (args) => ({
        path: args.path,
        namespace: 'stub-react',
      }));
      b.onLoad({ filter: /.*/, namespace: 'stub-react' }, () => ({
        contents:
          'export const isValidElement = () => false; export const useEffect = () => {}; export const useLayoutEffect = () => {}; export const useRef = () => ({ current: null }); export const useState = (v) => [v, () => {}]; export const useSyncExternalStore = () => null; export const jsx = () => null; export const jsxs = () => null; export const Fragment = Symbol("Fragment");',
        loader: 'js',
      }));
    },
  };
  const res = await build({
    entryPoints: [absPath],
    bundle: true,
    write: false,
    format: 'esm',
    platform: 'neutral',
    mainFields: ['module', 'main'],
    plugins: [stubReact],
    jsx: 'automatic',
  });
  const code = res.outputFiles[0].text;
  const dataUrl = `data:text/javascript;base64,${Buffer.from(code, 'utf8').toString('base64')}`;
  return await import(dataUrl);
}

// 1. Regression test: dragging GlassTabs measures root.getBoundingClientRect() once per frame
const { measureLensOptions, findNearestLensOption } = await importTsModule(
  'src/components/liquid-glass/glass-lens.tsx'
);

let rootRectCalls = 0;
const makeTab = (left, width) => ({
  getBoundingClientRect() {
    return { left, top: 20, width, height: 40, right: left + width, bottom: 60 };
  },
});

const tabs = [makeTab(100, 80), makeTab(184, 90), makeTab(278, 100), makeTab(382, 85)];
const mockRoot = {
  getBoundingClientRect() {
    rootRectCalls += 1;
    return { left: 96, top: 16, width: 375, height: 48, right: 471, bottom: 64 };
  },
  querySelectorAll() {
    return tabs;
  },
};

const all = measureLensOptions(mockRoot);
assert.equal(all.length, 4, 'Expected all 4 tab options to be measured');
assert.equal(
  rootRectCalls,
  1,
  `Expected root.getBoundingClientRect() to be called exactly once per frame, got ${rootRectCalls}`
);

const near = findNearestLensOption(135, 24, all);
assert.equal(near?.el, tabs[1], 'Expected second tab to be nearest to dragX=135');
assert.equal(
  rootRectCalls,
  1,
  `Expected findNearestLensOption() not to trigger extra root.getBoundingClientRect() calls, got ${rootRectCalls}`
);

// 2. Regression assertions on glass-lens.tsx, engine.ts, glass-layer.tsx, and Hero.tsx
const glassLensSrc = fs.readFileSync(path.join(root, 'src/components/liquid-glass/glass-lens.tsx'), 'utf8');
assert.match(
  glassLensSrc,
  /const all = options\(\)\s+const near = nearest\(dragX, dragY \?\? my\.x, all\)/,
  'GlassLens step() must pass the single `all` array into nearest()'
);
assert.match(
  glassLensSrc,
  /\(backdrop \? root\.closest\(backdrop\) : null\) \?\? document\.body/,
  'GlassLens reflection.paint must scope drawAround to backdrop when provided'
);

const engineSrc = fs.readFileSync(path.join(root, 'src/components/liquid-glass/engine.ts'), 'utf8');
assert.ok(!engineSrc.includes('REPAINT_EVERY'), 'engine.ts must not use 120ms REPAINT_EVERY expiry');

const glassLayerSrc = fs.readFileSync(path.join(root, 'src/components/liquid-glass/glass-layer.tsx'), 'utf8');
assert.match(
  glassLayerSrc,
  /cursorLight:\s*o\?\.cursorLight \?\? false/,
  'GlassLayer must default cursorLight to false'
);
assert.match(
  glassLayerSrc,
  /const aged = live && now - page\.at > 12/,
  'GlassLayer must only apply aged repaint timer to live views'
);

const heroSrc = fs.readFileSync(path.join(root, 'src/components/Hero.tsx'), 'utf8');
assert.match(
  heroSrc,
  /data-glass-backdrop="hero-mosaic"/,
  'Hero.tsx must mark the mosaic wrapper with data-glass-backdrop="hero-mosaic"'
);
assert.match(
  heroSrc,
  /backdrop='\[data-glass-backdrop="hero-mosaic"\]'/,
  'Hero.tsx must pass scoped backdrop selector to GlassInput'
);

console.log('PASS: liquid-glass layout-read and repaint-gating regression checks verified.');
