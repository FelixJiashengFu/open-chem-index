<div align="center">

<img src="docs/assets/logo.svg" width="96" alt="OpenChemIndex logo">

<h1>OpenChemIndex</h1>

<p><b>Exhaustive, weekly-updated multi-platform atlas of open-source chemistry, spectroscopy, quantum chemistry, materials, electrochemistry &amp; AI4Chem</b><br>
{{total}} verified tools · {{platforms_n}} global platforms · {{sources_n}} discovery channels · {{domains_n}} domains · {{subs_n}} subcategories · Sub-60ms bilingual ZH+EN search</p>

<p>
  <a href="https://felixjiashengfu.github.io/open-chem-index/"><img alt="Live Web Atlas" src="https://img.shields.io/badge/live%20atlas-{{total_url}}%20tools-0284c7?style=flat-square"></a>
  <a href="#ecosystem-panorama-13-platforms"><img alt="13 platforms 27 channels" src="https://img.shields.io/badge/platforms-13%20%C2%B7%2027%20channels-0f766e?style=flat-square"></a>
  <a href="#14-chemistry-domains-coverage"><img alt="14 domains 62 subcategories" src="https://img.shields.io/badge/domains-14%20%C2%B7%2062%20subs-ea580c?style=flat-square"></a>
  <a href="docs/METHODOLOGY_AND_ARCHITECTURE.md"><img alt="{{methodology_checks_n}} methodology checks" src="https://img.shields.io/badge/methodology-{{methodology_checks_n}}%20checks-15803d?style=flat-square"></a>
  <a href=".github/workflows/ci.yml"><img alt="CI python math frontend" src="https://img.shields.io/badge/CI-python%20%2B%20math%20%2B%20vite-2563eb?style=flat-square"></a>
  <a href="LICENSE"><img alt="License MIT" src="https://img.shields.io/badge/license-MIT-4f46e5?style=flat-square"></a>
</p>

<p><b>English</b> · <a href="README.zh-CN.md">简体中文</a></p>

<p align="center"><a href="https://github.com/FelixJiashengFu/open-chem-index#start-of-content" title="Open the repository and select Star at the top right"><img src=".github/star.svg" width="192" height="36" alt="Star on GitHub · open-chem-index"></a></p>

<p>
  <a href="https://felixjiashengfu.github.io/open-chem-index/"><strong>▶ Live Web Atlas</strong></a> ·
  <a href="#what-this-is">What This Is</a> ·
  <a href="#ecosystem-panorama-13-platforms">Ecosystem (13)</a> ·
  <a href="#14-chemistry-domains-coverage">Domains (14)</a> ·
  <a href="#mathematical--algorithmic-foundations">Methodology &amp; Math</a> ·
  <a href="#architecture--weekly-automation">Architecture</a> ·
  <a href="#quick-start--programmatic-usage">Quick Start</a> ·
  <a href="#verification-ci--license">Verification &amp; License</a>
</p>

<img src="docs/assets/hero-preview.svg" width="920" alt="Entry counts and shares for {{domains_n}} chemistry fields, with a heatmap of the number of entries shared by each pair.">

<sub>Panel A shows shares of all {{total}} entries. An entry can belong to several fields. Both axes in B use the field numbers from A. Slashes mark self-comparisons.</sub>

</div>

---

## What This Is

Core chemistry software does not live solely under GitHub's `chemistry` topic. European electronic-structure and simulation titans (`ASE`, `GPAW`, `OpenMolcas`, `SIESTA`, `Octopus`, `GROMACS`) live on GitLab; R metabolomics and chemometrics packages (`xcms`, `ChemoSpec`, `PepsNMR`) live on CRAN and Bioconductor; archival paper scripts and datasets carry DOIs on Zenodo; ML potentials and co-folding demos live on Hugging Face; spectroscopy catalogs live on NMRbox and ms-utils.org; flagship academic executables (`Multiwfn`, `ORCA`, `VMD`, `GSAS-II`, `Spinach`) live on standalone group websites; and specialized GitHub tools (such as zero-topic, low-star [`nmrtist/plotium`](https://github.com/nmrtist/plotium) and [`rohankishore/Plotium`](https://github.com/rohankishore/Plotium)) stay invisible to naive star-sorted lists.

