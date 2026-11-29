# OpenChemIndex · 全球多平台开源化学工具图谱

> **中文简介**：覆盖全球 **13 大代码与科研平台、27 条发现通道、14 大化学学科与 55 个子方向** 的开源化学工具全景图谱，每周一自动全网同步更新。不仅收录 GitHub 26,000+ 化学库（含像 `nmrtist/plotium`、`rohankishore/Plotium` 这样零标签或低星标的小众宝藏），更直接打通 GitLab、Zenodo、Hugging Face、CRAN/Bioconductor、Conda、bio.tools、NMRbox、ms-utils、AiiDA/Materials Cloud、学术软件期刊及 Multiwfn/ORCA/VMD/Spinach 等独立官网工具。
>
> **English**: Exhaustive, weekly-updated multi-platform atlas of open-source chemistry, cheminformatics, quantum chemistry, spectroscopy, materials science, electrochemistry, chemical engineering, AI4Chem, and lab-automation software across **13 global code forges, package registries, AI hubs, and scientific directories**.

🌐 **在线访问 / Live Atlas**: [https://felixjiashengfu.github.io/open-chem-index/](https://felixjiashengfu.github.io/open-chem-index/)

---

## 为什么做 OpenChemIndex v2.0？ / Why OpenChemIndex v2.0?

化学界的大量核心工具并不全在 GitHub 的 `chemistry` 标签下：欧洲量子化学与分子模拟巨头（`ase/ase`、`GPAW`、`OpenMolcas`、`SIESTA`、`Octopus`、`GROMACS`）主仓在 GitLab；R 生态质谱与化学计量学宝库（`xcms`、`ChemoSpec`、`PepsNMR`）在 CRAN/Bioconductor；论文随附代码与实验作图脚本常归档在 Zenodo；化学大模型与交互式 Demo 托管在 Hugging Face；波谱与晶体学名录散落在 NMRbox、ms-utils.org、SourceForge（`Jmol`）以及课题组官网（`Multiwfn`、`ORCA`、`VMD`、`Spinach`、`GSAS-II`）；同时还有像 [`nmrtist/plotium`](https://github.com/nmrtist/plotium) 这类无主题标签、低星标的科研作图精品。

OpenChemIndex v2.0 将它们统一收拢到一个支持 **中英双语介绍、毫秒级检索、跨平台去重与每周自动更新** 的图谱中。

### 13 大集成平台 / 13 Integrated Platforms
| # | Platform ID | 覆盖内容 / Coverage |
|---|---|---|
| 0 | `github` | GitHub 仓库（160+ 分片 Topic、130+ 化学组织、30+ Awesome 列表、55+ README 深度扫描、JOSS、crates.io、npm） |
| 1 | `gitlab` | GitLab.com 与欧洲科研机构自建 GitLab（MPCDF 马普所、FZJ 于利希、INRIA — 如 `ase/ase`） |
| 2 | `huggingface` | Hugging Face 化学大模型、分子数据集与交互式 Spaces |
| 3 | `zenodo` | Zenodo 带 DOI 科研软件归档与 Figshare 化学代码 |
| 4 | `cran-bioc` | R CRAN ChemPhys Task View（`ChemoSpec`）与 Bioconductor 质谱/代谢组包（`xcms`） |
| 5 | `conda-pypi` | Conda-Forge 与 Bioconda 化学/生信科学二进制包 |
| 6 | `biotools-rsd` | ELIXIR `bio.tools`、Research Software Directory (RSD)、AiiDA 插件与 Galaxy ToolShed |
| 7 | `spectro-dir` | 波谱专业目录：`NMRbox` 核磁名录与 `ms-utils.org` 质谱名录 |
| 8 | `journals` | 同行评审软件论文（OpenAlex：`SoftwareX`、`CPC`、`J. Cheminformatics`、`JOSS`） |
| 9 | `sourceforge` | SourceForge 经典开源化学软件（`Jmol`、`Gabedit`、`XDrawChem` 等） |
| 10 | `julia-matlab` | Julia 化学包（`Clapeyron.jl`、`DFTK.jl`）与 MATLAB 化学/波谱工具箱（`Spinach`、`EasySpin`、`GNAT`） |
| 11 | `maven` | Maven Central Java 化学信息学与光谱依赖库（`CDK`、`OpenChemLib`、`OPSIN`） |
| 12 | `academic-web` | 课题组独立官网经典化学软件（`Multiwfn`、`ORCA`、`VMD`、`GSAS-II`、`FullProf`、`VESTA` 等） |

---

## 核心特性 / Key Features

- **全库中英双语简介 / Bilingual Descriptions**：所有列表、卡片、详情抽屉与每周动态均支持中英双语对照（含 120+ 核心库精编中文介绍 + 全库化学术语双语摘要引擎），支持一键切换「双语 / 单语」。
- **跨平台去重与增强 / Smart Cross-Platform Dedup**：若 Conda、Zenodo、bio.tools 或学术期刊条目指向已收录的 GitHub 仓库，自动将其召回来源与安装命令合并至主卡片，绝不重复建卡。
- **毫秒级双语全量检索 / Instant Bilingual Search**：支持搜中文学科词（`核磁`、`质谱`、`电化学`、`量子化学`）或英文关键词（`plotium`、`nmr rust`、`Multiwfn`、`xcms`），31,500+ 条目响应低于 15 ms。
- **每周一自动多平台同步 / Automated Weekly Sync**：`.github/workflows/weekly-sync.yml` 每周一 `03:00 UTC` 自动运行全部采集器、去重合并与门禁校验，自动提交数据并重新部署 GitHub Pages。

---

## 本地开发与校验 / Local Development & Verification

```bash
# 1. 运行分类与消歧单元测试 / Run taxonomy unit tests
python -m unittest discover -s scripts/tests -v

# 2. 全平台采集、合并与校验 / Full multi-platform crawl & merge
python scripts/crawl_github_chem.py --mode full
python scripts/crawl_forges_pkgs.py --mode full
python scripts/crawl_science_ai.py --mode full
python scripts/merge_all_platforms.py --mode full
python scripts/verify_catalog.py

# 3. 前端编译与检索验证 / Build & verify frontend
npm install
npx tsc --noEmit
npm run build
node scripts/verify_frontend.mjs
```

## 推荐收录 / Contributing

发现漏掉的 GitHub 或其他平台化学软件？欢迎通过 [Issue 模板](https://github.com/FelixJiashengFu/open-chem-index/issues/new?template=submit-repo.yml) 提交推荐！
