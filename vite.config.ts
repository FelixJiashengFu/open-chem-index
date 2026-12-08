import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { defineConfig, type Plugin } from 'vite';
import tailwindcss from '@tailwindcss/vite';

const pkg = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8')) as { version: string };

// Inject live catalog numbers into index.html (title/OG/description) at build time,
// so the static <head> never drifts from public/data/meta.json after a weekly sync.
function catalogMetaPlugin(): Plugin {
  return {
    name: 'oci-catalog-meta',
    transformIndexHtml(html) {
      let total = 0;
      let platforms = 13;
      let domains = 14;
      try {
        const meta = JSON.parse(readFileSync(new URL('./public/data/meta.json', import.meta.url), 'utf8'));
        total = Number(meta.total_repos) || 0;
        platforms = Array.isArray(meta.platforms) ? meta.platforms.filter((p: { count: number }) => p.count > 0).length : platforms;
        domains = Array.isArray(meta.domains) ? meta.domains.length : domains;
      } catch {
        // keep defaults when the catalog is missing (fresh clone without data)
      }
      const rounded = total >= 1000 ? `${(Math.floor(total / 1000) * 1000).toLocaleString('en-US')}+` : String(total);
      return html
        .replaceAll('%OCI_TOTAL%', rounded)
        .replaceAll('%OCI_PLATFORMS%', String(platforms))
        .replaceAll('%OCI_DOMAINS%', String(domains))
        .replaceAll('%OCI_VERSION%', pkg.version);
    },
  };
}

export default defineConfig({
  plugins: [tailwindcss(), catalogMetaPlugin()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  define: {
    __APP_VERSION__: JSON.stringify(pkg.version),
  },
  esbuild: {
    jsx: 'automatic',
  },
  base: process.env.VITE_BASE_PATH || './',
  build: {
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      // UI SDK ships "use client" for RSC frameworks; in a plain SPA bundle it is meaningless.
      onwarn(warning, warn) {
        if (warning.code === 'MODULE_LEVEL_DIRECTIVE') return;
        warn(warning);
      },
      output: {
        // Keep the glass engine and React in their own long-cached chunks; app code changes weekly-ish.
        manualChunks(id) {
          if (id.includes('/components/liquid-glass/') || id.includes('node_modules/@ui-sdk/')) return 'glass';
          if (id.includes('node_modules/react') || id.includes('node_modules/scheduler')) return 'react';
          return undefined;
        },
      },
    },
  },
});