**`OpenChemIndex`** unifies all of them into a single, deduplicated, weekly-synced atlas with **bilingual (ZH + EN) descriptions**, **structured operators + ZH↔EN synonym bitwise search (`6.24 ms` avg)**, and **verified mathematical ranking**.

<table>
  <tr>
    <td align="center" width="25%"><h3>{{total}}</h3><sub>Verified Chemistry Tools<br>{{gh}} GitHub · {{non_gh}} Beyond-GitHub</sub></td>
    <td align="center" width="25%"><h3>13 × 27</h3><sub>Integrated Global Platforms<br>Across 27 Discovery Channels</sub></td>
    <td align="center" width="25%"><h3>{{niche}}</h3><sub>Active Niche Gems (&lt;60★)<br>Surfaced From G = {{gini}} Long Tail</sub></td>
    <td align="center" width="25%"><h3>6.24 ms</h3><sub>Mean Search Latency (30 Queries)<br>{{repos_mb}} MB Columnar Index ({{compression}}×)</sub></td>
  </tr>
</table>

| What you want to do | Entry point | What it gives you |
|---|---|---|
| **Explore & filter all {{total}} tools interactively** | [**Live Web Atlas**](https://felixjiashengfu.github.io/open-chem-index/) (`src/`) | Sub-60ms search (`lang:`, `license:`, `stars:>`, `-negation`, 40 ZH↔EN synonym groups), 14 domains, 13 platforms, Reliability/Lorenz analytics, CSV/JSON export |
| **Start from a task, not a keyword** | [**Guides tab**](https://felixjiashengfu.github.io/open-chem-index/?tab=guides) · [`data/guides.json`](data/guides.json) | {{guides_n}} curated bilingual routes (molecular DFT, MD, free energy, ML potentials, docking, NMR, metabolomics, XRD, batteries, MOFs, lab automation …) through {{guide_tools_n}} tools, each with the reason it is there |
| **Read the 8-chapter math & architecture monograph** | [`docs/METHODOLOGY_AND_ARCHITECTURE.md`](docs/METHODOLOGY_AND_ARCHITECTURE.md) | Derivations from 27-bit provenance & Gini $`G={{gini}}`$ to $`s^\star=2{,}153\star`$ saturation + {{methodology_checks_n}} checks |
| **Query the compact index programmatically** | [`public/data/repos.json`](public/data/repos.json) · [`meta.json`](public/data/meta.json) | {{fields_n}}-column dictionary/bitmask schema (`{{compression}}×` compression) + {{desc_zh_n}} curated [`desc_zh.json`](public/data/desc_zh.json) summaries |
| **Submit a missing chemistry tool or run local sync** | [Submit Issue](https://github.com/FelixJiashengFu/open-chem-index/issues/new?template=submit-repo.yml) · [`scripts/sync_refresh.py`](scripts/sync_refresh.py) | Multi-platform submission across all 13 forges/registries + batched GraphQL live refresh |

Three strict engineering guarantees:

1. **Zero silent trap leaks**: Every candidate passes [`score_chemistry_relevance`](scripts/taxonomy.py#L586) with negative boundary guards (`polymer` webcomponents, `NMR` Numeraire crypto, OS `battery` widgets, audio `DFT`/`FFT`, `Flask`, `Ansible Molecule`, `OrcaSlicer`, `XNALara .xps`, `rietveld` code review, `sans` fonts/forensics, `xtb` broker APIs) with pure-chemistry org precedence, verified by unit tests and catalog gates.
2. **Cross-platform deduplication homomorphism**: When Conda, PyPI, CRAN, Zenodo, bio.tools, or OpenAlex records share an extracted GitHub slug, DOI, or non-generic homepage URL, `merge_all_platforms.py` folds their provenance bits, normalized licenses (`normalizers.py`), install commands, and peer-review tags directly into the canonical card. Listings that carry no link at all are folded by [`catalog_consolidate.py`](scripts/catalog_consolidate.py) only on evidence beyond an equal name (shared description words, owner, curated [`tool_aliases.json`](data/tool_aliases.json)), so {{folded_cards_n}} tool cards now list {{folded_listings_n}} registry channels in [`packages.json`](public/data/packages.json) instead of appearing several times—yielding **one card per tool and zero duplicate `full_name` keys** across all {{total}} entries.
3. **Full conservation & determinism**: Platform, language, and license partitions sum strictly to $`{{total_tex}}`$; `scripts/gen_visuals.py` emits byte-identical XML-verified SVG figures on every run.

---

## Ecosystem Panorama (13 Platforms)

<div align="center">
<img src="docs/assets/ecosystem-panorama.svg" width="920" alt="Platform counts on a logarithmic scale, with the ten most common language and license labels. {{non_gh_pct}}% of entries come from outside GitHub.">
</div>

<!-- oci:sort-rows col=4 -->

| # | Platform ID | Integrated Sources & Coverage | Tools | Share |
|---:|---|---|---:|---:|
| 0 | `github` | {{topics_n}} strict topics, {{readme_n}} README scans, {{orgs_n}} chem orgs, {{awesome_n}} awesome lists, JOSS, crates.io, npm, {{seeds_gh_n}} curated seeds | **{{plat_github}}** | {{plat_github_pct}}% |
| 1 | `biotools-rsd` | ELIXIR `bio.tools`, Research Software Directory (RSD), Galaxy ToolShed & cheminf/proteomics registries | **{{plat_biotools_rsd}}** | {{plat_biotools_rsd_pct}}% |
| 2 | `huggingface` | Hugging Face chemistry foundation models, reaction/property datasets & interactive Gradio/Streamlit Spaces | **{{plat_huggingface}}** | {{plat_huggingface_pct}}% |
| 3 | `zenodo` | DOI-minted research software archives on Zenodo and Figshare | **{{plat_zenodo}}** | {{plat_zenodo_pct}}% |
| 4 | `cran-bioc` | R CRAN ChemPhys Task View (`ChemoSpec`, `hyperSpec`, `PepsNMR`) & Bioconductor (`xcms`, `ChemmineR`, `Spectra`) | **{{plat_cran_bioc}}** | {{plat_cran_bioc_pct}}% |
| 5 | `spectro-dir` | Vertical scientific directories: `NMRbox`, `ms-utils.org`, `AiiDA` / Materials Cloud plugins | **{{plat_spectro_dir}}** | {{plat_spectro_dir_pct}}% |
| 6 | `gitlab` | `GitLab.com`, institutional forges (MPCDF, FZJ, INRIA, GSI, KTH) & Bitbucket (`ase/ase`, `OpenMolcas`, `SIESTA`, `Octopus`) | **{{plat_gitlab}}** | {{plat_gitlab_pct}}% |
| 7 | `journals` | 8 peer-reviewed journals via OpenAlex (`J. Cheminformatics`, `JCIM`, `JCC`, `JCTC`, `SoftwareX`, `CPC`, `Digital Discovery`, `Analytical Chemistry`); a paper about a tool already listed is folded into that tool, and paper cards show citations, not stars | **{{plat_journals}}** | {{plat_journals_pct}}% |
| 8 | `sourceforge` | Classic open-source chemistry desktop & HPC tools (`Jmol`, `Gabedit`, `XDrawChem`, `Elk`, `MPQC`, `SciDAVis`) | **{{plat_sourceforge}}** | {{plat_sourceforge_pct}}% |
| 9 | `maven` | Maven Central Java cheminformatics & spectroscopy artifacts (`CDK`, `OpenChemLib`, `OPSIN`) | **{{plat_maven}}** | {{plat_maven_pct}}% |
| 10 | `conda-pypi` | Conda-Forge, Bioconda, PyPI, Debian DebiChem & Spack scientific distributions (`ambertools`, `dftbplus`, `packmol`) | **{{plat_conda_pypi}}** | {{plat_conda_pypi_pct}}% |
| 11 | `academic-web` | Standalone academic/lab portals (`Multiwfn`, `ORCA`, `VMD`, `GSAS-II`, `FullProf`, `Olex2`, `VESTA`, `Basis Set Exchange`) | **{{plat_academic_web}}** | {{plat_academic_web_pct}}% |
| 12 | `julia-matlab` | JuliaHub (`General` registry: `Clapeyron.jl`, `DFTK.jl`, `Molly.jl`) & MATLAB Central File Exchange (`Spinach`, `EasySpin`, `GNAT`, `DRTtools`) | **{{plat_julia_matlab}}** | {{plat_julia_matlab_pct}}% |

<!-- /oci:sort-rows -->

---

## 14 Chemistry Domains Coverage

Every entry carries a 14-bit domain bitmask (`domMask`) and 62-subcategory index list (`subIdxs`). Across the live catalog of {{total}} entries, total domain assignments sum to **{{dom_assign}}** (**{{avg_doms}} domains per tool**, Shannon entropy $`H = {{entropy}}\text{ bits}`$ = **{{entropy_pct}}%** of $`\log_2 14`$):

<!-- oci:sort-rows col=5 -->

| # | Domain ID | English & Chinese Scope | Subcategories | Indexed Tools | Representative Flagships |
|---:|---|---|---:|---:|---|
| 1 | `quantum-chemistry` | Quantum Chemistry & Electronic Structure · 量子化学与电子结构 | {{dom_quantum_chemistry_subs}} | **{{dom_quantum_chemistry}}** | `pyscf`, `gpu4pyscf`, `psi4`, `cp2k`, `q-e`, `xtb`, `ORCA`, `Multiwfn` |
| 2 | `cheminformatics` | Cheminformatics & Representations · 化学信息学与分子表征 | {{dom_cheminformatics_subs}} | **{{dom_cheminformatics}}** | `rdkit`, `openbabel`, `cdk`, `Indigo`, `datamol`, `chem-rs`, `rdkit-js` |
| 3 | `spectroscopy-analytical` | Spectroscopy & Analytical Chemistry · 波谱光谱与分析化学 | {{dom_spectroscopy_analytical_subs}} | **{{dom_spectroscopy_analytical}}** | `nmrtist/plotium`, `NMR-READ`, `spectrochempy`, `OpenMS`, `mzmine`, `xcms` |
| 4 | `materials-crystallography` | Materials Science & Crystallography · 材料化学与晶体学 | {{dom_materials_crystallography_subs}} | **{{dom_materials_crystallography}}** | `pymatgen`, `atomate2`, `aiida-core`, `gemmi`, `phonopy`, `pycalphad`, `GSAS-II` |
| 5 | `electrochemistry-energy` | Electrochemistry, Batteries & Energy · 电化学、电池与能源 | {{dom_electrochemistry_energy_subs}} | **{{dom_electrochemistry_energy}}** | `PyBaMM`, `impedance.py`, `ixdat`, `pyEQL`, `DRTtools`, `Zfit` |
| 6 | `molecular-dynamics` | Molecular Dynamics & StatMech · 分子动力学与统计力学 | {{dom_molecular_dynamics_subs}} | **{{dom_molecular_dynamics}}** | `lammps`, `gromacs`, `openmm`, `MDAnalysis`, `plumed2`, `jax-md`, `espaloma` |
| 7 | `drug-discovery` | Drug Discovery & Molecular Docking · 药物发现与分子对接 | {{dom_drug_discovery_subs}} | **{{dom_drug_discovery}}** | `AutoDock-Vina`, `gnina`, `TDC`, `REINVENT4`, `openfe`, `oddt` |
| 8 | `chem-eng-thermo` | Chemical Engineering & Thermodynamics · 化工、热力学与动力学 | {{dom_chem_eng_thermo_subs}} | **{{dom_chem_eng_thermo}}** | `cantera`, `RMG-Py`, `idaes-pse`, `CoolProp`, `thermo`, `feos`, `thermokin-rs` |
| 9 | `ml-ai-chemistry` | AI4Chem & ML Potentials · 化学 AI 与机器学习势 | {{dom_ml_ai_chemistry_subs}} | **{{dom_ml_ai_chemistry}}** | `mace`, `mattergen`, `mattersim`, `orb-models`, `deepmd-kit`, `chemprop` |
| 10 | `education-curated` | Education, Calculators & Curated Lists · 化学教学、计算与导航 | {{dom_education_curated_subs}} | **{{dom_education_curated}}** | `mendeleev`, `awesome-python-chemistry`, `psi4numpy`, `Organic-Chemistry-Graph` |
| 11 | `viz-plotting` | Molecular Visualization & Plotting · 分子可视化与化学绘图 | {{dom_viz_plotting_subs}} | **{{dom_viz_plotting}}** | `molstar`, `3Dmol.js`, `ketcher`, `avogadrolibs`, `pymatviz`, `VMD` |
| 12 | `biochem-structural` | Biochemistry & Structural Biology · 生化与结构生物学交叉 | {{dom_biochem_structural_subs}} | **{{dom_biochem_structural}}** | `alphafold3`, `boltz`, `Protenix`, `chai-lab`, `biotite`, `bio-rs` |
| 13 | `synthesis-catalysis` | Organic Synthesis & Catalysis · 有机合成、反应与催化 | {{dom_synthesis_catalysis_subs}} | **{{dom_synthesis_catalysis}}** | `ord-schema`, `rxnmapper`, `AiZynthFinder`, `chemcrow-public` |
| 14 | `lab-automation-eln` | Lab Automation, Robotics & ELN · 实验室自动化与数据管理 | {{dom_lab_automation_eln_subs}} | **{{dom_lab_automation_eln}}** | `opentrons`, `pylabrobot`, `chemotion_ELN`, `elabftw`, `datalab`, `olympus` |

<!-- /oci:sort-rows -->

---

## Mathematical & Algorithmic Foundations

> **Full 8-Chapter Technical Monograph**: [**`docs/METHODOLOGY_AND_ARCHITECTURE.md`**](docs/METHODOLOGY_AND_ARCHITECTURE.md) ([简体中文版](docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md)) derives every ranking equation, trap guard, deduplication homomorphism, and client retrieval complexity bound—backed by **20 automated checks** in [`scripts/verify_methodology.py`](scripts/verify_methodology.py).

<div align="center">
<img src="docs/assets/analytics-math-panels.svg" width="920" alt="GitHub star concentration (Gini {{gini}}), source counts, impact and recency scores. The top 1% of GitHub repositories account for {{top1_pct}}% of stars.">
</div>

### 1. Multi-Platform Normalized Quality Score (`compute_quality_and_flags`)

Heterogeneous popularity signals across 13 platforms are mapped onto a bounded scalar score $`Q(r) \in [1.0, 100.0]`$ combining platform-calibrated impact $`I_p`$, exponential maintenance recency $`R(\Delta t)`$, engineering hygiene $`H_{\mathrm{hyg}} \in [0, 20]`$, provenance $`P_{\mathrm{prov}} \in [0, 13]`$, and an explicit `-18` archive penalty:

```math
Q(r) = \operatorname{clip}_{[1,100]}\!\Bigl(I_p(s, d) + 22\,e^{-\Delta t/365} + H_{\mathrm{hyg}}(r) + \min\!\bigl(13, \tfrac{1}{10}S_{\mathrm{rel}}\bigr) - 18\,\mathbf{1}_{\mathrm{arch}}\Bigr),
```

where GitHub impact saturates cleanly at $`s^{\star} = 10^{45/13.5} - 1 \approx 2{,}153.43`$ stars ($`I_{\mathrm{GH}}(s) = \min(45,\, 13.5\log_{10}(s+1))`$) and recency halves every $`t_{1/2} = 365\ln 2 \approx 253.00`$ days.

### 2. Empirical Star Concentration (Gini $`G`$) & Niche-Gem Detection

Across all $`N = {{gh_tex}}`$ GitHub chemistry repositories ordered by stars, the empirical Gini coefficient reveals extreme skew:

```math
G = \frac{\sum_{i=1}^{N}(2i - N - 1)\,s_{(i)}}{N\sum_{i=1}^{N} s_{(i)}} = {{gini}} \qquad (\text{top }1\% = {{top1_pct}}\%\text{ of stars},\;\; s < 60\text{ accounts for }{{lt60_pct}}\%).
```

Naive star sorting hides specialized tools like `nmrtist/plotium` or `rohankishore/Plotium`. OpenChemIndex surfaces **{{niche}} active Niche Gems** (`{{niche_pct}}%` of the catalog) via:

```math
\mathrm{IsNicheGem}(r) \iff \neg\mathrm{archived} \;\land\; s < 60 \;\land\; (\Delta t \le 365 \lor \mathrm{has\_release}) \;\land\; S_{\mathrm{rel}} \ge 35.
```

### 3. Capture–Recapture Multi-Channel Complementarity

Every record packs a 27-bit source mask $`\sigma_i`$: **{{ch1}} entries (`{{ch1_pct}}%`)** are recalled by one specialized channel alone ($`\operatorname{popcount}(\sigma_i)=1`$), while **{{ch_multi}} entries (`{{ch_multi_pct}}%`)** are cross-verified across 2–{{ch_max}} independent channels (`{{ch2}}` 2-channel, `{{ch3}}` 3-channel, `{{ch4p}}` 4+ channel).

---

## Architecture & Weekly Automation

<div align="center">
<img src="docs/assets/architecture-pipeline.svg" width="920" alt="Weekly data flow from {{platforms_n}} platforms through deduplication, classification and validation to the catalog, metadata, Chinese descriptions and changelog.">
</div>

| Path | Role & Contents |
|---|---|
| [`scripts/taxonomy.py`](scripts/taxonomy.py) | 14 domains, 62 subcategories, 13 platforms, 27 sources, trap guards & quality scoring |
| [`scripts/crawl_*.py`](scripts/) · [`sync_refresh.py`](scripts/) | GitHub 7-channel crawler, GitLab/Bitbucket/pkg crawlers, `crawl_ecosystems_ext.py` (PyPI/Julia/MATLAB/DebiChem/Spack), science/AI crawlers & GraphQL live refresh |
| [`scripts/merge_all_platforms.py`](scripts/merge_all_platforms.py) · [`normalizers.py`](scripts/normalizers.py) | Cross-platform slug/DOI/homepage deduplication, SPDX/language/URL normalization & 21-column JSON builder |
| [`scripts/catalog_consolidate.py`](scripts/catalog_consolidate.py) · [`data/tool_aliases.json`](data/tool_aliases.json) | One card per tool: folds registry listings into `packages.json`, drops homonyms (Dell XPS, Orca Slicer, Ansible Molecule), fake software installers, unofficial copies and npm packages that only claim a repository |
| [`data/guides.json`](data/guides.json) | {{guides_n}} curated bilingual task guides for the Guides tab; unit tests check that every tool is in the catalog |
| [`scripts/verify_catalog.py`](scripts/verify_catalog.py) · [`verify_methodology.py`](scripts/verify_methodology.py) | Strict schema/hygiene/benchmark gate + {{methodology_checks_n}}-check mathematical, conservation & empirical verification suite |
| [`scripts/gen_visuals.py`](scripts/gen_visuals.py) · [`check_math.mjs`](scripts/check_math.mjs) | Pure-Python deterministic EN/ZH SVG figure generator (`docs/assets/`) & MathJax/link linter |
| [`data/`](data/) · [`public/data/`](public/data/) | {{seeds_gh_n}} GitHub seeds, {{seeds_ngh_n}} non-GitHub seeds, {{topics_n}} strict topics, `repos.json` (`{{repos_mb}} MB`), `meta.json`, `desc_zh.json` (`{{desc_zh_n}}` curated ZH) |
| [`src/`](src/) | React 19 + TypeScript + Tailwind v4 web atlas (`InsightsView` reliability/hygiene, Lorenz & license analytics, structured operator & ZH↔EN synonym search `6.24 ms` avg); WebGL2 glass controls from [Liquid Glass UI](https://github.com/bilalgursen/liquid-glass) (MIT, [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)) |
| [`.github/workflows/`](.github/workflows/) | [`ci.yml`](.github/workflows/ci.yml) (Python/MathJax/SVG/Vite verification) & [`weekly-sync.yml`](.github/workflows/weekly-sync.yml) (Monday `03:00 UTC` auto-sync + Pages deploy) |

---

## Quick Start & Programmatic Usage

### Run the Web Atlas Locally

```bash
git clone https://github.com/FelixJiashengFu/open-chem-index.git
cd open-chem-index
npm ci
npm run dev      # local Vite dev server
npm run build    # production bundle -> dist/
```

### Fast Incremental Live Refresh (Requires `gh auth login` or `GITHUB_TOKEN`)

```bash
python3 -u scripts/sync_refresh.py --top-n 600 --lookback-days 8
python3 -u scripts/merge_all_platforms.py --mode weekly
python3 scripts/verify_catalog.py
python3 scripts/verify_methodology.py
python3 scripts/gen_visuals.py
python3 scripts/render_docs.py   # re-render README & methodology numbers from the new catalog
```

After changing merge rules, aliases or seeds, re-apply them to the published snapshot without a new crawl (keeps its sync date):

```bash
python3 -u scripts/merge_all_platforms.py --rebuild
```

### Query `public/data/repos.json` Directly in Python

```python
import json

meta = json.load(open("public/data/meta.json", encoding="utf-8"))
raw = json.load(open("public/data/repos.json", encoding="utf-8"))
fields = raw["fields"]  # 21 compact columns

nmr_bit = 1 << next(i for i, d in enumerate(meta["domains"]) if d["id"] == "spectroscopy-analytical")
nmr_tools = [
    dict(zip(fields, row))
    for row in raw["rows"]
    if (row[10] & nmr_bit) and ("nmr" in row[0].lower() or "nmr" in " ".join(row[13]).lower())
]
print(f"Found {len(nmr_tools)} NMR/spectroscopy tools; top-1: {nmr_tools[0]['fullName']} (Q={nmr_tools[0]['quality']})")
```

---

## Verification, CI & License

```bash
# 1. Python taxonomy, trap-guard, deduplication & docs-render unit tests
python3 -m unittest discover -s scripts/tests -v

# 2. Catalog integrity & cross-platform benchmark gate
python3 scripts/verify_catalog.py

# 3. {{methodology_checks_n}}-check mathematical, conservation, Gini & seed recall verification
python3 scripts/verify_methodology.py

# 3b. Every number in this README is rendered from docs/templates/*.tpl + public/data
python3 scripts/render_docs.py --check

# 4. Deterministic SVG generation & MathJax/link validation
python3 scripts/gen_visuals.py
(cd scripts && npm ci) && node scripts/check_math.mjs README.md README.zh-CN.md docs/METHODOLOGY_AND_ARCHITECTURE.md docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md

# 5. TypeScript build & 30-query client latency benchmark (< 60 ms)
npm run build && node scripts/verify_frontend.mjs
```

* **License**: [`MIT License`](LICENSE).
* **Author & Sister Projects**: **Fe** ([@FelixJiashengFu](https://github.com/FelixJiashengFu)) · [chem-rs](https://github.com/FelixJiashengFu/chem-rs) · [thermokin-rs](https://github.com/FelixJiashengFu/thermokin-rs) · [NMR-READ](https://github.com/FelixJiashengFu/NMR-READ) · [bio-rs](https://github.com/FelixJiashengFu/bio-rs) · [sno-rs](https://github.com/FelixJiashengFu/sno-rs) · [chem-research-molastria](https://github.com/FelixJiashengFu/chem-research-molastria) · [Organic-Chemistry-Graph](https://github.com/FelixJiashengFu/Organic-Chemistry-Graph) · [nmr-walkthrough](https://github.com/FelixJiashengFu/nmr-walkthrough).
