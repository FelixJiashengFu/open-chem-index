# Changelog

All notable releases and catalog milestones of **OpenChemIndex** are documented here.

## [v2.5.0] — 2026-12-29

### Frontend startup & bundle performance
- **Frequency-sorted `topicsVocab` dictionary** (`public/data/repos.json`, `scripts/merge_all_platforms.py`, `src/data/catalogHydration.ts`): encodes column 13 (`topics`) as integer indices into a deduplicated, frequency-sorted `topicsVocab` table while keeping `public/data/repos_top.json` self-contained with raw strings, shrinking raw `repos.json` by ~14% and lowering parse latency and heap usage.
- **Chunked Web Worker catalog hydration** (`src/data/catalogWorker.ts`, `src/data/catalogHydration.ts`, `src/data/loadCatalog.ts`): offloads `repos.json` fetch, `JSON.parse`, and hydration to a dedicated module worker streaming 1,000-row batches (with `topicsVocab` decoding and metadata parity validation), falling back automatically to time-sliced hydration when `Worker` is unavailable.
- **Parallel boot & lazy weekly changelog** (`src/data/loadCatalog.ts`, `src/hooks/useCatalog.ts`, `public/data/repos_top.json`): embeds `generated_at` and top-200 Chinese descriptions (`descZhMap`) directly into `repos_top.json`, starts `meta.json`, `repos_top.json`, `repos.json`, and `desc_zh.json` in parallel, and fetches `weekly_changelog.json` on demand when the Weekly tab is opened. Fixed `merge_all_platforms.py --rebuild` so `repos_top.json` uses the restored snapshot `generated_at`.
- **Lazy-loaded secondary views** (`src/App.tsx`, `src/components/WeeklyView.tsx`, `src/components/PanelErrorBoundary.tsx`, `src/components/lazyWithRetry.tsx`): split `WeeklyView` out of `InsightsView` and lazy-load `InsightsView`, `WeeklyView`, `GuidesView`, and `RepoDrawer` with retryable error boundaries, verified by `scripts/verify_lazy_views.mjs`.
- **Faster client sorting & related tools** (`src/data/searchEngine.ts`): added a lazy per-catalog `Int32Array` pre-sorted index cache for broad non-quality sorts (`stars`, `citations`, `pushed`, `rising`, `created`, `name`) and domain/subfield posting lists with bounded top-K insertion in `findSimilarRepos`.

### Crawler speed & reliability
- **Stdlib HTTP keep-alive pool & parallel external crawlers** (`scripts/http_utils.py`, `.github/workflows/weekly-sync.yml`): added thread-local keep-alive connection pooling with single reconnect on stale sockets and ran `crawl_forges_pkgs.py`, `crawl_ecosystems_ext.py`, and `crawl_science_ai.py` concurrently during weekly syncs.
- **Concurrent GitHub hydration & discovery** (`scripts/crawl_github_chem.py`): raised default GraphQL hydration batches from 40 to 80 with automatic split-and-retry, added thread-safe `CrawlerState` locking and shared adaptive rate-limit backoff, and enabled bounded worker pools for discovery and hydration.
- **OpenAlex header authentication** (`scripts/crawl_science_ai.py`): sends `OPENALEX_API_KEY` in the `Authorization: Bearer` header instead of the URL query string.

