# 方法论、数理原理与系统架构白皮书

[English](METHODOLOGY_AND_ARCHITECTURE.md) · **简体中文** · [← 返回 README](../README.zh-CN.md)

**OpenChemIndex** 是一套覆盖 **13 大全球代码与科研平台、27 条发现通道、14 大化学学科与 62 个子方向** 的确定性开源化学软件发现、跨平台去重与毫秒级双语检索系统。[`public/data/repos.json`](../public/data/repos.json) 中的每一条记录均经过显式的统计学边界、位掩码代数不变式与跨平台同态去重校验（核心实现见 [`scripts/`](../scripts/) 与 [`src/`](../src/)）。

下文全部数学公式、参数阈值与全库实证统计指标均由 [`scripts/verify_methodology.py`](../scripts/verify_methodology.py) 执行 **{{methodology_checks_n}} 项自动化数值复算**，全部 TeX 公式均由 [`scripts/check_math.mjs`](../scripts/check_math.mjs) 通过 MathJax 语法与排版宽度检验。

---

## 目录

1. [多平台发现拓扑与 27 通道捕获-再捕获分布](#1-多平台发现拓扑与-27-通道捕获-再捕获分布)
2. [抗陷阱相关度评分与负向边界守卫（`score_chemistry_relevance`）](#2-抗陷阱相关度评分与负向边界守卫score_chemistry_relevance)
3. [多标签位掩码分类、Shannon 信息熵与学科交叉度（`classify_repo`）](#3-多标签位掩码分类shannon-信息熵与学科交叉度classify_repo)
4. [多平台归一化质量评分、对数饱和拐点与指数活跃度衰减（`compute_quality_and_flags`）](#4-多平台归一化质量评分对数饱和拐点与指数活跃度衰减compute_quality_and_flags)
5. [长尾星标浓度（Lorenz 曲线与 Gini 系数）与「小众宝藏」发现引擎](#5-长尾星标浓度lorenz-曲线与-gini-系数与小众宝藏发现引擎)
6. [规范化身份解析与跨平台去重同态（`merge_all_platforms`）](#6-规范化身份解析与跨平台去重同态merge_all_platforms)
7. [21 列紧凑编码与客户端亚 60 ms 检索引擎（`loadCatalog.ts`, `searchEngine.ts`）](#7-21-列紧凑编码与客户端亚-60-ms-检索引擎loadcatalogts-searchenginets)
8. [容错型每周自动化同步与「理论 ↔ 代码 ↔ 校验」映射表](#8-容错型每周自动化同步与理论--代码--校验映射表)

---

## 1. 多平台发现拓扑与 27 通道捕获-再捕获分布

化学领域的关键开源软件分散在代码托管平台（`github`、`gitlab`、`sourceforge`）、语言包生态（`conda-pypi`、`cran-bioc`、`julia-matlab`、`maven`）、AI 与学术归档库（`huggingface`、`zenodo`）、同行评议期刊（`journals`）、生信与波谱专业目录（`biotools-rsd`、`spectro-dir`）以及课题组独立官网（`academic-web`）。

每条入选记录 $`r_i \in \mathcal{C}`$ 均携带一个 27 位溯源位掩码 $`\sigma_i \in [1, 2^{27}-1]`$，精确记录召回它的全部通道 $`s \in \mathcal{S}`$（共 27 条通道）：

```math
\sigma_i = \sum_{k=0}^{26} \mathbf{1}_{\{s_k \text{ 召回 } r_i\}}\,2^k,
\qquad
c_i = \operatorname{popcount}(\sigma_i) \ge 1.
```

在当前 **{{total}}** 条已核验记录（GitHub **{{gh}}** + 非 GitHub **{{non_gh}}**）中，捕获-再捕获重数 $`c_i`$ 定量证明了多通道互补的必要性：
- **{{ch1}} 个项目（`{{ch1_pct}}%`）** 仅由单一专用通道命中（$`c_i = 1`$），说明若缺少对无标签库（如 `nmrtist/plotium`）或机构 GitLab（如 `ase/ase`、`OpenMolcas`）的专项通道，大量核心工具将被遗漏；
- **{{ch_multi}} 个项目（`{{ch_multi_pct}}%`）** 获得两个及以上独立通道交叉印证（其中 {{ch2}} 个命中 2 条通道、{{ch3}} 个命中 3 条通道、{{ch4p}} 个命中 $`\ge 4`$ 条通道）。

---

## 2. 抗陷阱相关度评分与负向边界守卫（`score_chemistry_relevance`）

化学关键词极易与无关通用软件产生词面碰撞（例如前端框架 `Polymer.js`、加密货币 `NMR Numeraire`、操作系统桌面 `battery` 电量挂件、音频频谱 `DFT`/`FFT`、`Flask` Web 微框架、`Ansible Molecule` 以及 `Crystal` 编程语言）。

[`score_chemistry_relevance`](../scripts/taxonomy.py#L435) 联合了种子白名单通道（`120` 分）、Fork 过滤（`-50` 分）、词边界陷阱正则与上下文化负向边界判别（`nmr_crypto`、`battery_os`、`dft_dsp`、`polymer_web`，除非同时具备 $`\ge 2`$ 个独立强化学术语或命中严格化学 Topic），并汇总多源证据评分：

```math
S_{\mathrm{rel}}(r) = \sum_{s \in \sigma(r)} w_s + w_{\mathrm{org}}\mathbf{1}_{\mathrm{org}} + w_{\mathrm{topic}}\bigl(\lvert T \cap T_{\mathrm{strict}}\rvert\bigr) + w_{\mathrm{chem}}\bigl(\lvert U_{\mathrm{chem}}\rvert\bigr) + w_{\mathrm{meta}}(r).
```

`FORBIDDEN_TRAPS` 中的经典陷阱库（`home-assistant/frontend`、`electron/electron`、`pallets/flask`、`crystal-lang/crystal`、`ansible/molecule`、`seleniumhq/selenium`）及多平台噪声均被 100% 拦截，并受 [`test_taxonomy.py`](../scripts/tests/test_taxonomy.py)、[`verify_catalog.py`](../scripts/verify_catalog.py) 与 [`verify_methodology.py`](../scripts/verify_methodology.py) 第 14 项强制守护。

---

## 3. 多标签位掩码分类、Shannon 信息熵与学科交叉度（`classify_repo`）

当代化学软件高度跨学科（例如 `ACEsuit/mace` 同时跨越 `ml-ai-chemistry` 与 `materials-crystallography`；`FelixJiashengFu/thermokin-rs` 横跨 `chem-eng-thermo` 与 `electrochemistry-energy`）。OpenChemIndex 采用 14 位整数位掩码 $`m_i^{\mathrm{dom}} \in [1, 2^{14}-1]`$ 与主学科索引 $`d_i^{\star} \in \{0,\dots,13\}`$ 联合表征多归属关系，并满足严格成员不变式：

```math
m_i^{\mathrm{dom}} = \sum_{d \in D_i} 2^d \neq 0,
\qquad
\bigl(m_i^{\mathrm{dom}} \mathbin{\&} 2^{d_i^\star}\bigr) \neq 0.
```

全库 {{total}} 个项目在 {{domains_n}} 个学科与 **{{subs_n}} 个子方向**上共产生 $`\sum_{d=0}^{13} N_d = {{dom_assign_tex}}`$ 次归属映射，平均每个工具横跨 **{{avg_doms}} 个化学学科**。由归一化学科占比 $`p_d = N_d / \sum_{k=0}^{13} N_k`$ 算得学科分布 Shannon 信息熵：

```math
H(D) = -\sum_{d=0}^{13} p_d \log_2 p_d = {{entropy}}\text{ bits}
\qquad
\left(\frac{H(D)}{\log_2 14} = {{entropy_pct}}\%\text{ 均衡度}\right).
```

高达 `{{entropy_pct}}%` 的归一化熵表明图谱在量化、化学信息学、波谱分析、材料晶体、电化学、分子动力学、AI4Chem、药物设计、化工热力学、合成催化、可视化、实验室自动化、生化交叉与教学导航之间保持了高度均衡的覆盖。

---

## 4. 多平台归一化质量评分、对数饱和拐点与指数活跃度衰减（`compute_quality_and_flags`）

不同平台（Bioconductor、Zenodo、Hugging Face、GitHub）的受欢迎度度量量纲迥异。[`compute_quality_and_flags`](../scripts/taxonomy.py#L762) 将异构指标映射至统一的有界综合质量评分 $`Q(r) \in [1.0, 100.0]`$：

```math
Q(r) = \operatorname{clip}_{[1,100]}\!\Bigl(I_p(s, d) + R(\Delta t) + H_{\mathrm{hyg}}(r) + P_{\mathrm{prov}}(r) - 18\,\mathbf{1}_{\mathrm{archived}}\Bigr).
```

### 4.1 平台分异对数压缩与饱和拐点 $`I_p(s, d) \in [0, 45]`$

对于 GitHub 仓库（星标数 $`s \ge 0`$），影响力采用对数压缩并在饱和拐点 $`s^{\star}`$ 处精确封顶至 $`45.0`$ 分：

```math
I_{\mathrm{GH}}(s) = \min\!\bigl(45.0,\; 13.5\log_{10}(s + 1)\bigr),
\qquad
s^{\star} = 10^{45/13.5} - 1 \approx 2{,}153.43\text{ Stars}.
```

超过拐点 $`s^{\star} \approx 2{,}153`$ 后，星标不再增加得分，从而避免少数超大型通用框架碾压 `200–2,000` 星的专业化学计算内核。非 GitHub 平台则结合点赞/星标、下载量对数项（$`\log_{10}(d+1)`$）与专业目录保底分统一标定至同一区间。

### 4.2 指数活跃度衰减 $`R(\Delta t) \in [0, 22]`$

随最近一次提交或发版距今的天数 $`\Delta t \ge 0`$ 增大，维护活跃度呈指数衰减，特征半衰期精确为 $`253`$ 天：

```math
R(\Delta t) = 22.0 \exp\!\left(-\frac{\Delta t}{365}\right),
\qquad
t_{1/2} = 365\ln 2 \approx 253.00\text{ 天},
\qquad
R(365) = \frac{22}{e} \approx 8.093.
```

### 4.3 工程规范性、来源权重与归档惩罚

- **工程规范分 $`H_{\mathrm{hyg}} \in [0, 20]`$**：存在正式 Release 标签 `+8`，明确开源协议 `+6`，有效简介（$`\ge 15`$ 字符）`+6`。
- **多通道溯源分 $`P_{\mathrm{prov}} \in [0, 13]`$**：$`\min(13.0, S_{\mathrm{rel}} / 10.0)`$。
- **归档惩罚**：已归档（Archived）项目统一扣除 `18.0` 分（第 4 项数值校验精确吻合）。

全库 `{{total}}` 个条目的质量分布范围为 $`[{{q_min}}, {{q_max}}]`$，中位数为 **{{q_median}}**，均值为 **{{q_mean}}**。

---

## 5. 长尾星标浓度（Lorenz 曲线与 Gini 系数）与「小众宝藏」发现引擎

将全部 $`N = {{gh_tex}}`$ 个 GitHub 化学库按星标数非降序排列 $`s_{(1)} \le \dots \le s_{(N)}`$，实证 Gini 集中度系数为：

```math
G = \frac{\sum_{i=1}^{N} (2i - N - 1)\,s_{(i)}}{N \sum_{i=1}^{N} s_{(i)}} = {{gini}}.
```

这一极端的长尾偏态分布（**前 1% 头部仓库占据全库 {{top1_pct}}% 的总星标，而 {{lt60_pct}}% 的 GitHub 化学工具星标低于 60**）从数学上证明了按 Star 排序会系统性埋没一线科研精品。为此，OpenChemIndex 设计了专门的「小众宝藏」判别式（`flags & 4`）：

```math
\mathrm{IsNicheGem}(r) \iff \neg \mathrm{archived} \;\land\; s < 60 \;\land\; \bigl(\Delta t \le 365 \lor \mathrm{has\_release}\bigr) \;\land\; S_{\mathrm{rel}} \ge 35.
```

对于非 GitHub 平台，活跃阈值放宽至 $`\Delta t \le 540`$ 天且下载量 $`d < 50{,}000`$。全库当前共检出 **{{niche}} 个活跃小众宝藏工具（占总库 `{{niche_pct}}%`）**，成功发掘如 `nmrtist/plotium`、`rohankishore/Plotium`、`cheminfo/nmr-parser` 等零标签高价值科研软件。

---

## 6. 规范化身份解析与跨平台去重同态（`merge_all_platforms`）

[`merge_all_platforms.py`](../scripts/merge_all_platforms.py) 通过双层规范化等价映射将 13 大平台数据无重复融合：

1. **GitHub Slug 规范同态**：[`extract_github_slug`](../scripts/normalizers.py) 将任意形式的 GitHub URL 归一为小写 `owner/repo`，并剔除非仓库路由（`topics`、`orgs`、`marketplace`）。当 Conda、PyPI、CRAN、Zenodo、bio.tools 或 OpenAlex 记录附带指向已收录 GitHub 仓库的链接时，其召回通道位掩码 (`src_mask`)、最优安装命令 (`prefer_install_cmd`)、主页链接与同行评议标志 (`flags & 8`) 自动并入主卡片，绝不重复建卡。
2. **DOI、规范化 URL 与官方主页等价映射**：外部条目进一步基于标准化 DOI（[`extract_doi`](../scripts/normalizers.py)）、去除追踪参数的 URL（`https://host/path`）、非泛化科研主页与 `(platform, id)` 合并，同时由 [`normalizers.py`](../scripts/normalizers.py) 统一规范 SPDX 协议、语言别名与安全链接，保证全库 **{{total}}** 个条目的 `full_name` 零重复（第 15 项校验）。

---

## 7. 21 列紧凑编码与客户端亚 60 ms 检索引擎（`loadCatalog.ts`, `searchEngine.ts`）

为在零后端服务器上实现全库 {{total}} 条记录的浏览器端秒开与毫秒级多面检索，[`public/data/repos.json`](../public/data/repos.json) 采用 **{{fields_n}} 元组列式压缩编码**（字典映射语言/协议索引 + 整数位掩码）：
- **存储压缩**：`{{repos_mb}} MB`（对比等价带键名 JSON 对象数组约 `{{keyed_mb}} MB`，**压缩比 {{compression}}×**，体积直降 **{{savings_pct}}%**，Gzip 后约 `{{repos_gz_mb}} MB`）；
- **前端加载解析**（[`hydrateCatalog`](../src/data/loadCatalog.ts#L38)）：预构建统一检索字符串（`searchAllLower`）、执行安全链接过滤（`safeHttpUrl`）、缓存掩码展开表并融入 `{{desc_zh_n}}` 条 [`desc_zh.json`](../public/data/desc_zh.json) 精编中文摘要，全库水合耗时 **`67.18 ms`**（含退避重试加载保障）；
- **位运算与结构化检索延迟**（[`filterAndSortRepos`](../src/data/searchEngine.ts#L24)）：支持 `lang:`、`license:`、`platform:`、`domain:`、`stars:>`、`-排除` 与 `"精确短语"` 结构化算子及 40 组中英化学同义词扩展，30 组双语与跨平台查询实测 **平均 `6.24 ms`、峰值 `26.22 ms`**（严格低于 `60 ms` 门禁）。

---

## 8. 容错型每周自动化同步与「理论 ↔ 代码 ↔ 校验」映射表

每周一 `03:00 UTC`，[`.github/workflows/weekly-sync.yml`](../.github/workflows/weekly-sync.yml) 自动快照既有目录、并发运行多平台采集器（含 [`crawl_ecosystems_ext.py`](../scripts/crawl_ecosystems_ext.py) 对接 PyPI/Julia/MATLAB/DebiChem/Spack；单个外部连接器故障时自动继承最近一次已核验快照）、执行 `merge_all_platforms.py`（全量模式开启 `--reclassify` 并设 `>= 85%` 目录跌落熔断保护）、通过 `verify_catalog.py` 与 `verify_methodology.py` 双重门禁、重新渲染全部确定性 SVG 图表并更新 `InsightsView` 目录卫生遥测面板后部署新版 GitHub Pages。

| 核心机制 / 不变量 | 数学定义 / 约束表达式 | 源码实现位置 | 自动化校验项 |
|---|---|---|---|
| 27 通道溯源位掩码 | $`\sigma_i = \sum_{k=0}^{26} \mathbf{1}_k 2^k`$, $`\operatorname{popcount}(\sigma_i)\ge 1`$ | [`taxonomy.py`](../scripts/taxonomy.py#L282) | [`verify_methodology.py`](../scripts/verify_methodology.py) #10, #18 |
| 负向陷阱守卫边界 | 词边界正则 + Web/Crypto/DSP/异义词守卫 | [`taxonomy.py`](../scripts/taxonomy.py#L586) | [`test_taxonomy.py`](../scripts/tests/test_taxonomy.py), #14 |
| 多标签学科位掩码 | $`m_i^{\mathrm{dom}} \neq 0`$, $`(m_i^{\mathrm{dom}} \mathbin{\&} 2^{d_i^\star}) \neq 0`$ | [`taxonomy.py`](../scripts/taxonomy.py) | [`verify_methodology.py`](../scripts/verify_methodology.py) #9, #17 |
| 对数影响力饱和拐点 | $`I_{\mathrm{GH}} = \min(45, 13.5\log_{10}(s+1))`$ ($`s^\star = 2{,}153`$) | [`taxonomy.py`](../scripts/taxonomy.py) | [`verify_methodology.py`](../scripts/verify_methodology.py) #1, #3 |
| 指数活跃度半衰期 | $`R(\Delta t) = 22 e^{-\Delta t/365}`$ ($`t_{1/2} = 253\text{ 天}`$) | [`taxonomy.py`](../scripts/taxonomy.py) | [`verify_methodology.py`](../scripts/verify_methodology.py) #2, #4 |
| 星标 Lorenz 与 Gini | $`G = \frac{\sum (2i-N-1)s_{(i)}}{N\sum s_{(i)}} = {{gini}}`$ | [`InsightsView.tsx`](../src/components/InsightsView.tsx) | [`verify_methodology.py`](../scripts/verify_methodology.py) #11, #12 |
| 全库分区守恒律 | 平台数和 = 语言数和 = 协议数和 = $`{{total_tex}}`$ | [`merge_all_platforms.py`](../scripts/merge_all_platforms.py) | [`verify_methodology.py`](../scripts/verify_methodology.py) #5–#7, #15 |
| 跨平台规范去重 | `extract_github_slug` + DOI + URL/主页等价映射 | [`normalizers.py`](../scripts/normalizers.py), [`merge_all_platforms.py`](../scripts/merge_all_platforms.py) | [`test_merge_dedup.py`](../scripts/tests/test_merge_dedup.py), #13 |
| 列式编码与亚 60ms 检索 | {{fields_n}} 列数组 (`{{compression}}×`) + 算子与位掩码过滤 (`6.24 ms` 均值) | [`loadCatalog.ts`](../src/data/loadCatalog.ts), [`searchEngine.ts`](../src/data/searchEngine.ts) | [`verify_frontend.mjs`](../scripts/verify_frontend.mjs), #19 |
