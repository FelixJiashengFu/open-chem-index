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

const SITE_URL = (process.env.VITE_SITE_URL || 'https://felixjiashengfu.github.io/open-chem-index/').replace(/\/?$/, '/');

function xml(text: unknown): string {
  return String(text ?? '')
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

function readJson<T>(rel: string, fallback: T): T {
  try {
    return JSON.parse(readFileSync(new URL(rel, import.meta.url), 'utf8')) as T;
  } catch {
    return fallback;
  }
}

interface FeedEntry {
  full_name: string;
  desc?: string;
  domain?: string;
  platform?: string;
  url?: string;
  stars?: number;
}

// Build-time files from the committed data: an Atom feed of the week's additions, a sitemap and robots.txt.
// They are made here, not by the weekly sync, so the sync job only ever writes public/data.
function siteFilesPlugin(): Plugin {
  return {
    name: 'oci-site-files',
    apply: 'build',
    generateBundle() {
      const meta = readJson<{ generated_at?: string; domains?: { id: string; name_en: string }[] }>('./public/data/meta.json', {});
      const log = readJson<{ generated_at?: string; new_repos?: FeedEntry[] }>('./public/data/weekly_changelog.json', {});
      const guides = readJson<{ guides?: { id: string }[] }>('./data/guides.json', {}).guides ?? [];
      const updated = log.generated_at || meta.generated_at || new Date().toISOString();
      const day = updated.slice(0, 10);
      const domainName = new Map((meta.domains ?? []).map((d) => [d.id, d.name_en]));
      const toolLink = (name: string) => `${SITE_URL}?repo=${encodeURIComponent(name)}`;

      const entries = (log.new_repos ?? []).slice(0, 50).map((e) => {
        const category = e.domain ? `\n    <category term="${xml(e.domain)}" label="${xml(domainName.get(e.domain) || e.domain)}"/>` : '';
        const source = e.url ? `\n    <link rel="related" href="${xml(e.url)}"/>` : '';
        return `  <entry>
    <id>${xml(toolLink(e.full_name))}</id>
    <title>${xml(e.full_name)}</title>
    <link rel="alternate" href="${xml(toolLink(e.full_name))}"/>${source}
    <updated>${xml(updated)}</updated>
    <summary>${xml(e.desc || e.full_name)}</summary>${category}
  </entry>`;
      });
      this.emitFile({
        type: 'asset',
        fileName: 'feed.xml',
        source: `<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>OpenChemIndex · new open-source chemistry tools this week</title>
  <subtitle>Tools added to the catalog in the latest weekly sync</subtitle>
  <id>${xml(SITE_URL)}</id>
  <link rel="alternate" href="${xml(`${SITE_URL}?tab=weekly`)}"/>
  <link rel="self" href="${xml(`${SITE_URL}feed.xml`)}"/>
  <updated>${xml(updated)}</updated>
  <author><name>OpenChemIndex</name></author>
${entries.join('\n')}
</feed>
`,
      });

      const pages = [
        SITE_URL,
        `${SITE_URL}?tab=guides`,
        `${SITE_URL}?tab=weekly`,
        `${SITE_URL}?tab=insights`,
        ...guides.map((g) => `${SITE_URL}?guide=${encodeURIComponent(g.id)}`),
        ...(meta.domains ?? []).map((d) => `${SITE_URL}?domain=${encodeURIComponent(d.id)}`),
      ];
      this.emitFile({
        type: 'asset',
        fileName: 'sitemap.xml',
        source: `<?xml version="1.0" encoding="utf-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${pages.map((loc) => `  <url><loc>${xml(loc)}</loc><lastmod>${xml(day)}</lastmod></url>`).join('\n')}
</urlset>
`,
      });
      this.emitFile({ type: 'asset', fileName: 'robots.txt', source: `User-agent: *\nAllow: /\nSitemap: ${SITE_URL}sitemap.xml\n` });
    },
  };
}

export default defineConfig({
  plugins: [tailwindcss(), catalogMetaPlugin(), siteFilesPlugin()],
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
