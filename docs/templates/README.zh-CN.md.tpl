<div align="center">

<img src="docs/assets/logo.svg" width="96" alt="OpenChemIndex logo">

<h1>OpenChemIndex · 全球多平台开源化学工具图谱</h1>

<p><b>全面收录开源化学、波谱分析、量子化学、分子模拟、材料晶体、电化学与 AI4Chem 的多平台全景图谱</b><br>
{{total}} 个已核验工具 · {{platforms_n}} 大全球平台 · {{sources_n}} 条发现通道 · {{domains_n}} 大化学学科 · {{subs_n}} 个子方向 · 亚 60 ms 中英双语检索</p>

<p>
  <a href="https://felixjiashengfu.github.io/open-chem-index/"><img alt="在线图谱 {{total}} 工具" src="https://img.shields.io/badge/%E5%9C%A8%E7%BA%BF%E5%9B%BE%E8%B0%B1-{{total_url}}%20%E5%B7%A5%E5%85%B7-0284c7?style=flat-square"></a>
  <a href="#生态全景13-大代码与科研平台"><img alt="13 大平台 27 通道" src="https://img.shields.io/badge/%E8%A6%86%E7%9B%96%E5%B9%B3%E5%8F%B0-13%20%C2%B7%2027%20%E9%80%9A%E9%81%93-0f766e?style=flat-square"></a>
  <a href="#14-大化学学科覆盖全景"><img alt="14 学科 62 子方向" src="https://img.shields.io/badge/%E5%8C%96%E5%AD%A6%E5%AD%A6%E7%A7%91-14%20%C2%B7%2062%20%E5%AD%90%E6%96%B9%E5%90%91-ea580c?style=flat-square"></a>
  <a href="docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md"><img alt="{{methodology_checks_n}} 项数理核验" src="https://img.shields.io/badge/%E6%95%B0%E7%90%86%E6%A0%B8%E9%AA%8C-{{methodology_checks_n}}%20%E9%A1%B9%E9%80%9A%E8%BF%87-15803d?style=flat-square"></a>
  <a href=".github/workflows/ci.yml"><img alt="CI 自动化验证" src="https://img.shields.io/badge/CI-Python%20%2B%20MathJax%20%2B%20Vite-2563eb?style=flat-square"></a>
  <a href="LICENSE"><img alt="MIT 开源协议" src="https://img.shields.io/badge/%E5%8D%8F%E8%AE%AE-MIT-4f46e5?style=flat-square"></a>
</p>

<p><a href="README.md">English</a> · <b>简体中文</b></p>

<p>
  <a href="https://felixjiashengfu.github.io/open-chem-index/"><strong>▶ 在线网页图谱</strong></a> ·
  <a href="#项目简介">项目简介</a> ·
  <a href="#生态全景13-大代码与科研平台">生态全景 (13)</a> ·
  <a href="#14-大化学学科覆盖全景">学科分类 (14)</a> ·
  <a href="#数理模型与核心算法">数理与方法论</a> ·
  <a href="#系统架构与每周自动同步">架构与流水线</a> ·
  <a href="#快速开始与编程调用">快速开始</a> ·
  <a href="#自动化校验ci-与开源协议">校验与协议</a>
</p>

<p align="center"><a href="https://github.com/FelixJiashengFu/open-chem-index#start-of-content" title="打开仓库后，点击右上角的 Star"><img src=".github/star-zh.svg" width="182" height="36" alt="在 GitHub 点星 · open-chem-index"></a></p>

<img src="docs/assets/hero-preview.zh.svg" width="920" alt="各学科的收录量和学科交集。条形图列出 {{domains_n}} 个学科的数量与占比，热图显示每对学科共有的条目数。">

<sub>图 A 的占比以全库 {{total}} 条记录为分母，同一条记录可归入多个学科。图 B 的行列沿用图 A 的学科编号，斜线表示同一学科。</sub>

</div>

---

## 项目简介

