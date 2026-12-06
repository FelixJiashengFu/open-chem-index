# Changelog

All notable releases and catalog milestones of **OpenChemIndex** are documented here.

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