### Security & accessibility
- **Strict install-command templates** (`scripts/normalizers.py`, `src/data/safeUrl.ts`): replaced prefix-only allowlists with synchronized full-string anchored regex templates per ecosystem to block CLI argument and inline R/Julia injection in copyable install commands.
- **Target sizes** (`src/components/GuidesView.tsx`): enforced the 24×24 px minimum target size (WCAG 2.2 SC 2.5.8) on guide step tool and Details buttons.
- **PR triage**: merged 11 automated pull requests (#29–#38, #41) and closed 7 (#10, #18, #19, #22, #26, #39, #40) that edit vendored `src/components/liquid-glass/` files, remove the `/` search shortcut, redesign borders wholesale, or duplicate/rewrite already-merged work.

## [v2.4.0] — 2026-12-23

### Task guides
- New **Guides** tab: 26 curated routes in Chinese and English, from "I want to optimise a molecule" or "I want to dock ligands" to NMR elucidation, LC-MS metabolomics, proteomics, X-ray diffraction, Raman/XPS/XAS, reaction mechanisms, batteries, MOFs, process simulation, lab automation, lab notebooks, visualisation, protein design, crystal generation and learning resources. Each step names a catalog tool, its stage and why it is there; some guides add a caution (a docking score is not a binding free energy). Guides load as their own chunk, can be filtered, and are linkable (`?guide=docking`). `scripts/tests/test_guides.py` checks the schema and that all 173 references are in the catalog; the weekly gate only warns, so an upstream rename cannot stop the sync.

### One card per tool
- `scripts/catalog_consolidate.py`, run inside every merge, folds registry listings that carry no link (conda-forge, Bioconda, PyPI, Debian, Spack, bio.tools, Galaxy, JuliaHub, MATLAB File Exchange, SourceForge, Maven) into the tool they package, on evidence beyond an equal name, plus 88 curated pairs in `data/tool_aliases.json`. A listing that links to a different GitHub repository is never folded (conda-forge's `orca` is a task scheduler, not the ORCA quantum chemistry program), and the search labels that crawlers write into conda/PyPI topics do not count as evidence. 465 tool cards now list their other channels in the new `public/data/packages.json`, shown in the detail drawer under "Also published on" with copyable install commands.
- Removed records that are not chemistry tools at all: 344 Orca homonyms (slicer, screen reader, coding-agent tools, plotly-orca), 177 unrelated repositories of mixed organisations, 113 Hugging Face accounts matched only by name, 68 company API profiles, 67 Dell XPS laptop configs, 57 re-quantised model uploads, 46 organisation plumbing repos, 44 personal profile pages, 41 ARK: Survival projects, 13 threat-intelligence CIF tools, 11 TopSpin game cheats, 9 Ansible Molecule / Ab Initio ETL repos and one torrent client; 216 unofficial copies (about 128 OpenMolcas forks), 84 checkpoints of one model family and 261 Maven modules folded.
- **12 fake installers of commercial software removed** (Gaussian 16, Schrödinger Maestro, TopSpin, Discovery Studio, MOE, Proteome Discoverer, Geneious, SnapGene, GROMACS, ChimeraX … with bought stars, no forks and "-pc / -demo / portable" topics). The rule blocks new ones.
- 3,100+ records without a subfield got one from a second, broader vocabulary that never changes records that already had one.
- `merge_all_platforms.py --rebuild` re-applies the rules to the published snapshot without a new crawl and keeps its sync date; two runs are byte-identical.
- The catalog is smaller (32,157 → 30,068 cards) because duplicates and noise left, not tools: the gate now asks for ≥ 25,000.

### More tools
- 114 flagship repositories added as seeds, each checked to exist (CGCNN, CDVAE, DiffCSP, RFdiffusion, ColabFold, ESM, BindCraft, OpenFold, fpocket, Dioptas, NMRFx, Retro*, EDBO+, bluesky, PyMeasure, JDFTx, ccpy, n2p2, pmx, Pyomo, e3nn, i-PI, quimb, ABACUS, Mantid, SasView …), with a Chinese summary each (1,153 curated summaries in total). Six moved repositories use their new names (McCode, FAIRMD lipids, NOMAD, AtomGPT, pair_nequip_allegro, ac-dev-lab). Seeds newer than the snapshot count as pending until the next crawl.

### Web atlas
- Share a tool: the drawer copies a `?repo=owner/name` link, and opening such a link opens the drawer.
- The drawer lists the guides that recommend the tool.
- The build writes `feed.xml` (Atom feed of the week's additions), `sitemap.xml` and `robots.txt`.
- Four view tabs fit a 360 px phone.
- 19 of the 24 open automated pull requests merged after review: faster progressive loading (`repos_top.json` first), WCAG AA contrast tokens, accessible charts, focus handling, lang attributes and other fixes. Five were left out because they rewrite the vendored glass engine, remove the `/` shortcut, change the visual design wholesale or duplicate other work.

### Fixes
- **RDKit's install command was `npm install debugdebug`**: an npm package can name any repository in its metadata. Such claims are now kept only when the package is published under the owner's scope or its name matches the repository; the catalog gate fails if one slips through.
- Numbers from bio.tools and OpenAlex merged into CRAN/Bioconductor, Conda and similar cards are now labelled as citations, not stars (Bioc:mzR).
- `?sort=citations` is kept on reload.
- The insights panel's "valid homepage" share used a looser URL check in the browser than in the build (37.4600 % vs 37.4631 %).
- The drawer renders inline on the server so the language and injection checks run against it.
- An export requested while the full catalog was still loading ran on the 200-row first shard if that download then failed; it now reports the failure instead.
- The accessible quality-histogram table divided whole-catalog bins by the first shard's 200 rows (one bucket read 3,841 %).
- Screen-reader announcements ("copied", "copy failed") sat inside the app root that an open dialog makes inert; they now live beside the dialog.

## [v2.3.0] — 2026-12-17

### Fixes
- **Citations shown as GitHub stars**: journal papers and bio.tools entries keep their citation count in the `stars` column, so AutoDock Vina's paper (43,062 citations) outranked every GitHub repository with a ★ next to it. Cards, rows, the detail drawer and the weekly digest now label the number by what it is (★ stars, ❝ citations, ♥ Hugging Face likes); "Most Stars" ranks repositories only, a new "Most Cited Papers" sort ranks papers, and star filters (`stars:>500`, star buckets) no longer match citation counts.
- **One tool listed as several papers**: GROMACS appeared five times (SoftwareX, JCC ×2, JCTC, CPC), plus CHARMM, LOBSTER, ZINC, DrugEx, ChemDataExtractor and others. The new `scripts/journal_consolidate.py` (run inside every merge) folds a paper into the tool it announces when that tool is already listed (source bits and the peer-reviewed flag move onto the tool card), collapses several papers about one unlisted tool into the most-cited one, and drops reviews, benchmarks and method studies that are not software. Homonyms are guarded: the paper and the tool must share the owner name, a long distinctive name, or a content word ("LOBSTER" the DFT bonding code is not folded into an unrelated bioinformatics agent).
- Paper titles lose PDF artefacts ("P ACKMOL" → "PACKMOL", U+2010 hyphens → "-").
- README: the journal list named JOSS (a separate GitHub channel) and missed Analytical Chemistry.
- Weekly workflow: removed an `outputs` entry that pointed at a step of another job; Actions moved to Node 24 majors (`checkout@v5`, `setup-python@v6`, `setup-node@v5`, `upload-pages-artifact@v4`).
- Codeberg connector stopped at the first HTTP 429 and returned 0 records every week; it now retries with `Retry-After` and moves on to the next query.

## [v2.2.0] — 2026-12-08

### Liquid Glass redesign of the web atlas
- New monochrome design: Geist / Cal Sans type, page rails with rivets, pill controls, rounded cards, a centred hero with five live "Fig" figures, and a docs-style filter sidebar with a "What's new" link.
- Installed [Liquid Glass UI](https://github.com/bilalgursen/liquid-glass) (MIT) with its pinned shadcn CLI (`button`, `tabs`, `input`; `@ui-sdk/core` and `@ui-sdk/react` pinned to `0.1.0-beta.13`): a WebGL2 glass search field over a flat element-tile mosaic, a glass lens for the Catalog / Weekly / Insights switch and for list/grid, and a tinted glass "Open on …" button in the detail drawer. Files are vendored verbatim; notice in `THIRD_PARTY_NOTICES.md`.
- Theme now follows the system until the visitor picks one (no flash on load). Numbered pagination (1 … 4 5 6 … N). `/` or ⌘K focuses search from anywhere.

### Fixes
- **Stale numbers everywhere after each weekly sync**: README, README.zh-CN and both methodology monographs still said 34,281 tools, G = 0.9695, 16,502 gems, 9.94 MB while the live catalog had 36,683. They are now generated from `docs/templates/*.tpl` by `scripts/render_docs.py` (live stats, rows re-sorted by count); CI fails on drift (`--check`) and the weekly bot re-renders them.
- Site intro ("34,200+"), footer version ("v2.1") and the `index.html` description/OG text are computed from `meta.json` and `package.json` (now `2.2.0`) at runtime/build time.
- SVG figures: the version badge, `repos.json` size and the "核磁" hit count are live (the hit count matches the web search exactly: 1,496).
- CSV export: UTF-8 BOM so Excel shows Chinese correctly, and a `'` prefix on cells starting with `= + - @` (formula-injection guard for crawled text); the download URL is no longer revoked before Safari/Firefox start the download.
- Detail drawer showed the Chinese summary first in the English UI; it now follows the interface language.
- Links built from crawled metadata only render as `http(s)` hrefs.
- Weekly digest built a 36k-entry lookup map four times per render; the catalog now keeps one name index.
- Untranslated strings (sync-history table headers, "No description", link labels) are now bilingual; the loading text no longer claims "~1 MB".

## [v2.1.0] — 2026-12-06

### Catalog & Data Refresh
- **Live Multi-Platform Refresh**: Refreshed **1,744** active/flagship GitHub repositories via batched GraphQL (`scripts/sync_refresh.py`) and expanded total verified coverage from **33,919** to **34,281** chemistry tools (**28,363** GitHub + **5,918** non-GitHub across 12 external platforms).
- **Seed & Discovery Expansion**: Expanded `data/seeds.json` (`86 -> 139`, including AlphaFold 3, Boltz, Protenix, Chai-1, MatterGen, MatterSim, Orb-models, SevenNet, AIMNet2, ChemBench, GPU4PySCF, CREST, DFT-D4, FeOs, teqp, ThermoPack, MZmine, Biotite, and sister Rust projects; fixed 7 canonical moved/renamed slugs for 100% live recall), `data/non_github_seeds.json` (`121 -> 131`, adding Chemfiles.jl, AtomsCalculators.jl, PorousMaterials.jl, CellListMap.jl, BioStructures.jl, ReactionMechanismSimulator.jl, CREST/PySCF/GPAW portals, CCDC WebCSD), and `data/sources_config.json` (`155` strict topics, `145` chemistry organizations).
- **Curated Bilingual Coverage**: Expanded `public/data/desc_zh.json` from **127** to **340** scholarly Chinese summaries covering **100%** of GitHub and non-GitHub seeds plus flagship domain libraries.
- **License Conservation Bug Fix**: Fixed `scripts/merge_all_platforms.py` and `scripts/crawl_github_chem.py` where `Unspecified` licenses were omitted from `lic_counts` (`0` instead of `14,158`), restoring exact partition conservation across all `34,281` rows.

### Web Atlas Frontend Polish
- Added custom geometric benzene-atlas brand mark (`public/favicon.svg`, `docs/assets/logo.svg`), Open Graph metadata, and Header GitHub repository quick link.
- Enhanced `InsightsView` (`src/components/InsightsView.tsx`) with live client-computed **Empirical Star Lorenz Curve & Gini Coefficient (`G = 0.9695`)**, **Quality Score Distribution Histogram (`0–100`)**, and interactive **Open-Source License Breakdown** filter bars.
- Upgraded `src/App.tsx` with a clean bilingual footer linking the GitHub repository, Methodology Monograph, and MIT License; updated `siteIntro` to reflect **34,200+ tools** and **62 subcategories**.

### Repository Beautification, Methodology & Verification
- Added `scripts/gen_visuals.py` generating 9 deterministic EN/ZH data-driven SVG figures (`hero-preview`, `ecosystem-panorama`, `analytics-math-panels`, `architecture-pipeline`, `social-preview`).
- Added 8-chapter bilingual technical & mathematical treatise: `docs/METHODOLOGY_AND_ARCHITECTURE.md` and `docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md`.
- Added 20-check `scripts/verify_methodology.py`, MathJax/link linter (`scripts/check_math.mjs`), `LICENSE` (MIT), `CONTRIBUTING.md`, `SECURITY.md`, upgraded multi-platform issue & PR templates, `.github/workflows/ci.yml`, and automated SVG regeneration in `.github/workflows/weekly-sync.yml`.

## [v2.0.0] — 2026-11-29

- Expanded OpenChemIndex from GitHub-only to **13 global code forges, package registries, AI hubs, and scientific directories** across **27 discovery channels** and **14 chemistry domains (62 subcategories)**, growing the catalog to **31,511+** verified tools.
- Added full-catalog bilingual (ZH + EN) summary engine (`src/data/bilingualDesc.ts` + `public/data/desc_zh.json`), cross-platform deduplication (`scripts/merge_all_platforms.py`), and weekly automated synchronization (`33,919` entries by 2026-11-30).

## [v1.0.0] — 2026-11-29

- Initial OpenChemIndex exhaustive GitHub chemistry atlas with 7-channel discovery, trap-resistant relevance scoring, React + Vite + Tailwind web explorer, and automated GitHub Pages deployment.