化学界的大量核心基础设施并不全在 GitHub 的 `chemistry` 标签之下：欧洲量子化学与分子模拟主力（`ASE`、`GPAW`、`OpenMolcas`、`SIESTA`、`Octopus`、`GROMACS`）主仓托管于 GitLab；R 语言质谱与化学计量学宝库（`xcms`、`ChemoSpec`、`PepsNMR`）发布在 CRAN/Bioconductor；论文随附代码与谱图脚本归档于 Zenodo；分子大模型与机器学习势托管在 Hugging Face；波谱与材料目录散落在 NMRbox 与 ms-utils.org；课题组独立官网维护着 `Multiwfn`、`ORCA`、`VMD`、`GSAS-II`、`Spinach`；同时还有如 [`nmrtist/plotium`](https://github.com/nmrtist/plotium)、[`rohankishore/Plotium`](https://github.com/rohankishore/Plotium) 这类无主题标签、低星标的一线科研作图精品。

**`OpenChemIndex`** 将这 13 类生态统一收敛到一个 **中英双语对照、亚 60 ms 客户端检索引擎、跨平台零重复且每周一自动同步** 的全球图谱中。

<table>
  <tr>
    <td align="center" width="25%"><h3>{{total}}</h3><sub>已核验化学开源工具<br>{{gh}} GitHub · {{non_gh}} 非 GitHub</sub></td>
    <td align="center" width="25%"><h3>13 × 27</h3><sub>集成代码与科研平台<br>覆盖 27 条独立发现通道</sub></td>
    <td align="center" width="25%"><h3>{{niche}}</h3><sub>活跃小众宝藏 (&lt;60★)<br>从 G = {{gini}} 长尾中发掘</sub></td>
    <td align="center" width="25%"><h3>6.24 ms</h3><sub>30 组真实检索平均耗时<br>{{repos_mb}} MB 列式压缩索引 ({{compression}}×)</sub></td>
  </tr>
</table>

| 使用场景 | 入口路径 | 核心能力 |
|---|---|---|
| **在线检索与多维筛选 {{total}} 个工具** | [**Live Web Atlas**](https://felixjiashengfu.github.io/open-chem-index/)（[`src/`](src/)） | 毫秒级结构化检索（`lang:`、`license:`、`stars:>`、`-排除` 与 40 组中英同义词）、14 学科/13 平台筛选、数据卫生度与 Lorenz 洞察、CSV/JSON 导出 |
| **从任务出发，而不是从关键词出发** | [**任务指南**](https://felixjiashengfu.github.io/open-chem-index/?tab=guides) · [`data/guides.json`](data/guides.json) | {{guides_n}} 条中英双语精选路线（分子 DFT、分子动力学、自由能、机器学习势、分子对接、NMR、代谢组学、XRD、电池、MOF、实验室自动化…），串起 {{guide_tools_n}} 个工具，并写明每个工具为什么在这里 |
| **研读 8 章数理与架构专题白皮书** | [`docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md`](docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md) | 从 27 位溯源掩码、Gini $`G={{gini}}`$ 到 $`s^\star=2{,}153\star`$ 对数饱和拐点推导 + {{methodology_checks_n}} 项核验 |
| **编程直接读取紧凑压缩索引** | [`public/data/repos.json`](public/data/repos.json) · [`meta.json`](public/data/meta.json) | {{fields_n}} 列位掩码编码（`{{compression}}×` 压缩比）+ {{desc_zh_n}} 条精编中文简介 [`desc_zh.json`](public/data/desc_zh.json) |
| **推荐新工具或本地运行增量刷新** | [推荐收录表单](https://github.com/FelixJiashengFu/open-chem-index/issues/new?template=submit-repo.yml) · [`scripts/sync_refresh.py`](scripts/sync_refresh.py) | 支持全 13 大平台提交与 GraphQL 批量实时刷新 |

三条核心工程准则：

1. **严苛的抗陷阱负向守卫**：所有候选项目均需通过 [`score_chemistry_relevance`](scripts/taxonomy.py#L586) 词边界陷阱正则与上下文守卫（拦截 `Polymer.js`、`NMR` 加密代币、系统 `battery` 挂件、音频 `DFT`/`FFT`、`Flask`、`OrcaSlicer`、`XNALara .xps`、`rietveld` 代码审查、`sans` 字体与取证、`xtb` 外汇接口，同时保证纯化学组织项目优先豁免），并由单元测试与自动化门禁强制守护。
2. **跨平台同态零重复去重**：当 Conda、PyPI、CRAN、Zenodo、bio.tools 或 OpenAlex 记录与已收录项目共享 GitHub slug、DOI 或非泛化官方主页时，[`merge_all_platforms.py`](scripts/merge_all_platforms.py) 将其通道位掩码、经 [`normalizers.py`](scripts/normalizers.py) 规范化的协议/安装命令与同行评议标记并入主卡片。完全没有链接的登记条目，由 [`catalog_consolidate.py`](scripts/catalog_consolidate.py) 仅在同名之外另有证据（描述用词、所有者、人工核对的 [`tool_aliases.json`](data/tool_aliases.json)）时合并，于是 {{folded_cards_n}} 张工具卡片在 [`packages.json`](public/data/packages.json) 中列出 {{folded_listings_n}} 个发布渠道，而不再重复出现，确保**一个工具一张卡片**、全库 {{total}} 条记录的 `full_name` **零重复**。
3. **全库分区守恒与确定性输出**：平台、编程语言与开源协议统计总和严格等于 $`{{total_tex}}`$；[`scripts/gen_visuals.py`](scripts/gen_visuals.py) 在重复运行间输出字节级完全一致的 XML 矢量图。

---

## 生态全景（13 大代码与科研平台）

<div align="center">
<img src="docs/assets/ecosystem-panorama.zh.svg" width="920" alt="平台收录量的对数点图和语言、许可证分布。全库有 {{non_gh_pct}}% 的条目来自 GitHub 以外的平台。">
</div>

<!-- oci:sort-rows col=4 -->

| # | Platform ID | 覆盖生态与发现来源 | 收录数量 | 占比 |
|---:|---|---|---:|---:|
| 0 | `github` | {{topics_n}} 个严格化学 Topic、{{readme_n}} 条 README 深度检索、{{orgs_n}} 个化学组织、{{awesome_n}} 个 Awesome 清单、JOSS、crates.io、npm 与 {{seeds_gh_n}} 条种子 | **{{plat_github}}** | {{plat_github_pct}}% |
| 1 | `biotools-rsd` | ELIXIR `bio.tools` 科研工具目录、Research Software Directory (RSD) 与 Galaxy ToolShed | **{{plat_biotools_rsd}}** | {{plat_biotools_rsd_pct}}% |
| 2 | `huggingface` | Hugging Face 化学/材料大模型、分子基准数据集与交互式 Spaces 应用 | **{{plat_huggingface}}** | {{plat_huggingface_pct}}% |
| 3 | `zenodo` | Zenodo 与 Figshare 带 DOI 永久归档科研软件、计算脚本与随刊代码 | **{{plat_zenodo}}** | {{plat_zenodo_pct}}% |
| 4 | `cran-bioc` | R 语言 CRAN ChemPhys 视图（`ChemoSpec`、`PepsNMR`）与 Bioconductor 质谱/组学包（`xcms`、`Spectra`） | **{{plat_cran_bioc}}** | {{plat_cran_bioc_pct}}% |
| 5 | `spectro-dir` | 垂直科研名录：`NMRbox` 核磁目录、`ms-utils.org` 质谱目录与 `AiiDA` / Materials Cloud 插件库 | **{{plat_spectro_dir}}** | {{plat_spectro_dir_pct}}% |
| 6 | `gitlab` | `GitLab.com`、科研院所自建 GitLab（MPCDF/FZJ/INRIA/GSI/KTH）与 Bitbucket（`ase`、`OpenMolcas`、`SIESTA`） | **{{plat_gitlab}}** | {{plat_gitlab_pct}}% |
| 7 | `journals` | OpenAlex 8 种同行评议期刊（`J. Cheminformatics`、`JCIM`、`JCC`、`JCTC`、`SoftwareX`、`CPC`、`Digital Discovery`、`Analytical Chemistry`）；介绍已收录工具的论文会并入该工具卡片，论文卡片显示被引数而非 Stars | **{{plat_journals}}** | {{plat_journals_pct}}% |
| 8 | `sourceforge` | SourceForge 经典开源化学软件（`Jmol`、`Gabedit`、`XDrawChem`、`Elk`、`MPQC`、`SciDAVis`） | **{{plat_sourceforge}}** | {{plat_sourceforge_pct}}% |
| 9 | `maven` | Maven Central Java 化学信息学与光谱依赖库（`CDK`、`OpenChemLib`、`OPSIN`） | **{{plat_maven}}** | {{plat_maven_pct}}% |
| 10 | `conda-pypi` | Conda-Forge、Bioconda、PyPI、Debian DebiChem 与 Spack 科学发行包（`ambertools`、`dftbplus`、`packmol`） | **{{plat_conda_pypi}}** | {{plat_conda_pypi_pct}}% |
| 11 | `academic-web` | 课题组独立官网旗舰软件（`Multiwfn`、`ORCA`、`VMD`、`GSAS-II`、`FullProf`、`Olex2`、`VESTA`、`BSE`） | **{{plat_academic_web}}** | {{plat_academic_web_pct}}% |
| 12 | `julia-matlab` | JuliaHub（General 注册表：`Clapeyron.jl`、`DFTK.jl`、`Molly.jl`）与 MATLAB Central File Exchange（`Spinach`、`EasySpin`、`GNAT`） | **{{plat_julia_matlab}}** | {{plat_julia_matlab_pct}}% |

<!-- /oci:sort-rows -->

---

## 14 大化学学科覆盖全景

每个条目以 14 位学科位掩码（`domMask`）与 62 个子方向索引（`subIdxs`）表示多学科交叉归属。全库 {{total}} 个项目共映射 **{{dom_assign}}** 次学科归属（平均 **{{avg_doms}} 个学科/项目**，Shannon 熵 $`H = {{entropy}}\text{ bits}`$，达理论上限 $`\log_2 14`$ 的 **{{entropy_pct}}%**）：

<!-- oci:sort-rows col=5 -->

| # | Domain ID | 化学学科与涵盖方向 | 子方向数 | 收录量 | 代表性旗舰项目 |
|---:|---|---|---:|---:|---|
| 1 | `quantum-chemistry` | 量子化学与电子结构（DFT、波函数、xTB、量化解析） | {{dom_quantum_chemistry_subs}} | **{{dom_quantum_chemistry}}** | `pyscf`, `gpu4pyscf`, `psi4`, `cp2k`, `q-e`, `xtb`, `ORCA`, `Multiwfn` |
| 2 | `cheminformatics` | 化学信息学与分子表征（RDKit、SMILES/InChI、指纹与构象） | {{dom_cheminformatics_subs}} | **{{dom_cheminformatics}}** | `rdkit`, `openbabel`, `cdk`, `Indigo`, `datamol`, `chem-rs`, `rdkit-js` |
| 3 | `spectroscopy-analytical` | 波谱光谱与分析化学（NMR、质谱、XRD、拉曼、FTIR、色谱） | {{dom_spectroscopy_analytical_subs}} | **{{dom_spectroscopy_analytical}}** | `nmrtist/plotium`, `NMR-READ`, `spectrochempy`, `OpenMS`, `mzmine`, `xcms` |
| 4 | `materials-crystallography` | 材料化学与晶体学（CIF、高通量、MOF/沸石、CALPHAD、声子） | {{dom_materials_crystallography_subs}} | **{{dom_materials_crystallography}}** | `pymatgen`, `atomate2`, `aiida-core`, `gemmi`, `phonopy`, `pycalphad`, `GSAS-II` |
| 5 | `electrochemistry-energy` | 电化学、电池与能源（DFN 建模、CV/EIS、恒电位仪、电催化） | {{dom_electrochemistry_energy_subs}} | **{{dom_electrochemistry_energy}}** | `PyBaMM`, `impedance.py`, `ixdat`, `pyEQL`, `DRTtools`, `Zfit` |
| 6 | `molecular-dynamics` | 分子动力学与统计力学（MD 引擎、力场、增强采样、轨迹分析） | {{dom_molecular_dynamics_subs}} | **{{dom_molecular_dynamics}}** | `lammps`, `gromacs`, `openmm`, `MDAnalysis`, `plumed2`, `jax-md`, `espaloma` |
| 7 | `drug-discovery` | 药物发现与分子对接（分子对接、虚拟筛选、QSAR/ADMET、多肽） | {{dom_drug_discovery_subs}} | **{{dom_drug_discovery}}** | `AutoDock-Vina`, `gnina`, `TDC`, `REINVENT4`, `openfe`, `oddt` |
| 8 | `chem-eng-thermo` | 化工、热力学与动力学（流程模拟、状态方程、燃烧与反应动力学） | {{dom_chem_eng_thermo_subs}} | **{{dom_chem_eng_thermo}}** | `cantera`, `RMG-Py`, `idaes-pse`, `CoolProp`, `thermo`, `feos`, `thermokin-rs` |
| 9 | `ml-ai-chemistry` | 化学 AI 与机器学习势（MLIP、分子图神经网络、扩散生成、LLM） | {{dom_ml_ai_chemistry_subs}} | **{{dom_ml_ai_chemistry}}** | `mace`, `mattergen`, `mattersim`, `orb-models`, `deepmd-kit`, `chemprop` |
| 10 | `education-curated` | 化学教学、计算与导航（周期表、化学计量、交互课件、Awesome） | {{dom_education_curated_subs}} | **{{dom_education_curated}}** | `mendeleev`, `awesome-python-chemistry`, `psi4numpy`, `Organic-Chemistry-Graph` |
| 11 | `viz-plotting` | 分子可视化与化学绘图（3D WebGL、二维结构编辑、出版级谱图） | {{dom_viz_plotting_subs}} | **{{dom_viz_plotting}}** | `molstar`, `3Dmol.js`, `ketcher`, `avogadrolibs`, `pymatviz`, `VMD` |
| 12 | `biochem-structural` | 生化与结构生物学交叉（蛋白-配体协同折叠、酶动力学、糖链核酸） | {{dom_biochem_structural_subs}} | **{{dom_biochem_structural}}** | `alphafold3`, `boltz`, `Protenix`, `chai-lab`, `biotite`, `bio-rs` |
| 13 | `synthesis-catalysis` | 有机合成、反应与催化（逆合成、原子映射、微动力学、反应库） | {{dom_synthesis_catalysis_subs}} | **{{dom_synthesis_catalysis}}** | `ord-schema`, `rxnmapper`, `AiZynthFinder`, `chemcrow-public` |
| 14 | `lab-automation-eln` | 实验室自动化与数据管理（移液机器人、自动驾驶实验室、ELN） | {{dom_lab_automation_eln_subs}} | **{{dom_lab_automation_eln}}** | `opentrons`, `pylabrobot`, `chemotion_ELN`, `elabftw`, `datalab`, `olympus` |

<!-- /oci:sort-rows -->

---

## 数理模型与核心算法

> **完整 8 章专题推导白皮书**：[**`docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md`**](docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md) 详述了 27 位溯源掩码、跨平台质量函数、长尾 Lorenz 浓度与客户端位运算检索的完整推导，并由 [`scripts/verify_methodology.py`](scripts/verify_methodology.py) 执行 **{{methodology_checks_n}} 项自动化校验**。

<div align="center">
<img src="docs/assets/analytics-math-panels.zh.svg" width="920" alt="GitHub 星标的洛伦兹曲线（基尼系数 {{gini}}）、发现渠道、影响力和时效得分。前 1% 的仓库占全部星标的 {{top1_pct}}%。">
</div>

### 1. 多平台归一化综合质量评分（`compute_quality_and_flags`）

将跨平台异构指标归一化至有界区间 $`Q(r) \in [1.0, 100.0]`$，联合平台影响力 $`I_p`$、指数活跃度衰减 $`R(\Delta t)`$、工程规范度 $`H_{\mathrm{hyg}} \in [0, 20]`$、多通道溯源分 $`P_{\mathrm{prov}} \in [0, 13]`$ 与归档惩罚项：

```math
Q(r) = \operatorname{clip}_{[1,100]}\!\Bigl(I_p(s, d) + 22\,e^{-\Delta t/365} + H_{\mathrm{hyg}}(r) + \min\!\bigl(13, \tfrac{1}{10}S_{\mathrm{rel}}\bigr) - 18\,\mathbf{1}_{\mathrm{arch}}\Bigr),
```

其中 GitHub 影响力在 $`s^{\star} = 10^{45/13.5} - 1 \approx 2{,}153.43`$ 星处平滑饱和（$`I_{\mathrm{GH}}(s) = \min(45,\, 13.5\log_{10}(s+1))`$），活跃度特征半衰期精确为 $`t_{1/2} = 365\ln 2 \approx 253.00`$ 天。

### 2. 实证星标长尾分布（基尼系数 $`G`$）与「小众宝藏」引擎

对全部 $`N = {{gh_tex}}`$ 个 GitHub 化学库按星标排序，实证基尼系数高达 `{{gini}}`：

```math
G = \frac{\sum_{i=1}^{N}(2i - N - 1)\,s_{(i)}}{N\sum_{i=1}^{N} s_{(i)}} = {{gini}} \qquad (\text{Top }1\%\text{ 占 }{{top1_pct}}\%\text{ 星标},\;\; s < 60\text{ 占 }{{lt60_pct}}\%).
```

单纯按星标排序会彻底淹没高价值实验室工具。OpenChemIndex 通过以下判别式共检出 **{{niche}} 个活跃小众宝藏**（占全库 `{{niche_pct}}%`）：

```math
\mathrm{IsNicheGem}(r) \iff \neg\mathrm{archived} \;\land\; s < 60 \;\land\; (\Delta t \le 365 \lor \mathrm{has\_release}) \;\land\; S_{\mathrm{rel}} \ge 35.
```

### 3. 27 通道捕获-再捕获互补性

每条记录携 27 位来源位掩码 $`\sigma_i`$：**{{ch1}} 个项目（`{{ch1_pct}}%`）** 由单一专用通道独占发现，另有 **{{ch_multi}} 个项目（`{{ch_multi_pct}}%`）** 获得 2 至 {{ch_max}} 条通道交叉验证（`{{ch2}}` 双通道、`{{ch3}}` 三通道、`{{ch4p}}` 四通道及以上）。

---

## 系统架构与每周自动同步

<div align="center">
<img src="docs/assets/architecture-pipeline.zh.svg" width="920" alt="每周从 {{platforms_n}} 个平台收集条目，合并去重、分类、评分并校验，随后发布目录、元数据、中文简介与更新日志。">
</div>

| 目录 / 文件 | 职责与核心内容 |
|---|---|
| [`scripts/taxonomy.py`](scripts/taxonomy.py) | 14 大化学学科、62 个子方向、13 平台、27 条通道、负向陷阱守卫与质量评分模型 |
| [`scripts/crawl_*.py`](scripts/) · [`sync_refresh.py`](scripts/) | GitHub 7 通道爬虫、GitLab/Bitbucket/包仓库爬虫、`crawl_ecosystems_ext.py`（PyPI/Julia/MATLAB/DebiChem/Spack）、学术归档爬虫及增量刷新 |
| [`scripts/merge_all_platforms.py`](scripts/merge_all_platforms.py) · [`normalizers.py`](scripts/normalizers.py) | 跨平台 Slug/DOI/主页等价去重、SPDX/语言/URL 归一化、全库重分类与 21 列 JSON 构建 |
| [`scripts/catalog_consolidate.py`](scripts/catalog_consolidate.py) · [`data/tool_aliases.json`](data/tool_aliases.json) | 一个工具一张卡片：把各登记平台的条目并入 `packages.json`，剔除同名异物（Dell XPS、Orca Slicer、Ansible Molecule）、冒充商业软件的“安装包”仓库、非官方副本，以及仅在元数据里声称属于某仓库的 npm 包 |
| [`data/guides.json`](data/guides.json) | {{guides_n}} 条中英双语任务指南（“任务指南”页），单元测试确保每个工具都在目录中 |
| [`scripts/verify_catalog.py`](scripts/verify_catalog.py) · [`verify_methodology.py`](scripts/verify_methodology.py) | 多平台卫生度与准入门禁 + {{methodology_checks_n}} 项数理、守恒律、Gini 与种子覆盖率核验套件 |
| [`scripts/gen_visuals.py`](scripts/gen_visuals.py) · [`check_math.mjs`](scripts/check_math.mjs) | 纯 Python 确定性中英双语 SVG 生成器（`docs/assets/`）与 MathJax/链接核查器 |
| [`data/`](data/) · [`public/data/`](public/data/) | {{seeds_gh_n}} 条 GitHub 种子、{{seeds_ngh_n}} 条非 GitHub 种子、{{topics_n}} 严格主题、`repos.json`（`{{repos_mb}} MB`）、`desc_zh.json`（`{{desc_zh_n}}` 条精编中文） |
| [`src/`](src/) | React 19 + TypeScript + Tailwind v4 在线图谱（内置目录可靠度与卫生度遥测、Lorenz / 协议分析、结构化算子与双语同义词检索 6.24 ms 均值）；搜索框与切换控件采用 [Liquid Glass UI](https://github.com/bilalgursen/liquid-glass) 的 WebGL2 液态玻璃组件（MIT，见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)） |
| [`.github/workflows/`](.github/workflows/) | [`ci.yml`](.github/workflows/ci.yml)（全链路校验）与 [`weekly-sync.yml`](.github/workflows/weekly-sync.yml)（每周一 `03:00 UTC` 自动同步与 Pages 部署） |

---

## 快速开始与编程调用

### 本地运行网页图谱

```bash
git clone https://github.com/FelixJiashengFu/open-chem-index.git
cd open-chem-index
npm ci
npm run dev      # 启动 Vite 本地开发服务器
npm run build    # 构建生产包 -> dist/
```

### 运行快速增量实时刷新（需本地 `gh auth login` 或 `GITHUB_TOKEN`）

```bash
python3 -u scripts/sync_refresh.py --top-n 600 --lookback-days 8
python3 -u scripts/merge_all_platforms.py --mode weekly
python3 scripts/verify_catalog.py
python3 scripts/verify_methodology.py
python3 scripts/gen_visuals.py
python3 scripts/render_docs.py   # 按新目录重新渲染 README 与白皮书中的全部数字
```

修改合并规则、别名或种子之后，可在不重新爬取的前提下对已发布快照重新应用（保留原同步日期）：

```bash
python3 -u scripts/merge_all_platforms.py --rebuild
```

### 使用 Python 直接解析 `public/data/repos.json`

```python
import json

meta = json.load(open("public/data/meta.json", encoding="utf-8"))
raw = json.load(open("public/data/repos.json", encoding="utf-8"))
fields = raw["fields"]  # 21 列紧凑字段

nmr_bit = 1 << next(i for i, d in enumerate(meta["domains"]) if d["id"] == "spectroscopy-analytical")
nmr_tools = [
    dict(zip(fields, row))
    for row in raw["rows"]
    if (row[10] & nmr_bit) and ("nmr" in row[0].lower() or "nmr" in " ".join(row[13]).lower())
]
print(f"共匹配 {len(nmr_tools)} 个 NMR/波谱工具；榜首: {nmr_tools[0]['fullName']} (质量分={nmr_tools[0]['quality']})")
```

---

## 自动化校验、CI 与开源协议

```bash
# 1. Python 分类、反误收、去重与文档渲染单元测试
python3 -m unittest discover -s scripts/tests -v

# 2. 多平台目录完整性与基准库门禁
python3 scripts/verify_catalog.py

# 3. {{methodology_checks_n}} 项数理方程、分区守恒、Gini 与种子覆盖全量校验
python3 scripts/verify_methodology.py

# 3b. README 中的每个数字都由 docs/templates/*.tpl + public/data 渲染生成
python3 scripts/render_docs.py --check

# 4. 确定性矢量图生成与 MathJax / 链接检查
python3 scripts/gen_visuals.py
(cd scripts && npm ci) && node scripts/check_math.mjs README.md README.zh-CN.md docs/METHODOLOGY_AND_ARCHITECTURE.md docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md

# 5. TypeScript 编译与 30 组查询亚 60 ms 性能验证
npm run build && node scripts/verify_frontend.mjs
```

* **开源协议**：[`MIT License`](LICENSE)。
* **作者与姊妹项目**：**Fe**（[@FelixJiashengFu](https://github.com/FelixJiashengFu)）· [chem-rs](https://github.com/FelixJiashengFu/chem-rs) · [thermokin-rs](https://github.com/FelixJiashengFu/thermokin-rs) · [NMR-READ](https://github.com/FelixJiashengFu/NMR-READ) · [bio-rs](https://github.com/FelixJiashengFu/bio-rs) · [sno-rs](https://github.com/FelixJiashengFu/sno-rs) · [chem-research-molastria](https://github.com/FelixJiashengFu/chem-research-molastria) · [Organic-Chemistry-Graph](https://github.com/FelixJiashengFu/Organic-Chemistry-Graph) · [nmr-walkthrough](https://github.com/FelixJiashengFu/nmr-walkthrough)。
