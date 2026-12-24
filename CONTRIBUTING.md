# Contributing to OpenChemIndex

Thank you for helping make **OpenChemIndex** the most complete, accurate, and accessible open-source chemistry atlas across all 13 global platforms!

## Ways to Contribute

### 1. Recommend a Chemistry Tool or Repository (No Code Required)
- Use the [**Submit a Chemistry Tool**](https://github.com/FelixJiashengFu/open-chem-index/issues/new?template=submit-repo.yml) issue template.
- Supports all **13 platforms**: GitHub, GitLab, Hugging Face, Zenodo/Figshare, CRAN/Bioconductor, Conda/PyPI, bio.tools/RSD, NMRbox/ms-utils/AiiDA, Peer-Reviewed Journals, SourceForge, Julia/MATLAB, Maven Central, and Academic Standalone Sites.

### 2. Submit Curated Seeds or Bilingual Descriptions via Pull Request
- **GitHub seeds**: edit [`data/seeds.json`](data/seeds.json) using valid domain and subcategory IDs defined in [`scripts/taxonomy.py`](scripts/taxonomy.py).
- **Non-GitHub seeds**: edit [`data/non_github_seeds.json`](data/non_github_seeds.json) with a verified live canonical URL and metadata.
- **Curated Chinese summaries**: add lowercase `full_name` keys (`owner/repo` or `platform:tool`) to a shard in [`data/zh_shards/`](data/zh_shards/), then run `python3 scripts/merge_zh_shards.py --check-seeds`, which rebuilds [`public/data/desc_zh.json`](public/data/desc_zh.json) and checks that every seed has one.
- **One tool listed twice**: when a registry listing (conda-forge, bio.tools, Debian …) shows up as its own card, add `"listing full_name": "canonical full_name"` to [`data/tool_aliases.json`](data/tool_aliases.json) and run `python3 -u scripts/merge_all_platforms.py --rebuild`. Equal names alone are never folded automatically, because many chemistry names are shared (SIRIUS, ORCA, TPP).
- **Task guides**: [`data/guides.json`](data/guides.json) holds the bilingual routes on the Guides tab. A step names a catalog `full_name`, a short stage label and the reason, in Chinese and English; `python3 -m unittest scripts.tests.test_guides` checks the schema and that every tool is in the catalog. Recommend tools for what they do, not by stars.

### 3. Editing the README or the Methodology Monograph
- `README.md`, `README.zh-CN.md` and `docs/METHODOLOGY_AND_ARCHITECTURE*.md` are **generated**. Edit their sources in [`docs/templates/`](docs/templates/) instead.
- Write live catalog numbers as placeholders (`{{total}}`, `{{gini}}`, `{{plat_gitlab}}` …); `python3 scripts/render_docs.py --print-stats` lists every key. The weekly sync re-renders them, so the docs never drift from `public/data/`.
- Wrap a table in `<!-- oci:sort-rows col=N -->` … `<!-- /oci:sort-rows -->` to keep its rows ordered by column `N`.

### 4. Local Development & Verification Checklist

Before opening a pull request, run the full local verification suite:

```bash
# 1. Python taxonomy, scoring, and deduplication unit tests
python3 -m unittest discover -s scripts/tests -v

# 2. Catalog schema, platform, domain, and trap-guard verification
python3 scripts/verify_catalog.py

# 3. 21-check mathematical, conservation, and coverage verification
python3 scripts/verify_methodology.py

# 4. Deterministic SVG figure generation & XML validation
python3 scripts/gen_visuals.py

# 4b. README / methodology numbers are generated: edit docs/templates/*.tpl, then
python3 scripts/render_docs.py          # rewrite README*.md and docs/METHODOLOGY*.md
python3 scripts/render_docs.py --check  # what CI runs

# 5. MathJax & Markdown link integrity check
node scripts/check_math.mjs README.md README.zh-CN.md docs/METHODOLOGY_AND_ARCHITECTURE.md docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md

# 6. TypeScript build & sub-60ms search latency verification
npm ci && npm run build
node scripts/verify_frontend.mjs
```

All PRs are automatically validated by [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
