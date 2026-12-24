# Methodology, Mathematical Foundations, and System Architecture

**English** · [简体中文](METHODOLOGY_AND_ARCHITECTURE.zh-CN.md) · [← Back to README](../README.md)

OpenChemIndex is a deterministic, multi-platform chemistry discovery, deduplication, and retrieval system spanning **13 global hosting platforms**, **27 discovery channels**, **14 primary chemistry domains**, and **62 granular subcategories**. Rather than relying on raw GitHub star counts or fragile single-tag queries, every record in [`public/data/repos.json`](../public/data/repos.json) passes explicit statistical, bitmask-algebraic, and deduplication invariants implemented across [`scripts/`](../scripts/) and [`src/`](../src/).

All numerical formulas, thresholds, and empirical measurements below are independently verified by **{{methodology_checks_n}} automated checks** in [`scripts/verify_methodology.py`](../scripts/verify_methodology.py), with every mathematical expression checked by MathJax via [`scripts/check_math.mjs`](../scripts/check_math.mjs).

---

## Contents

1. [Multi-Platform Discovery Topology & 27-Channel Capture–Recapture](#1-multi-platform-discovery-topology--27-channel-capturerecapture)
2. [Trap-Resistant Relevance Scoring & Negative Boundary Guards (`score_chemistry_relevance`)](#2-trap-resistant-relevance-scoring--negative-boundary-guards-score_chemistry_relevance)
3. [Multi-Label Bitmask Taxonomy, Shannon Entropy & Co-Occurrence (`classify_repo`)](#3-multi-label-bitmask-taxonomy-shannon-entropy--co-occurrence-classify_repo)
4. [Multi-Platform Normalized Quality Score, Logarithmic Saturation & Exponential Decay (`compute_quality_and_flags`)](#4-multi-platform-normalized-quality-score-logarithmic-saturation--exponential-decay-compute_quality_and_flags)
5. [Long-Tail Star Concentration (Lorenz Curve, Gini Coefficient) & Niche-Gem Detection](#5-long-tail-star-concentration-lorenz-curve-gini-coefficient--niche-gem-detection)
6. [Canonical Identity Resolution & Cross-Platform Deduplication Homomorphism (`merge_all_platforms`)](#6-canonical-identity-resolution--cross-platform-deduplication-homomorphism-merge_all_platforms)
7. [Columnar Bitmask Encoding & Sub-60ms Client-Side Retrieval (`loadCatalog.ts`, `searchEngine.ts`)](#7-columnar-bitmask-encoding--sub-60ms-client-side-retrieval-loadcatalogts-searchenginets)
8. [Fault-Tolerant Weekly Automation & Theory ↔ Code ↔ Verification Map](#8-fault-tolerant-weekly-automation--theory--code--verification-map)

---

## 1. Multi-Platform Discovery Topology & 27-Channel Capture–Recapture

Scientific chemistry software is fragmented across code forges (`github`, `gitlab`, `sourceforge`), language package registries (`conda-pypi`, `cran-bioc`, `julia-matlab`, `maven`), AI and archive hubs (`huggingface`, `zenodo`), peer-reviewed journals (`journals`), curated biological/spectroscopic directories (`biotools-rsd`, `spectro-dir`), and standalone research websites (`academic-web`).

Each verified record $`r_i \in \mathcal{C}`$ carries a 27-bit provenance bitmask $`\sigma_i \in [1, 2^{27}-1]`$ encoding which discovery channels $`s \in \mathcal{S}`$ (`len(SOURCES) == 27`) recalled it:

```math
\sigma_i = \sum_{k=0}^{26} \mathbf{1}_{\{s_k \text{ recalled } r_i\}}\,2^k,
\qquad
c_i = \operatorname{popcount}(\sigma_i) \ge 1.
```

Across the live catalog of **{{total}}** verified tools (**{{gh}}** GitHub + **{{non_gh}}** non-GitHub), capture–recapture multiplicity $`c_i`$ measures channel complementarity:
- **{{ch1}} tools (`{{ch1_pct}}%`)** are recalled by a single specialized channel ($`c_i = 1`$), proving why 27 distinct channels are essential to avoid blind spots (such as zero-topic repositories like `nmrtist/plotium` or European institutional GitLab codes like `ase/ase` and `OpenMolcas`).
- **{{ch_multi}} tools (`{{ch_multi_pct}}%`)** are independently cross-verified by two or more channels ({{ch2}} with $`c_i=2`$, {{ch3}} with $`c_i=3`$, and {{ch4p}} with $`c_i \ge 4`$).

---

## 2. Trap-Resistant Relevance Scoring & Negative Boundary Guards (`score_chemistry_relevance`)

Broad chemistry keywords collide systematically with unrelated software ecosystems (`polymer` webcomponents, `NMR` Numeraire crypto tokens, OS `battery` status widgets, audio `DFT` / `FFT` spectrum visualizers, `Flask` web microframeworks, `Ansible Molecule`, and `Crystal` programming language).

[`score_chemistry_relevance`](../scripts/taxonomy.py#L435) combines an explicit seed bypass (`120` pts), fork exclusion (`-50` pts), domain-specific negative boundary predicates (`TRAP_RE` plus contextual Web/Crypto/DSP guards requiring $`\ge 2`$ unique strong chemistry terms or a strict chemistry topic to override), and additive provenance + metadata evidence:

```math
S_{\mathrm{rel}}(r) = \sum_{s \in \sigma(r)} w_s + w_{\mathrm{org}}\mathbf{1}_{\mathrm{org}} + w_{\mathrm{topic}}\bigl(\lvert T \cap T_{\mathrm{strict}}\rvert\bigr) + w_{\mathrm{chem}}\bigl(\lvert U_{\mathrm{chem}}\rvert\bigr) + w_{\mathrm{meta}}(r).
```

Every trap in `FORBIDDEN_TRAPS` (`home-assistant/frontend`, `electron/electron`, `pallets/flask`, `crystal-lang/crystal`, `ansible/molecule`, `seleniumhq/selenium`) plus domain-boundary traps (`nmr_crypto`, `battery_os`, `dft_dsp`, `polymer_web`) is strictly rejected and guarded by automated unit tests ([`test_taxonomy.py`](../scripts/tests/test_taxonomy.py)) and catalog gates ([`verify_catalog.py`](../scripts/verify_catalog.py), Check #14 in [`verify_methodology.py`](../scripts/verify_methodology.py)).

---

## 3. Multi-Label Bitmask Taxonomy, Shannon Entropy & Co-Occurrence (`classify_repo`)

Modern chemistry tools cross traditional boundaries (for instance, `ACEsuit/mace` spans `ml-ai-chemistry` and `materials-crystallography`; `FelixJiashengFu/thermokin-rs` bridges `chem-eng-thermo` and `electrochemistry-energy`). OpenChemIndex encodes domain membership via a 14-bit integer mask $`m_i^{\mathrm{dom}} \in [1, 2^{14}-1]`$ together with a canonical primary domain index $`d_i^{\star} \in \{0,\dots,13\}`$ satisfying the membership invariant:

```math
m_i^{\mathrm{dom}} = \sum_{d \in D_i} 2^d \neq 0,
\qquad
\bigl(m_i^{\mathrm{dom}} \mathbin{\&} 2^{d_i^\star}\bigr) \neq 0.
```

Across all **{{total}}** entries and **{{subs_n}} subcategories**, total domain assignments sum to $`\sum_{d=0}^{13} N_d = {{dom_assign_tex}}`$, yielding a multi-label density of **{{avg_doms}} domains per tool**. Defining normalized empirical domain proportions $`p_d = N_d / \sum_{k=0}^{13} N_k`$, the Shannon diversity entropy is:

```math
H(D) = -\sum_{d=0}^{13} p_d \log_2 p_d = {{entropy}}\text{ bits}
\qquad
\left(\frac{H(D)}{\log_2 14} = {{entropy_pct}}\%\text{ of maximum uniformity}\right).
```

High normalized entropy ($`{{entropy_pct}}\%`$) confirms balanced coverage across quantum chemistry, cheminformatics, spectroscopy, materials science, electrochemistry, molecular dynamics, AI4Chem, drug discovery, chemical engineering, synthesis, visualization, lab automation, biochemistry, and education.

---

## 4. Multi-Platform Normalized Quality Score, Logarithmic Saturation & Exponential Decay (`compute_quality_and_flags`)

Because a BioConductor R package, a Zenodo DOI archive, a Hugging Face model card, and a flagship GitHub library accumulate vastly different popularity signals, [`compute_quality_and_flags`](../scripts/taxonomy.py#L762) maps heterogeneous impact metrics onto a unified, bounded scalar quality score $`Q(r) \in [1.0, 100.0]`$:

```math
Q(r) = \operatorname{clip}_{[1,100]}\!\Bigl(I_p(s, d) + R(\Delta t) + H_{\mathrm{hyg}}(r) + P_{\mathrm{prov}}(r) - 18\,\mathbf{1}_{\mathrm{archived}}\Bigr).
```

### 4.1 Platform-Specific Impact Compression $`I_p(s, d) \in [0, 45]`$

For GitHub repositories with star count $`s \ge 0`$, impact scales logarithmically and saturates cleanly at $`45.0`$ points:

```math
I_{\mathrm{GH}}(s) = \min\!\bigl(45.0,\; 13.5\log_{10}(s + 1)\bigr),
\qquad
s^{\star} = 10^{45/13.5} - 1 \approx 2{,}153.43\text{ stars}.
```

Beyond the saturation knee $`s^{\star} \approx 2{,}153`$ stars, megastar repos gain no extra impact points—preventing mega-popular repositories from drowning out domain-critical tools with $`200\text{–}2{,}000`$ stars. Non-GitHub platforms combine stars/likes, log-scaled downloads ($`\log_{10}(d+1)`$), and curated registry floors (`26–28` points for seeds, `18–20` points for curated spectroscopic/biological directories).

### 4.2 Exponential Maintenance Recency Decay $`R(\Delta t) \in [0, 22]`$

Active maintenance decays smoothly with elapsed days $`\Delta t \ge 0`$ since last commit or release:

```math
R(\Delta t) = 22.0 \exp\!\left(-\frac{\Delta t}{365}\right),
\qquad
t_{1/2} = 365\ln 2 \approx 253.00\text{ days},
\qquad
R(365) = \frac{22}{e} \approx 8.093.
```

### 4.3 Engineering Hygiene, Provenance & Archive Penalty

- **Hygiene $`H_{\mathrm{hyg}} \in [0, 20]`$**: `8` pts for tagged release (`release_tag`), `6` pts for explicit SPDX license, `6` pts for substantive description ($`\ge 15`$ chars).
- **Provenance $`P_{\mathrm{prov}} \in [0, 13]`$**: $`\min(13.0, S_{\mathrm{rel}} / 10.0)`$.
- **Archive Penalty**: `-18.0` pts when `is_archived` is true (verified exact in Check #4).

Across all {{total}} records, the empirical quality distribution spans $`[{{q_min}}, {{q_max}}]`$ with median **{{q_median}}** and mean **{{q_mean}}**.

---

## 5. Long-Tail Star Concentration (Lorenz Curve, Gini Coefficient) & Niche-Gem Detection

Ordering GitHub repositories by non-decreasing stars $`s_{(1)} \le s_{(2)} \le \dots \le s_{(N)}`$ ($`N = {{gh_tex}}`$), the empirical Gini concentration coefficient is:

```math
G = \frac{\sum_{i=1}^{N} (2i - N - 1)\,s_{(i)}}{N \sum_{i=1}^{N} s_{(i)}} = {{gini}}.
```

This extreme skewness ($`G = {{gini}}`$, where the **top 1% of repositories hold {{top1_pct}}% of all stars** while **{{lt60_pct}}% of GitHub chemistry repositories have fewer than 60 stars**) mathematically motivates OpenChemIndex's **Niche Gem** detector (`flags & 4`):

```math
\mathrm{IsNicheGem}(r) \iff \neg \mathrm{archived} \;\land\; s < 60 \;\land\; \bigl(\Delta t \le 365 \lor \mathrm{has\_release}\bigr) \;\land\; S_{\mathrm{rel}} \ge 35.
```

For non-GitHub repositories, the activity horizon extends to $`\Delta t \le 540`$ days with an upper download cap ($`d < 50{,}000`$). Across the live catalog, **{{niche}} tools (`{{niche_pct}}%`)** qualify as active Niche Gems—surfacing specialized tools such as `nmrtist/plotium`, `rohankishore/Plotium`, and `cheminfo/nmr-parser`.

---

## 6. Canonical Identity Resolution & Cross-Platform Deduplication Homomorphism (`merge_all_platforms`)

[`merge_all_platforms.py`](../scripts/merge_all_platforms.py) merges upstream crawls and seeds without creating duplicate cards via a two-tier canonical equivalence relation:

1. **GitHub Slug Homomorphism**: [`extract_github_slug`](../scripts/normalizers.py) maps arbitrary GitHub URLs (`https://www.github.com/RDKit/rdkit.git`, `/releases/...`) into lowercase canonical `owner/repo` keys while filtering non-repository routes (`topics`, `orgs`, `marketplace`). Whenever a Conda, PyPI, CRAN, Zenodo, bio.tools, or OpenAlex record references an existing GitHub slug, its channel bitmask (`src_mask`), executable install command (`prefer_install_cmd`), homepage, and peer-review bit (`flags & 8`) fold directly into the canonical GitHub record.
2. **DOI, Normalized URL & Homepage Equivalence**: External items additionally deduplicate across normalized DOIs ([`extract_doi`](../scripts/normalizers.py)), stripped canonical URLs (`https://host/path`), non-generic lab/project homepages, and `(platform, id)` pairs, while [`normalizers.py`](../scripts/normalizers.py) enforces case-invariant SPDX licenses, language aliases, and safe HTTP URLs—guaranteeing **zero duplicate `full_name` keys** across all $`{{total_tex}}`$ records (Check #15).

---

## 7. Columnar Bitmask Encoding & Sub-60ms Client-Side Retrieval (`loadCatalog.ts`, `searchEngine.ts`)

To deliver instant filtering across {{total}} entries in the browser with zero backend servers, `public/data/repos.json` packs each record into a compact **{{fields_n}}-element columnar tuple** with dictionary-encoded language (`langIdx`) and license (`licIdx`) indices plus integer bitmasks (`flags`, `domMask`, `srcMask`). Measured across the entire live catalog:
- Columnar `repos.json`: **`{{repos_mb}} MB`** vs equivalent keyed object JSON (**`{{keyed_mb}} MB`**) — a **{{compression}}× compression ratio** (**{{savings_pct}}% payload reduction**, ~`{{repos_gz_mb}} MB` over gzip).
- Client hydration ([`hydrateCatalog`](../src/data/loadCatalog.ts#L38)): pre-lowers strings, builds unified search haystacks (`searchAllLower`), sanitizes URLs (`safeHttpUrl`), caches mask-to-metadata expansion maps (`domMetaCache`, `srcMetaCache`), and merges `public/data/desc_zh.json` (`{{desc_zh_n}}` curated entries) in **`67.18 ms`** (with retry-backoff fetch resilience).
- Query execution ([`filterAndSortRepos`](../src/data/searchEngine.ts#L24)): parses structured operators (`lang:`, `license:`, `platform:`, `domain:`, `stars:>`, `-negation`, `"exact"`) and 40 ZH↔EN chemistry synonym groups alongside bitwise `AND` predicates (`domMask & domBit`, `srcMask & srcBit`) in **`6.24 ms` average (`26.22 ms` max)** across 30 benchmark queries (Check gate: `< 60 ms`).

---

## 8. Fault-Tolerant Weekly Automation & Theory ↔ Code ↔ Verification Map

Every Monday at `03:00 UTC`, [`.github/workflows/weekly-sync.yml`](../.github/workflows/weekly-sync.yml) snapshots `public/data/{meta,repos}.json`, runs incremental multi-platform crawlers (including [`crawl_ecosystems_ext.py`](../scripts/crawl_ecosystems_ext.py) for PyPI, Julia, MATLAB, DebiChem, and Spack—failing soft per external connector and carrying over verified snapshots on transient outages), runs `merge_all_platforms.py` (with `--reclassify` in full mode and an `>= 85%` catalog circuit breaker), enforces `verify_catalog.py` and `verify_methodology.py`, regenerates all deterministic SVGs via `gen_visuals.py`, rebuilds the Vite app (including live Reliability & Hygiene telemetry in `InsightsView.tsx`), and deploys to GitHub Pages.

| Concept / Invariant | Mathematical Expression / Definition | Source Implementation | Automated Check |
|---|---|---|---|
| Provenance Bitmask | $`\sigma_i = \sum_{k=0}^{26} \mathbf{1}_k 2^k`$, $`\operatorname{popcount}(\sigma_i)\ge 1`$ | [`taxonomy.py`](../scripts/taxonomy.py#L282) | [`verify_methodology.py`](../scripts/verify_methodology.py) #10, #18 |
| Trap-Guard Boundaries | Negative regex + Web/Crypto/DSP/Homonym guards | [`taxonomy.py`](../scripts/taxonomy.py#L586) | [`test_taxonomy.py`](../scripts/tests/test_taxonomy.py), #14 |
| Multi-Label Bitmask | $`m_i^{\mathrm{dom}} \neq 0`$, $`(m_i^{\mathrm{dom}} \mathbin{\&} 2^{d_i^\star}) \neq 0`$ | [`taxonomy.py`](../scripts/taxonomy.py) | [`verify_methodology.py`](../scripts/verify_methodology.py) #9, #17 |
| Impact Saturation Knee | $`I_{\mathrm{GH}} = \min(45, 13.5\log_{10}(s+1))`$ ($`s^\star = 2{,}153`$) | [`taxonomy.py`](../scripts/taxonomy.py) | [`verify_methodology.py`](../scripts/verify_methodology.py) #1, #3 |
| Recency Half-Life | $`R(\Delta t) = 22 e^{-\Delta t/365}`$ ($`t_{1/2} = 253\text{ d}`$) | [`taxonomy.py`](../scripts/taxonomy.py) | [`verify_methodology.py`](../scripts/verify_methodology.py) #2, #4 |
| Star Lorenz & Gini | $`G = \frac{\sum (2i-N-1)s_{(i)}}{N\sum s_{(i)}} = {{gini}}`$ | [`InsightsView.tsx`](../src/components/InsightsView.tsx) | [`verify_methodology.py`](../scripts/verify_methodology.py) #11, #12 |
| Partition Conservation | Platforms = Languages = Licenses = $`{{total_tex}}`$ | [`merge_all_platforms.py`](../scripts/merge_all_platforms.py) | [`verify_methodology.py`](../scripts/verify_methodology.py) #5–#7, #15 |
| Canonical Dedup | `extract_github_slug` + DOI + normalized URL/homepage | [`normalizers.py`](../scripts/normalizers.py), [`merge_all_platforms.py`](../scripts/merge_all_platforms.py) | [`test_merge_dedup.py`](../scripts/tests/test_merge_dedup.py), #13 |
| Columnar Client Retrieval | {{fields_n}}-col tuple (`{{compression}}×`), operators + bitmask filter (`6.24 ms` avg) | [`loadCatalog.ts`](../src/data/loadCatalog.ts), [`searchEngine.ts`](../src/data/searchEngine.ts) | [`verify_frontend.mjs`](../scripts/verify_frontend.mjs), #19 |
