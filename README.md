# OpenChemIndex · 全球多平台开源化学工具图谱

> Exhaustive, weekly-updated multi-platform atlas of open-source chemistry, cheminformatics, quantum chemistry, spectroscopy, materials science, electrochemistry, chemical engineering, AI4Chem, and lab-automation software across **13 global code forges, package registries, AI hubs, and scientific directories**.

🌐 **Live Atlas**: [https://felixjiashengfu.github.io/open-chem-index/](https://felixjiashengfu.github.io/open-chem-index/)

---

## Why OpenChemIndex v2.0?

Chemistry open-source software lives far beyond GitHub topic pages — critical scientific packages live on institutional GitLabs (`ase/ase`), R CRAN ChemPhys (`ChemoSpec`), Bioconductor (`xcms`), Conda-Forge/Bioconda, Hugging Face, Zenodo DOIs, SourceForge (`Jmol`), bio.tools, AiiDA/Materials Cloud, NMRbox, ms-utils.org, scientific software journals (JOSS / SoftwareX / CPC / JCheminf), and standalone academic sites (`Multiwfn`, `ORCA`, `VMD`, `Spinach`, `EasySpin`, `GSAS-II`), alongside low-star, zero-topic GitHub gems like [`nmrtist/plotium`](https://github.com/nmrtist/plotium) and [`rohankishore/Plotium`](https://github.com/rohankishore/Plotium).

OpenChemIndex v2.0 unifies them into a single instant-search bilingual atlas powered by **13 Platforms**, **27 Discovery Channels**, **Cross-Platform Deduplication & Enrichment**, and a **14-Domain Disambiguating Taxonomy**:

### 13 Integrated Platforms
| # | Platform ID | Coverage |
|---|---|---|
| 0 | `github` | GitHub repositories across 160+ sharded topics, 130+ chem orgs, 30+ Awesome lists, 55+ deep README scans, JOSS, crates.io, npm & curated seeds |
| 1 | `gitlab` | GitLab.com & research-institute GitLabs (MPCDF, FZJ, INRIA — e.g. `ase/ase`) |
| 2 | `huggingface` | Hugging Face chemistry models, datasets & interactive spaces |
| 3 | `zenodo` | Zenodo DOI-archived research software & Figshare chemistry code |
| 4 | `cran-bioc` | CRAN ChemPhys Task View (`ChemoSpec`) & Bioconductor metabolomics/MS packages (`xcms`) |
| 5 | `conda-pypi` | Conda-Forge & Bioconda chemistry / chemoinformatics packages |
| 6 | `biotools-rsd` | ELIXIR `bio.tools`, Research Software Directory (RSD), AiiDA/Materials Cloud plugins & Galaxy ToolShed |
| 7 | `spectro-dir` | Spectroscopy directories: `NMRbox` & `ms-utils.org` |
| 8 | `journals` | Peer-reviewed chemistry software papers via OpenAlex (`SoftwareX`, `CPC`, `J. Cheminformatics`, `JOSS`) |
| 9 | `sourceforge` | Classic open-source chemistry projects on SourceForge (`Jmol`, etc.) |
| 10 | `julia-matlab` | Julia chemistry ecosystem packages & MATLAB chemistry toolboxes |
| 11 | `maven` | Maven Central Java cheminformatics & spectroscopy artifacts |
| 12 | `academic-web` | Landmark standalone academic chemistry tools (`Multiwfn`, `ORCA`, `VMD`, `Spinach`, `EasySpin`, `GSAS-II`, etc.) |

### Smart Cross-Platform Deduplication & Enrichment
`scripts/merge_all_platforms.py` preserves all GitHub repositories and merges every external crawler feed with canonical URL & `(platform, id)` deduplication:
- If an external record (Conda, Zenodo, bio.tools, OpenAlex, AiiDA, etc.) links to an existing GitHub repository, it **enriches** that repository's discovery provenance (`srcMask`), `homepage`, `installCmd`, and peer-reviewed badge instead of creating duplicates.
- Standalone non-GitHub packages are indexed as first-class catalog records with platform badges, canonical links, install/access commands, and normalized 0–100 quality scores.

### Instant Bilingual Search & Accessibility
- Pre-indexed `searchMetaLower` matches Chinese & English domain names, subcategory names, platforms, registries, and languages (`"核磁"`, `"质谱"`, `"电化学"`, `"量子化学"`, `"nmr rust"`, `"plotium"`, `"gitlab"`, `"zenodo"`, `"huggingface"`, `"xcms"`, `"ChemoSpec"`, `"Multiwfn"`) in milliseconds on 30,000+ entries.
- Full URL state sync (`?q=`, `?domain=`, `?sub=`, `?plat=`, `?preset=beyond-github`, `?tab=insights`), keyboard navigation (`/` or `Ctrl/Cmd+K` search focus, arrow-key tabs, `Escape` drawer/modal close), WCAG AA/AAA light & dark contrast, and responsive mobile layout down to 320px.

---

## Automated Weekly Multi-Platform Sync

Every **Monday at 03:00 UTC**, `.github/workflows/weekly-sync.yml` runs automatically on GitHub Actions:
1. Runs `scripts/crawl_github_chem.py --mode weekly`
2. Runs `scripts/crawl_forges_pkgs.py --mode weekly` (GitLab, SourceForge, Conda, CRAN, Bioconductor, Maven, Julia/MATLAB)
3. Runs `scripts/crawl_science_ai.py --mode weekly` (Zenodo, Figshare, Hugging Face, bio.tools, RSD, AiiDA, ms-utils, NMRbox, Galaxy, OpenAlex)
4. Runs `scripts/merge_all_platforms.py --mode weekly` with per-connector fault tolerance
5. Runs `scripts/verify_catalog.py` quality gate
6. Commits updated `public/data/` & `data/state/`, rebuilds the Vite bundle, and deploys to GitHub Pages

---

## Local Development & Verification

```bash
# 1. Run taxonomy & multi-platform unit tests
python -m unittest discover -s scripts/tests -v

# 2. Run full multi-platform crawl & merge (GitHub crawl requires GITHUB_TOKEN or `gh auth login`)
python scripts/crawl_github_chem.py --mode full
python scripts/crawl_forges_pkgs.py --mode full
python scripts/crawl_science_ai.py --mode full
python scripts/merge_all_platforms.py --mode full
python scripts/verify_catalog.py

# 3. Verify frontend search engine & build
npm install
npx tsc --noEmit
npm run build
node scripts/verify_frontend.mjs

# 4. Start dev server
npm run dev
```

## Contributing

Missing a chemistry library, package, or lab tool (on GitHub or any other platform)? [Submit a tool](https://github.com/FelixJiashengFu/open-chem-index/issues/new?template=submit-repo.yml) via our GitHub Issue template.
