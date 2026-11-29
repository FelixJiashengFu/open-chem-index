"""
OpenChemIndex 14-Domain Taxonomy, Disambiguator & Quality Scorer.

Classifies GitHub repositories across 14 chemistry domains and ~55 subcategories,
while filtering out non-chemistry false positives (Polymer.js, Numeraire NMR crypto,
laptop battery widgets, audio DFT/FFT tools, Flask, Electron, Ansible Molecule, etc.).
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Any

# ---------------------------------------------------------------------------
# 14 Primary Domains + Subcategories
# ---------------------------------------------------------------------------

DOMAINS: list[dict[str, Any]] = [
    {
        "id": "quantum-chemistry",
        "name_zh": "量子化学与电子结构",
        "name_en": "Quantum Chemistry & Electronic Structure",
        "desc_zh": "DFT、波函数从头算、半经验 xTB、量化日志解析、工作流与量子计算化学。",
        "desc_en": "DFT, wavefunction ab initio, semiempirical xTB, QC parsers/workflows, and quantum computing chemistry.",
        "icon": "Atom",
        "subcategories": [
            {"id": "dft-electronic", "name_zh": "密度泛函与电子结构", "name_en": "DFT & Electronic Structure"},
            {"id": "wavefunction-abinitio", "name_zh": "波函数与从头算", "name_en": "Wavefunction & Ab Initio"},
            {"id": "semiempirical-xtb", "name_zh": "半经验与紧束缚 (xTB/DFTB)", "name_en": "Semiempirical & Tight-Binding"},
            {"id": "qc-parsers-workflows", "name_zh": "量化解析与计算工作流", "name_en": "QC Parsers & Workflows"},
            {"id": "quantum-computing-chem", "name_zh": "量子计算化学", "name_en": "Quantum Computing Chemistry"},
        ],
    },
    {
        "id": "molecular-dynamics",
        "name_zh": "分子动力学与统计力学",
        "name_en": "Molecular Dynamics & Statistical Mechanics",
        "desc_zh": "MD 引擎、力场参数化、增强采样与自由能计算、轨迹分析及粗粒化模拟。",
        "desc_en": "MD engines, force fields, enhanced sampling & free energy, trajectory analysis, and coarse-grained MC.",
        "icon": "Activity",
        "subcategories": [
            {"id": "md-engines", "name_zh": "分子动力学引擎", "name_en": "MD Engines"},
            {"id": "force-fields", "name_zh": "力场与参数化", "name_en": "Force Fields & Parameterization"},
            {"id": "enhanced-sampling-fe", "name_zh": "增强采样与自由能", "name_en": "Enhanced Sampling & Free Energy"},
            {"id": "trajectory-analysis", "name_zh": "轨迹与构象分析", "name_en": "Trajectory & Analysis"},
            {"id": "coarse-grained-mc", "name_zh": "粗粒化与蒙特卡洛", "name_en": "Coarse-Grained & Monte Carlo"},
        ],
    },
    {
        "id": "ml-ai-chemistry",
        "name_zh": "化学 AI 与机器学习势",
        "name_en": "AI4Chem & ML Potentials",
        "desc_zh": "机器学习原子间势 (MLIP)、分子图网络性质预测、生成式分子设计、化学大模型与基准集。",
        "desc_en": "ML interatomic potentials, GNN property prediction, generative design, Chem LLMs, and benchmarks.",
        "icon": "Sparkles",
        "subcategories": [
            {"id": "mlip-potentials", "name_zh": "机器学习原子间势 (MLIP)", "name_en": "ML Interatomic Potentials"},
            {"id": "property-gnn", "name_zh": "分子性质预测与图网络", "name_en": "Property Prediction & GNNs"},
            {"id": "generative-design", "name_zh": "生成式分子设计", "name_en": "Generative Molecular Design"},
            {"id": "chem-llm-agents", "name_zh": "化学大模型与智能体", "name_en": "Chem LLMs & Agents"},
            {"id": "datasets-benchmarks", "name_zh": "数据集与基准测试", "name_en": "Datasets & Benchmarks"},
        ],
    },
    {
        "id": "cheminformatics",
        "name_zh": "化学信息学与分子表征",
        "name_en": "Cheminformatics & Representations",
        "desc_zh": "核心化学信息学工具包、SMILES/InChI/SELFIES、分子指纹与相似度、构象生成及格式转换。",
        "desc_en": "Core toolkits, SMILES/InChI/SELFIES, fingerprints & similarity, 3D conformers, and format converters.",
        "icon": "Hexagon",
        "subcategories": [
            {"id": "core-toolkits", "name_zh": "核心化学信息学库", "name_en": "Core Cheminformatics Toolkits"},
            {"id": "smiles-inchi-selfies", "name_zh": "SMILES / InChI / SELFIES", "name_en": "SMILES / InChI / SELFIES"},
            {"id": "fingerprints-similarity", "name_zh": "分子指纹与化学空间", "name_en": "Fingerprints & Chemical Space"},
            {"id": "conformer-3d", "name_zh": "构象生成与 3D 几何", "name_en": "Conformers & 3D Geometry"},
            {"id": "format-converters", "name_zh": "化学文件格式解析转换", "name_en": "Chemical Format Parsers"},
        ],
    },
    {
        "id": "drug-discovery",
        "name_zh": "药物发现与分子对接",
        "name_en": "Drug Discovery & Molecular Docking",
        "desc_zh": "分子对接与打分、虚拟筛选、QSAR/ADMET 毒理预测、靶点与药效团及生信数据库客户端。",
        "desc_en": "Molecular docking, virtual screening, QSAR/ADMET/Tox, SBDD/peptides, and bioactivity DB clients.",
        "icon": "Pill",
        "subcategories": [
            {"id": "docking-scoring", "name_zh": "分子对接与打分函数", "name_en": "Docking & Scoring"},
            {"id": "virtual-screening", "name_zh": "虚拟筛选与药效团", "name_en": "Virtual Screening & Pharmacophore"},
            {"id": "qsar-admet", "name_zh": "QSAR / ADMET 与成药性", "name_en": "QSAR / ADMET & Toxicity"},
            {"id": "sbdd-peptides", "name_zh": "基于结构的药物与多肽设计", "name_en": "SBDD & Peptide Design"},
            {"id": "bioactivity-clients", "name_zh": "ChEMBL / PubChem 数据库工具", "name_en": "Bioactivity DB Clients"},
        ],
    },
    {
        "id": "spectroscopy-analytical",
        "name_zh": "波谱光谱与分析化学",
        "name_en": "Spectroscopy & Analytical Chemistry",
        "desc_zh": "NMR 核磁共振、质谱与代谢/蛋白组、拉曼/红外/紫外、X 射线 XRD/XPS/XAS、色谱与化学计量学。",
        "desc_en": "NMR, mass spectrometry & omics, Raman/FTIR/UV-Vis, XRD/XPS/XAS, chromatography, and chemometrics.",
        "icon": "Waves",
        "subcategories": [
            {"id": "nmr-spectroscopy", "name_zh": "核磁共振 (NMR / DOSY)", "name_en": "NMR Spectroscopy"},
            {"id": "mass-spectrometry", "name_zh": "质谱与组学 (MS / LC-MS)", "name_en": "Mass Spectrometry & Omics"},
            {"id": "optical-spectroscopy", "name_zh": "拉曼 / 红外 / 紫外光谱", "name_en": "Raman / FTIR / UV-Vis"},
            {"id": "xray-diffraction", "name_zh": "X 射线衍射与吸收 (XRD/XPS)", "name_en": "XRD / XPS / XAS"},
            {"id": "chromatography-separation", "name_zh": "色谱与分离分析 (HPLC/GC)", "name_en": "Chromatography (HPLC/GC)"},
            {"id": "chemometrics-peaks", "name_zh": "化学计量学与谱峰拟合", "name_en": "Chemometrics & Peak Fitting"},
        ],
    },
    {
        "id": "materials-crystallography",
        "name_zh": "材料化学与晶体学",
        "name_en": "Materials Science & Crystallography",
        "desc_zh": "晶体结构与 CIF 对称性、高通量材料信息学、MOF/沸石多孔材料、声子/相图 CALPHAD 与高分子。",
        "desc_en": "Crystal structures & CIF, high-throughput informatics, MOFs/zeolites, phonons/CALPHAD, and polymers.",
        "icon": "Gem",
        "subcategories": [
            {"id": "crystal-cif", "name_zh": "晶体学与 CIF 对称性", "name_en": "Crystallography & CIF"},
            {"id": "ht-materials-informatics", "name_zh": "高通量计算与材料信息学", "name_en": "Materials Informatics & Workflows"},
            {"id": "mofs-zeolites", "name_zh": "MOF / COF 与多孔材料", "name_en": "MOFs / COFs & Porous Media"},
            {"id": "solidstate-calphad", "name_zh": "固态物理、声子与 CALPHAD", "name_en": "Solid-State, Phonons & CALPHAD"},
            {"id": "polymers-softmatter", "name_zh": "高分子与软物质化学", "name_en": "Polymers & Soft Matter"},
        ],
    },
    {
        "id": "electrochemistry-energy",
        "name_zh": "电化学、电池与能源",
        "name_en": "Electrochemistry, Batteries & Energy",
        "desc_zh": "锂电池建模与循环分析、循环伏安 CV 与阻抗谱 EIS、电化学工作站解析、燃料电池与电催化。",
        "desc_en": "Battery modeling & cycling, CV & impedance (EIS), potentiostat parsers, fuel cells & electrocatalysis.",
        "icon": "BatteryCharging",
        "subcategories": [
            {"id": "battery-modeling", "name_zh": "电池建模与循环分析", "name_en": "Battery Modeling & Cycling"},
            {"id": "cv-eis", "name_zh": "循环伏安与交流阻抗 (CV/EIS)", "name_en": "CV & Impedance (EIS)"},
            {"id": "potentiostat-parsers", "name_zh": "电化学仪数据解析与原位联用", "name_en": "Potentiostat & In-Situ Parsers"},
            {"id": "fuelcell-electrocatalysis", "name_zh": "燃料电池、腐蚀与电催化", "name_en": "Fuel Cells & Electrocatalysis"},
        ],
    },
    {
        "id": "synthesis-catalysis",
        "name_zh": "有机合成、反应与催化",
        "name_en": "Organic Synthesis, Reactions & Catalysis",
        "desc_zh": "逆合成路径规划、反应产率与原子映射、多相/均相催化与微动力学、反应数据库及机理。",
        "desc_en": "Retrosynthesis planning, reaction prediction & atom mapping, catalysis & microkinetics, reaction DBs.",
        "icon": "FlaskConical",
        "subcategories": [
            {"id": "retrosynthesis", "name_zh": "逆合成与路线规划", "name_en": "Retrosynthesis & Planning"},
            {"id": "reaction-prediction", "name_zh": "反应预测与原子映射", "name_en": "Reaction Prediction & Mapping"},
            {"id": "catalysis-microkinetics", "name_zh": "催化与微动力学模拟", "name_en": "Catalysis & Microkinetics"},
            {"id": "reaction-db-mech", "name_zh": "反应数据库与机理分析", "name_en": "Reaction Databases & Mechanisms"},
        ],
    },
    {
        "id": "chem-eng-thermo",
        "name_zh": "化工、热力学与动力学",
        "name_en": "Chemical Engineering & Thermodynamics",
        "desc_zh": "化工流程模拟、状态方程与流体热物性、化学动力学与燃烧反应网络、反应器与分离过程。",
        "desc_en": "Process simulation, equations of state & fluid properties, kinetics & combustion, reactors & separation.",
        "icon": "Flame",
        "subcategories": [
            {"id": "process-simulation", "name_zh": "化工流程模拟与设计", "name_en": "Process Simulation"},
            {"id": "eos-fluids", "name_zh": "状态方程、相平衡与热物性", "name_en": "EOS, Phase Equilibria & Fluids"},
            {"id": "kinetics-combustion", "name_zh": "反应动力学与燃烧机理", "name_en": "Kinetics & Combustion"},
            {"id": "reactors-separation", "name_zh": "反应器、传递与分离", "name_en": "Reactors & Separation"},
        ],
    },
    {
        "id": "lab-automation-eln",
        "name_zh": "实验室自动化与数据管理",
        "name_en": "Lab Automation, Robotics & ELN",
        "desc_zh": "移液机器人与硬件控制、自动驾驶实验室与贝叶斯优化、流动化学与微流控、ELN 与文献挖掘。",
        "desc_en": "Liquid-handling robotics, self-driving labs & BO, flow chemistry, ELN/LIMS, and literature mining.",
        "icon": "Bot",
        "subcategories": [
            {"id": "liquid-handling", "name_zh": "移液机器人与实验硬件", "name_en": "Liquid Handling & Hardware"},
            {"id": "self-driving-labs", "name_zh": "自动驾驶实验室与实验优化", "name_en": "Self-Driving Labs & Optimization"},
            {"id": "flow-microfluidics", "name_zh": "流动化学与微流控", "name_en": "Flow Chemistry & Microfluidics"},
            {"id": "eln-lims-mining", "name_zh": "电子实验记录本与化学文献抽取", "name_en": "ELN / LIMS & Text Mining"},
        ],
    },
    {
        "id": "viz-plotting",
        "name_zh": "分子可视化与化学绘图",
        "name_en": "Molecular Visualization & Plotting",
        "desc_zh": "3D 分子/蛋白浏览器、2D 结构编辑器与 ChemDraw 工具、科研谱图排版与化学趋势绘图。",
        "desc_en": "3D molecular viewers, 2D structure editors & ChemDraw, scientific/spectral plotting, reaction diagrams.",
        "icon": "LineChart",
        "subcategories": [
            {"id": "3d-mol-viewers", "name_zh": "3D 分子与晶体可视化", "name_en": "3D Molecular Viewers"},
            {"id": "2d-editors-chemdraw", "name_zh": "2D 结构编辑与 ChemDraw", "name_en": "2D Editors & ChemDraw"},
            {"id": "scientific-plotting", "name_zh": "科研作图与谱图排版", "name_en": "Scientific & Spectral Plotting"},
            {"id": "reaction-energy-diagrams", "name_zh": "反应式与能垒图绘制", "name_en": "Reaction & Energy Diagrams"},
        ],
    },
    {
        "id": "biochem-structural",
        "name_zh": "生化与结构生物学交叉",
        "name_en": "Biochemistry & Structural Biology",
        "desc_zh": "蛋白-配体复合物与结构预测、酶学与代谢网络模型、核酸与糖化学建模工具。",
        "desc_en": "Protein-ligand complexes & folding, enzymology & metabolic modeling, nucleic acids & glycans.",
        "icon": "Dna",
        "subcategories": [
            {"id": "protein-ligand-folding", "name_zh": "蛋白-配体与结构建模", "name_en": "Protein-Ligand & Modeling"},
            {"id": "enzymology-metabolism", "name_zh": "酶催化与代谢网络", "name_en": "Enzymology & Metabolism"},
            {"id": "nucleic-glycans", "name_zh": "核酸与糖化学", "name_en": "Nucleic Acids & Glycans"},
        ],
    },
    {
        "id": "education-curated",
        "name_zh": "化学教学、计算与导航",
        "name_en": "Education, Calculators & Curated Lists",
        "desc_zh": "元素周期表与化学计量计算、交互式教学实验、Awesome 化学资源聚合列表与基准目录。",
        "desc_en": "Periodic tables & stoichiometry, interactive courseware, and Awesome chemistry resource lists.",
        "icon": "BookOpen",
        "subcategories": [
            {"id": "periodic-stoichiometry", "name_zh": "周期表与化学计量计算", "name_en": "Periodic Table & Stoichiometry"},
            {"id": "courseware-labs", "name_zh": "化学教学与交互实验", "name_en": "Courseware & Interactive Labs"},
            {"id": "awesome-directories", "name_zh": "Awesome 列表与资源导航", "name_en": "Awesome Lists & Directories"},
        ],
    },
]

DOMAIN_INDEX = {d["id"]: i for i, d in enumerate(DOMAINS)}
SUBCATEGORY_LIST: list[dict[str, str]] = []
SUBCATEGORY_INDEX: dict[str, int] = {}
for _dom in DOMAINS:
    for _sub in _dom["subcategories"]:
        SUBCATEGORY_INDEX[_sub["id"]] = len(SUBCATEGORY_LIST)
        SUBCATEGORY_LIST.append({**_sub, "domain_id": _dom["id"]})

# ---------------------------------------------------------------------------
# v2.0 Multi-Platform Definitions (13 Platforms & 27 Sources — 27-bit safe)
# ---------------------------------------------------------------------------

PLATFORMS: list[dict[str, str]] = [
    {"id": "github", "name_zh": "GitHub", "name_en": "GitHub"},
    {"id": "gitlab", "name_zh": "GitLab（含科研机构）", "name_en": "GitLab & Institutional"},
    {"id": "huggingface", "name_zh": "Hugging Face 模型/空间", "name_en": "Hugging Face Hub"},
    {"id": "zenodo", "name_zh": "Zenodo / Figshare 归档", "name_en": "Zenodo & Figshare"},
    {"id": "cran-bioc", "name_zh": "CRAN / Bioconductor (R)", "name_en": "CRAN & Bioconductor"},
    {"id": "conda-pypi", "name_zh": "Conda-Forge / Bioconda", "name_en": "Conda & PyPI"},
    {"id": "biotools-rsd", "name_zh": "bio.tools / RSD 科研目录", "name_en": "bio.tools & RSD"},
    {"id": "spectro-dir", "name_zh": "波谱/材料垂直目录", "name_en": "NMRbox / ms-utils / AiiDA"},
    {"id": "journals", "name_zh": "同行评议软件期刊", "name_en": "Peer-Reviewed Journals"},
    {"id": "sourceforge", "name_zh": "SourceForge 经典软件", "name_en": "SourceForge"},
    {"id": "julia-matlab", "name_zh": "Julia / MATLAB 生态", "name_en": "Julia & MATLAB"},
    {"id": "maven", "name_zh": "Maven Central (Java)", "name_en": "Maven Central"},
    {"id": "academic-web", "name_zh": "学术官网与独立软件", "name_en": "Academic & Standalone"},
]

PLATFORM_INDEX: dict[str, int] = {p["id"]: i for i, p in enumerate(PLATFORMS)}

PLATFORM_ALIASES: dict[str, str] = {
    "codeberg": "gitlab",
    "bitbucket": "gitlab",
    "gitlab-inst": "gitlab",
    "hf": "huggingface",
    "figshare": "zenodo",
    "cran": "cran-bioc",
    "bioconductor": "cran-bioc",
    "conda": "conda-pypi",
    "conda-forge": "conda-pypi",
    "bioconda": "conda-pypi",
    "pypi": "conda-pypi",
    "biotools": "biotools-rsd",
    "rsd": "biotools-rsd",
    "aiida": "spectro-dir",
    "msutils": "spectro-dir",
    "ms-utils": "spectro-dir",
    "nmrbox": "spectro-dir",
    "galaxy": "spectro-dir",
    "openalex": "journals",
    "journal": "journals",
    "julia": "julia-matlab",
    "matlab": "julia-matlab",
    "academic": "academic-web",
    "standalone": "academic-web",
}

SOURCES: list[str] = [
    "topic", "readme", "org", "awesome", "joss", "crates", "npm", "seed",
    "gitlab", "sourceforge", "conda", "cran", "bioconductor", "julia", "matlab", "maven",
    "zenodo", "figshare", "huggingface", "biotools", "rsd", "aiida", "msutils", "nmrbox",
    "galaxy", "openalex", "academic",
]

SOURCE_BIT: dict[str, int] = {s: (1 << i) for i, s in enumerate(SOURCES)}

SOURCE_ALIASES: dict[str, str] = {
    "codeberg": "gitlab",
    "bitbucket": "gitlab",
    "conda-forge": "conda",
    "bioconda": "conda",
    "hf": "huggingface",
    "ms-utils": "msutils",
    "non_github_seed": "seed",
    "curated": "seed",
}


def normalize_platform(platform: str | None) -> str:
    p = (platform or "github").strip().lower()
    if p in PLATFORM_INDEX:
        return p
    return PLATFORM_ALIASES.get(p, "academic-web")


def normalize_source(source: str | None) -> str | None:
    if not source:
        return None
    base = source.strip().lower().split(":")[0]
    if base in SOURCE_BIT:
        return base
    return SOURCE_ALIASES.get(base)

# ---------------------------------------------------------------------------
# Strict Topics vs Ambiguous Topics & False-Positive Traps
# ---------------------------------------------------------------------------

STRICT_CHEM_TOPICS = {
    "chemistry", "cheminformatics", "chemoinformatics", "computational-chemistry",
    "quantum-chemistry", "analytical-chemistry", "organic-chemistry", "inorganic-chemistry",
    "physical-chemistry", "theoretical-chemistry", "medicinal-chemistry",
    "supramolecular-chemistry", "coordination-chemistry", "organometallic-chemistry",
    "photochemistry", "atmospheric-chemistry", "geochemistry", "astrochemistry",
    "environmental-chemistry", "green-chemistry", "polymer-chemistry", "chemical-biology",
    "biophysical-chemistry", "chemical-engineering", "molecular-dynamics",
    "molecular-docking", "molecular-modeling", "molecular-visualization",
    "molecular-simulation", "molecular-graph", "molecular-generation", "smiles", "inchi",
    "selfies", "rdkit", "openbabel", "chemprop", "deepchem", "qsar", "admet",
    "drug-discovery", "drug-design", "virtual-screening", "pharmacophore",
    "retrosynthesis", "chemical-reaction", "chemical-reactions", "chembl", "pubchem",
    "density-functional-theory", "electronic-structure", "ab-initio", "hartree-fock",
    "coupled-cluster", "pyscf", "psi4", "vasp", "gaussian", "orca", "quantum-espresso",
    "cp2k", "nwchem", "xtb", "dftb", "cclib", "force-field", "force-fields",
    "machine-learning-potentials", "interatomic-potentials", "mlip", "openmm", "gromacs",
    "lammps", "mdanalysis", "mdtraj", "plumed", "free-energy", "enhanced-sampling",
    "metadynamics", "ase", "deepmd", "nmr", "nmr-spectroscopy", "mass-spectrometry",
    "msms", "lc-ms", "gc-ms", "chromatography", "hplc", "chemometrics", "raman",
    "raman-spectroscopy", "ftir", "uv-vis", "xps", "xas", "xanes", "exafs", "xrd",
    "powder-diffraction", "saxs", "sans", "metabolomics", "proteomics", "lipidomics",
    "mzml", "jcamp", "crystallography", "materials-informatics",
    "computational-materials-science", "materials-science", "pymatgen", "matminer", "cif",
    "mof", "metal-organic-frameworks", "zeolites", "perovskite", "calphad", "phonons",
    "electrochemistry", "cyclic-voltammetry", "impedance-spectroscopy", "pybamm",
    "electrocatalysis", "catalysis", "heterogeneous-catalysis", "microkinetics",
    "process-simulation", "chemical-thermodynamics", "chemical-kinetics", "combustion",
    "cantera", "coolprop", "lab-automation", "self-driving-labs", "opentrons",
    "flow-chemistry", "chemdraw", "cdxml", "periodic-table", "stoichiometry",
    "chemistry-education", "chemistry-plotter", "ai4chemistry", "llm4chem",
    "mol", "molecule", "molecules", "drug", "bioinformatics-chemistry",
}

AMBIGUOUS_TOPICS = {
    "spectroscopy", "thermodynamics", "kinetics", "dft", "battery", "batteries",
    "polymer", "polymers", "biochemistry", "quantum-mechanics", "surface-science",
    "corrosion", "fuel-cell", "microfluidics",
}

HARD_BLOCKED_REPOS = {
    "home-assistant/frontend",
    "electron/electron",
    "pallets/flask",
    "crystal-lang/crystal",
    "ansible/molecule",
    "seleniumhq/selenium",
    "rhysd/nyaovim",
    "jadjoubran/webdash",
    "nvidia/deeplearningexamples",
    "polymer/polymer",
    "lit/lit",
    "sqlalchemy/sqlalchemy",
    "carbon-app/carbon",
    "pavel-demin/red-pitaya-notes",
}

TRAP_KEYWORDS = [
    # Web / UI / DevOps
    "webcomponents", "polymer-element", "lit-element", "home-assistant", "vscode-theme",
    "neovim", "vim-plugin", "wordpress", "shopify", "woocommerce", "minecraft", "roblox",
    "discord-bot", "telegram-bot", "flask-admin", "flask-login", "electron-app",
    "ansible-role", "selenium-webdriver", "ionic-framework", "saltstack", "sqlalchemy",
    "spring-boot", "spring-framework", "apache spark", "game engine", "unity3d", "unreal engine",
    # Crypto / Web3 (Numeraire NMR / Alchemy RPC)
    "numeraire", "cryptocurrency", "blockchain", "erc20", "solidity", "ethereum",
    "defi", "web3", "crypto-address", "address-validator", "bitcoin", "solana", "forex",
    # OS / Hardware battery widgets
    "battery-indicator", "battery-monitor", "battery-status", "waybar", "polybar",
    "gnome-shell", "macbook battery", "laptop battery", "android battery", "ios battery",
    "ups monitor", "upower", "acpi battery",
    # Audio / Radio DSP DFT / Astronomy non-chem
    "audio spectrum", "music visualizer", "spectrogram audio", "fft audio",
    "discrete fourier transform audio", "guitar tuner", "sdr", "radio astronomy",
    "cosmology", "supernova", "exoplanet",
]

STRONG_CHEM_TERMS_RE = re.compile(
    r"\b("
    r"chem\w*|molecul\w*|atom\w*|smiles|inchi\w*|selfies|smarts|smirks|"
    r"rdkit|openbabel|pyscf|psi4|cp2k|lammps|gromacs|openmm|pymatgen|xtb|vasp|orca|gaussian|"
    r"multiwfn|openmolcas|molcas|octopus|siesta|gpaw|abinit|bigdft|nwchem|dalton|dirac|gamess|turbomole|q-chem|dftk|"
    r"density functional|kohn-sham|b3lyp|pbe0|ab initio|hartree-fock|coupled cluster|tight-binding|mlip|wavefunction|"
    r"force field|interatomic potential|metadynamics|free energy|molecular dynamics|"
    r"docking|qsar|admet|pharmacophore|retrosynthesis|catalys\w*|microkinetic\w*|ligand\w*|"
    r"nmr|nmrpipe|nmrbox|sparky|ccpn|spinach|easyspin|dosy|topspin|mestrenova|"
    r"spectroscop\w*|mass spectrom\w*|ms/ms|msms|xcms|msnbase|mzml|mzxml|lc-ms|gc-ms|chromatograph\w*|hplc|"
    r"raman|ftir|uv-vis|xps|xanes|exafs|xrd|diffract\w*|rietveld|gsas|fullprof|shelx|ccp4|chemometric\w*|jcamp|chemospec|hyperspec|"
    r"crystallograph\w*|cif|space group|mof|metal-organic|zeolite\w*|perovskite\w*|calphad|phonopy|spglib|vesta|jmol|gabedit|molden|"
    r"electrochem\w*|cyclic voltammetry|impedance spectroscopy|potentiostat|electrolyte|cathode|anode|pybamm|"
    r"thermodynamic\w*|equation of state|peng-robinson|nrtl|unifac|cantera|dwsim|idaes|coolprop|clapeyron|"
    r"stoichiometr\w*|molar mass|periodic table|electronegativity|titration|chemdraw|cdxml|xdrawchem|bkchem|opsin|"
    r"opentrons|self-driving lab|chemotion|electronic lab notebook|metabolom\w*|proteom\w*|lipidom\w*|aiida"
    r")\b",
    re.IGNORECASE,
)

TRAP_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(k) for k in TRAP_KEYWORDS) + r")\b",
    re.IGNORECASE,
)


def _norm_text(repo: dict[str, Any]) -> str:
    parts = [
        repo.get("full_name") or "",
        repo.get("description") or "",
        " ".join(repo.get("topics") or []),
        repo.get("readme_snippet") or "",
    ]
    return " ".join(parts).lower()


def score_chemistry_relevance(
    repo: dict[str, Any],
    signals: set[str],
    seed_entry: dict[str, Any] | None = None,
    chem_orgs: set[str] | None = None,
) -> tuple[bool, int, str]:
    """
    Determine whether a repo/tool across any platform is genuinely chemistry-related.
    Returns (accepted, score, reason).
    """
    full_name = (repo.get("full_name") or "").strip()
    lower_name = full_name.lower()
    owner = lower_name.split("/")[0] if "/" in lower_name else ""
    platform = normalize_platform(repo.get("platform") or "github")
    norm_signals = {ns for s in signals if (ns := normalize_source(s))}

    if lower_name in HARD_BLOCKED_REPOS:
        return False, -100, "hard_blocked"

    # Also block known trap repo slugs when prefixed with platform: (e.g. gitlab:ansible/molecule)
    unprefixed_name = lower_name.split(":", 1)[1] if ":" in lower_name else lower_name
    if unprefixed_name in HARD_BLOCKED_REPOS:
        return False, -100, "hard_blocked"

    if seed_entry is not None:
        return True, 120, "seed"

    if repo.get("is_fork"):
        return False, -50, "fork"

    desc = (repo.get("description") or "").strip()
    topics = {t.lower() for t in (repo.get("topics") or [])}
    stars = int(repo.get("stars") or 0)
    downloads = int(repo.get("downloads") or 0)
    has_release = bool(repo.get("release_tag"))

    text = _norm_text(repo)

    # Check trap keywords unless counterbalanced by strong chemistry evidence
    trap_hits = TRAP_RE.findall(text)
    chem_hits = STRONG_CHEM_TERMS_RE.findall(text)
    unique_chem_hits = {m.lower() for m in chem_hits}

    if trap_hits and len(unique_chem_hits) < 2 and not (topics & STRICT_CHEM_TOPICS):
        return False, -40, f"trap:{trap_hits[0]}"

    # Special guard: Polymer.js / webcomponents
    if ("polymer" in topics or "polymer" in lower_name) and not chem_hits and not (
        topics & (STRICT_CHEM_TOPICS - {"polymer-chemistry"})
    ):
        if any(w in text for w in ("webcomponent", "custom element", "html", "javascript", "lit", "dom", "css")):
            return False, -30, "trap:polymer_web"
        if "polymer" in topics:
            return False, -30, "trap:polymer_web"

    # Special guard: NMR crypto / wallet
    if ("nmr" in topics or "nmr" in lower_name) and any(
        w in text for w in ("crypto", "token", "wallet", "numeraire", "coin", "blockchain")
    ):
        return False, -50, "trap:nmr_crypto"

    # Special guard: battery desktop/OS widgets
    if ("battery" in topics or "batteries" in topics or "battery" in lower_name) and not chem_hits and not (
        {"electrochemistry", "pybamm", "lithium", "cathode", "electrolyte", "cyclic-voltammetry"} & topics
    ):
        if any(
            w in text
            for w in (
                "widget", "tray", "status bar", "percentage", "laptop", "charge level",
                "macos", "gnome", "kde", "android", "iphone", "battery saver",
            )
        ):
            return False, -40, "trap:battery_os"

    # Special guard: DFT audio/signal
    if ("dft" in topics or "dft" in lower_name) and not chem_hits and any(
        w in text for w in ("fourier", "fft", "audio", "signal", "image", "spectrum analyzer", "dsp")
    ):
        return False, -40, "trap:dft_dsp"

    # Special guard: non-GitHub general-purpose traps (Flask web, ElectronJS, Crystal lang, Selenium, Ansible Molecule)
    if platform != "github":
        if any(
            w in text
            for w in (
                "flask web", "micro web framework", "selenium webdriver", "electron framework",
                "crystal programming language", "ansible molecule", "saltstack",
            )
        ) and len(unique_chem_hits) < 2:
            return False, -40, "trap:non_chem_software"

    score = 0
    if chem_orgs and owner in {o.lower() for o in chem_orgs}:
        score += 35
    if "org" in norm_signals:
        score += 20
    if "joss" in norm_signals:
        score += 30
    if "awesome" in norm_signals:
        score += 25
    if "readme" in norm_signals:
        score += 25

    # Multi-platform provenance weights (chemistry-dedicated directories vs general platforms)
    if norm_signals & {"aiida", "msutils", "nmrbox"}:
        score += 35
    if "academic" in norm_signals:
        score += 30
    if "openalex" in norm_signals:
        # Peer-reviewed software papers still need >=1 chem hit or strict topic to avoid physics/CS bleed
        if unique_chem_hits or (topics & STRICT_CHEM_TOPICS):
            score += 30
        else:
            score += 10
    if norm_signals & {"cran", "bioconductor"}:
        score += 20
    if norm_signals & {"biotools", "rsd", "julia", "matlab"}:
        score += 15
    if norm_signals & {"gitlab", "zenodo", "figshare", "sourceforge", "conda", "huggingface", "maven", "galaxy"}:
        score += 10

    strict_topic_hits = topics & STRICT_CHEM_TOPICS
    ambig_topic_hits = topics & AMBIGUOUS_TOPICS
    score += min(60, len(strict_topic_hits) * 30)
    if ambig_topic_hits and not strict_topic_hits:
        score += 10

    score += min(45, len(unique_chem_hits) * 15)

    # For general non-GitHub platforms (HF/Conda/Maven/Zenodo/Figshare/GitLab/SF/Galaxy/bio.tools/RSD),
    # require explicit chemistry evidence (chem_hits or strict topic or trusted chem-vertical source)
    trusted_chem_sources = {"seed", "aiida", "msutils", "nmrbox", "academic", "joss", "org", "awesome"}
    if platform != "github" and not (norm_signals & trusted_chem_sources):
        if not unique_chem_hits and not strict_topic_hits:
            return False, score, "non_github_no_chem_evidence"

    # Low-quality empty repo filter (GitHub requires stars/desc/release/trusted signal; non-GitHub allows desc or downloads)
    if (
        stars == 0
        and downloads == 0
        and not desc
        and not has_release
        and not (norm_signals & {"org", "joss", "awesome", "seed", "aiida", "msutils", "nmrbox", "academic"})
    ):
        return False, 0, "empty_zero_star"

    if score >= 25:
        return True, score, "accepted"

    return False, score, "insufficient_evidence"


# ---------------------------------------------------------------------------
# Multi-Domain & Subcategory Classification Rules
# ---------------------------------------------------------------------------

SUBCATEGORY_RULES: dict[str, list[str]] = {
    # 1. Quantum Chemistry
    "dft-electronic": ["dft", "density-functional-theory", "density functional", "vasp", "quantum-espresso", "cp2k", "abinit", "gpaw", "siesta", "elk", "wien2k", "kohn-sham", "plane-wave", "electronic-structure", "electronic structure", "bader", "wannier", "octopus", "bigdft", "exciting", "dftk"],
    "wavefunction-abinitio": ["pyscf", "psi4", "nwchem", "orca", "gaussian", "ab-initio", "ab initio", "hartree-fock", "coupled-cluster", "coupled cluster", "ccsd", "casscf", "mp2", "fci", "mcscf", "qchem", "molpro", "cfour", "dirac", "multiwfn", "openmolcas", "molcas", "dalton", "mrchem", "gamess"],
    "semiempirical-xtb": ["xtb", "dftb", "mopac", "semiempirical", "tight-binding", "gfn2", "crest", "pm7", "am1"],
    "qc-parsers-workflows": ["cclib", "qcarchive", "qcdb", "ase", "qmflows", "aiida", "custodian", "pyiron", "quantum chemistry", "quantum-chemistry", "computational-chemistry", "transition state", "neb", "irc"],
    "quantum-computing-chem": ["openfermion", "pennylane", "qiskit-nature", "vqe", "quantum computing", "quantum-mechanics", "qubit hamiltonian"],
    # 2. Molecular Dynamics
    "md-engines": ["lammps", "gromacs", "openmm", "amber", "namd", "charmm", "hoomd", "molecular-dynamics", "molecular dynamics", "molecular-simulation", "cp2k", "molly"],
    "force-fields": ["force-field", "force-fields", "force field", "openff", "smirnoff", "antechamber", "parmed", "gaff", "opls", "ambertools", "reaxff"],
    "enhanced-sampling-fe": ["plumed", "free-energy", "free energy", "enhanced-sampling", "metadynamics", "alchemical", "fep", "umbrella sampling", "thermodynamic integration", "pmx"],
    "trajectory-analysis": ["mdanalysis", "mdtraj", "cpptraj", "pytraj", "trajectory", "rmsd", "ramachandran", "vmd"],
    "coarse-grained-mc": ["coarse-grained", "martini", "monte carlo", "mc simulation", "dissipative particle"],
    # 3. ML & AI Chemistry
    "mlip-potentials": ["mlip", "machine-learning-potentials", "interatomic-potentials", "interatomic potential", "deepmd", "mace", "nequip", "allegro", "chgnet", "m3gnet", "orb-models", "sevennet", "schnet", "painn", "ani-2x", "torchani", "acepotentials"],
    "property-gnn": ["chemprop", "deepchem", "graph neural network", "molecular-graph", "mpnn", "dgllife", "torchdrug", "attentivefp", "admet-ai", "chemberta"],
    "generative-design": ["molecular-generation", "de novo", "reinvent", "molgan", "jtnn", "diffusion molecule", "3d generation", "scaffold hopping", "drug-design"],
    "chem-llm-agents": ["llm4chem", "ai4chemistry", "chemcrow", "chembench", "chemllm", "mol-instructions", "chemistry agent", "reaction llm"],
    "datasets-benchmarks": ["therapeutics data commons", "tdc", "moleculenet", "qm9", "oc20", "oc22", "open-catalyst", "moses", "guacamol", "matbench", "chem-benchmark"],
    # 4. Cheminformatics
    "core-toolkits": ["rdkit", "openbabel", "cdk", "indigo", "datamol", "cheminformatics", "chemoinformatics", "blueobelisk", "cinfony", "opsin", "rcdk", "chemminer", "knime"],
    "smiles-inchi-selfies": ["smiles", "inchi", "inchikey", "selfies", "smarts", "canonicalize", "bigsmiles", "deepsmiles"],
    "fingerprints-similarity": ["morgan fingerprint", "ecfp", "tanimoto", "maccs", "chemical space", "umap chem", "butina", "scaffold"],
    "conformer-3d": ["conformer", "etkdg", "torsion", "3d geometry", "rmsd align", "chirality", "stereochem"],
    "format-converters": ["sdf", "mol2", "pdb", "xyz", "molfile", "cml", "format converter", "chemfiles"],
    # 5. Drug Discovery
    "docking-scoring": ["docking", "molecular-docking", "autodock", "vina", "gnina", "smina", "diffdock", "equibind", "scoring function", "binding affinity"],
    "virtual-screening": ["virtual-screening", "virtual screening", "pharmacophore", "ligand-based", "hit discovery", "ultra-large"],
    "qsar-admet": ["qsar", "admet", "pkcsm", "tox21", "lipinski", "solubility", "permeability", "herg", "bbb", "toxicity prediction"],
    "sbdd-peptides": ["sbdd", "fbdd", "fragment-based", "peptide", "protac", "macrocycle", "covalent inhibitor", "medicinal-chemistry"],
    "bioactivity-clients": ["chembl", "pubchem", "pubchempy", "drugbank", "bindingdb", "zinc database", "unichem"],
    # 6. Spectroscopy & Analytical
    "nmr-spectroscopy": ["nmr", "nmr-spectroscopy", "dosy", "topspin", "mnova", "mestrenova", "nmrpipe", "nmrglue", "nmrium", "spectrochempy", "bruker", "chemical shift", "j-coupling", "spin system", "fid", "nmrbox", "sparky", "ccpn", "spinach", "easyspin", "pepsnmr", "rnmr1d", "nmrtools", "gnat", "ssnake", "dmfit"],
    "mass-spectrometry": ["mass-spectrometry", "mass spectrometry", "msms", "ms/ms", "lc-ms", "gc-ms", "mzml", "mzxml", "openms", "matchms", "fragpipe", "gnps", "sirius", "magma", "metabolomics", "proteomics", "lipidomics", "fragmentation", "xcms", "msnbase", "ms-utils", "maldiquant"],
    "optical-spectroscopy": ["raman", "raman-spectroscopy", "ftir", "atr-ftir", "infrared spectrum", "uv-vis", "absorbance", "fluorescence spectrum", "circular dichroism", "hyperspec", "chemospec"],
    "xray-diffraction": ["xrd", "powder-diffraction", "diffractogram", "rietveld", "xps", "xas", "xanes", "exafs", "saxs", "sans", "synchrotron", "bragg", "gsas", "fullprof"],
    "chromatography-separation": ["chromatography", "hplc", "uhplc", "gc-ms", "chromatogram", "retention time", "openchrom", "elution"],
    "chemometrics-peaks": ["chemometrics", "baseline correction", "peak picking", "peak fitting", "deconvolution", "pls", "mcr-als", "jcamp", "jcamp-dx", "fityk", "mdatools", "prospectr", "chemospec"],
    # 7. Materials & Crystallography
    "crystal-cif": ["crystallography", "cif", "space group", "spglib", "gemmi", "pyxtal", "wyckoff", "bravais", "miller", "unit cell", "poscar", "shelx", "ccp4", "vesta", "iucr"],
    "ht-materials-informatics": ["pymatgen", "matminer", "materials-informatics", "computational-materials-science", "materials-science", "atomate", "fireworks", "optimade", "nomad", "aflow", "materials project", "materials cloud", "aiida"],
    "mofs-zeolites": ["mof", "metal-organic-frameworks", "metal-organic framework", "zeolite", "zeolites", "cof", "poreblazer", "zeo++", "adsorption isotherm", "porosity"],
    "solidstate-calphad": ["phonopy", "phonon", "calphad", "pycalphad", "phase diagram", "band structure", "dos", "elastic tensor", "perovskite", "thermoelectric"],
    "polymers-softmatter": ["polymer-chemistry", "polymers", "copolymer", "monomer", "polymerization", "glass transition", "soft matter", "polymer informatics"],
    # 8. Electrochemistry & Energy
    "battery-modeling": ["pybamm", "battery", "lithium-ion", "cathode", "anode", "electrolyte", "sei", "solid-state battery", "cycling", "capacity fade", "galvanostatic"],
    "cv-eis": ["cyclic-voltammetry", "cyclic voltammetry", "impedance-spectroscopy", "eis", "nyquist", "bode", "randles", "tafel", "voltammetry", "chronoamperometry", "zfit"],
    "potentiostat-parsers": ["potentiostat", "biologic", "gamry", "autolab", "ec-lab", "ixdat", "mpt file", "dta file"],
    "fuelcell-electrocatalysis": ["electrocatalysis", "fuel-cell", "fuel cell", "pem", "oxygen reduction", "orr", "her", "oer", "co2rr", "electrolysis", "corrosion", "electrochemistry"],
    # 9. Synthesis & Catalysis
    "retrosynthesis": ["retrosynthesis", "aizynthfinder", "askcos", "synthesis planning", "route planning", "synthetic accessibility"],
    "reaction-prediction": ["reaction-prediction", "reaction prediction", "rxnmapper", "atom-mapping", "atom mapping", "smirks", "reaction template", "forward synthesis", "yield prediction"],
    "catalysis-microkinetics": ["catalysis", "heterogeneous-catalysis", "microkinetics", "microkinetic", "adsorption energy", "volcano plot", "sabatier", "ligand cone angle", "buried volume"],
    "reaction-db-mech": ["open-reaction-database", "ord-schema", "chemical-reaction", "chemical-reactions", "reaction mechanism", "organic-chemistry", "organometallic"],
    # 10. ChemEng & Thermo
    "process-simulation": ["process-simulation", "process simulation", "dwsim", "idaes", "pyomo", "flowsheet", "aspen", "distillation", "chemical-engineering"],
    "eos-fluids": ["coolprop", "thermo", "peng-robinson", "soave-redlich-kwong", "nrtl", "unifac", "uniquac", "vle", "equation of state", "chemical-thermodynamics", "fugacity", "activity coefficient", "clapeyron", "chnosz"],
    "kinetics-combustion": ["cantera", "rmg-py", "chemkin", "combustion", "chemical-kinetics", "ignition delay", "flame speed", "reaction network", "arrhenius"],
    "reactors-separation": ["cstr", "pfr", "packed bed", "membrane separation", "absorption column", "heat exchanger", "mass transfer"],
    # 11. Lab Automation & ELN
    "liquid-handling": ["opentrons", "pylabrobot", "liquid-handling", "liquid handling", "pipetting", "tecan", "hamilton", "lab-automation"],
    "self-driving-labs": ["self-driving-labs", "self-driving lab", "autonomous lab", "bayesian optimization chemistry", "closed-loop", "olympus"],
    "flow-microfluidics": ["flow-chemistry", "flow chemistry", "microfluidics", "droplet microfluidics", "slug flow"],
    "eln-lims-mining": ["chemotion", "electronic lab notebook", "eln", "lims", "datalab", "chemdataextractor", "chemical ner", "ocsr", "molecular image recognition"],
    # 12. Visualization & Plotting
    "3d-mol-viewers": ["molstar", "3dmol", "nglviewer", "avogadro", "pymol", "molecular-visualization", "molecular viewer", "webgl molecule", "ovito", "jmol", "gabedit", "molden", "wxmacmolplt", "vesta", "vmd"],
    "2d-editors-chemdraw": ["ketcher", "smilesdrawer", "chemdraw", "cdxml", "kekule", "2d structure", "chemical editor", "jsme", "rdkitjs", "xdrawchem", "bkchem", "chemtool", "gchempaint"],
    "scientific-plotting": ["plotium", "chemistry-plotter", "figure preparation", "spectra viewer", "spectrum plot", "publication-ready", "periodic trends", "qtiplot"],
    "reaction-energy-diagrams": ["energy diagram", "reaction coordinate", "potential energy surface", "pes plot", "chemfig", "mhchem"],
    # 13. Biochem & Structural
    "protein-ligand-folding": ["alphafold", "boltz", "colabfold", "protein-ligand", "protein folding", "biopython", "biotite", "prody", "rosetta"],
    "enzymology-metabolism": ["enzymology", "cobra", "cobrapy", "metabolic network", "sbml", "michaelis-menten", "biochemistry", "chemical-biology"],
    "nucleic-glycans": ["rna structure", "dna origami", "glycan", "oligonucleotide", "nucleic acid"],
    # 14. Education & Curated
    "periodic-stoichiometry": ["periodic-table", "periodic table", "mendeleev", "stoichiometry", "molar mass", "balance chemical", "chemical equation"],
    "courseware-labs": ["chemistry-education", "chemistry course", "virtual lab", "titration simulator", "phet"],
    "awesome-directories": ["awesome-chemistry", "awesome-cheminformatics", "awesome-python-chemistry", "awesome-quantum", "awesome-materials", "awesome-drug", "awesome-spectra", "curated list", "awesome "],
}


def classify_repo(
    repo: dict[str, Any],
    signals: set[str],
    seed_entry: dict[str, Any] | None = None,
) -> tuple[str, list[str], list[str], bool]:
    """
    Assign (primary_domain, domains_list, subcategories_list, is_awesome_list).
    """
    full_name = (repo.get("full_name") or "").lower()
    desc = (repo.get("description") or "").lower()
    topics = [t.lower() for t in (repo.get("topics") or [])]
    readme = (repo.get("readme_snippet") or "").lower()
    query_hints = " ".join(s for s in signals if ":" in s).lower()

    text = f"{full_name} {desc} {' '.join(topics)} {readme} {query_hints}"

    if seed_entry:
        doms = list(seed_entry.get("domains") or [])
        subs = list(seed_entry.get("subcategories") or [])
        if doms:
            is_awesome = "awesome" in full_name or "awesome-directories" in subs
            return doms[0], doms[:3], subs[:4], is_awesome

    sub_scores: dict[str, int] = {}
    for sub_id, keywords in SUBCATEGORY_RULES.items():
        pts = 0
        for kw in keywords:
            if kw in topics:
                pts += 5
            elif kw in full_name:
                pts += 4
            elif kw in desc or kw in query_hints:
                pts += 3
            elif kw in readme:
                pts += 2
        if pts > 0:
            sub_scores[sub_id] = pts

    # Aggregate domain scores from matched subcategories
    dom_scores: dict[str, int] = {}
    for sub_id, pts in sub_scores.items():
        dom_id = SUBCATEGORY_LIST[SUBCATEGORY_INDEX[sub_id]]["domain_id"]
        dom_scores[dom_id] = dom_scores.get(dom_id, 0) + pts

    # Fallback domain mapping if no specific subcategory hit
    if not dom_scores:
        if any(k in text for k in ("spectro", "nmr", "mass", "xrd", "raman", "ftir", "chromatog")):
            dom_scores["spectroscopy-analytical"] = 2
        elif any(k in text for k in ("quantum", "dft", "orbital", "ab initio", "hartree")):
            dom_scores["quantum-chemistry"] = 2
        elif any(k in text for k in ("molecular dynamics", "trajectory", "lammps", "gromacs")):
            dom_scores["molecular-dynamics"] = 2
        elif any(k in text for k in ("crystal", "material", "alloy", "lattice", "cif")):
            dom_scores["materials-crystallography"] = 2
        elif any(k in text for k in ("battery", "electrochem", "voltammetry", "impedance")):
            dom_scores["electrochemistry-energy"] = 2
        elif any(k in text for k in ("docking", "drug", "ligand", "qsar", "admet")):
            dom_scores["drug-discovery"] = 2
        elif any(k in text for k in ("reaction", "synthesis", "catalys")):
            dom_scores["synthesis-catalysis"] = 2
        elif any(k in text for k in ("thermo", "process", "kinetic", "fluid", "reactor")):
            dom_scores["chem-eng-thermo"] = 2
        elif any(k in text for k in ("robot", "opentrons", "eln", "automation")):
            dom_scores["lab-automation-eln"] = 2
        elif any(k in text for k in ("plot", "visual", "viewer", "draw", "editor")):
            dom_scores["viz-plotting"] = 2
        elif any(k in text for k in ("protein", "enzyme", "biochem", "metabol")):
            dom_scores["biochem-structural"] = 2
        elif any(k in text for k in ("neural", "machine learning", "deep learning", "gnn", "llm")):
            dom_scores["ml-ai-chemistry"] = 2
        elif any(k in text for k in ("periodic table", "stoichiometry", "awesome", "course")):
            dom_scores["education-curated"] = 2
        else:
            dom_scores["cheminformatics"] = 1

    sorted_doms = sorted(dom_scores.items(), key=lambda kv: (-kv[1], kv[0]))
    sorted_subs = sorted(sub_scores.items(), key=lambda kv: (-kv[1], kv[0]))

    primary_dom = sorted_doms[0][0]
    domains_out = [d for d, _ in sorted_doms[:3]]
    subs_out = [s for s, _ in sorted_subs[:4]]

    is_awesome = "awesome" in full_name or "awesome-directories" in subs_out or (
        "awesome" in desc and ("curated" in desc or "list" in desc or "resources" in desc)
    )
    if is_awesome and "education-curated" not in domains_out:
        domains_out = (domains_out + ["education-curated"])[:3]

    return primary_dom, domains_out, subs_out, is_awesome


def compute_quality_and_flags(
    repo: dict[str, Any],
    relevance_score: int,
    pushed_days_ago: int,
    created_days_ago: int,
    signals: set[str],
    is_awesome: bool,
) -> tuple[float, int]:
    """
    Return (quality_score, flags_bitmask).
    flags_bitmask:
      bit 0 (1): archived
      bit 1 (2): is_new (created <= 14d OR newly discovered in weekly sync)
      bit 2 (4): is_niche_gem (stars < 60, active <= 365d or released, relevance >= 35)
      bit 3 (8): is_joss / peer-reviewed (joss OR openalex OR is_peer_reviewed)
      bit 4 (16): is_awesome_list
      bit 5 (32): is_non_github (platform != "github")
    """
    platform = normalize_platform(repo.get("platform") or "github")
    norm_signals = {ns for s in signals if (ns := normalize_source(s))}
    stars = int(repo.get("stars") or 0)
    downloads = int(repo.get("downloads") or 0)
    archived = bool(repo.get("is_archived"))
    has_release = bool(repo.get("release_tag"))
    has_license = bool(repo.get("license"))
    has_desc = len((repo.get("description") or "").strip()) >= 15
    is_seed = "seed" in norm_signals

    # Normalized multi-platform impact score (0..45)
    if platform == "github":
        impact_pts = min(45.0, math.log10(stars + 1) * 13.5)
    elif platform in ("gitlab", "sourceforge"):
        star_sig = math.log10(stars + 1) * 15.0
        dl_sig = math.log10(downloads + 1) * 7.5 if downloads > 0 else 0.0
        seed_floor = 26.0 if is_seed else 0.0
        impact_pts = min(45.0, max(star_sig, dl_sig, seed_floor))
    elif platform == "huggingface":
        like_sig = math.log10(stars + 1) * 16.0
        dl_sig = math.log10(downloads + 1) * 8.0 if downloads > 0 else 0.0
        bonus = 4.0 if (stars > 0 and downloads > 0) else 0.0
        impact_pts = min(45.0, max(like_sig, dl_sig) + bonus)
    elif platform in ("conda-pypi", "cran-bioc", "maven", "julia-matlab"):
        star_sig = math.log10(stars + 1) * 13.5
        dl_sig = math.log10(downloads + 1) * 7.2 if downloads > 0 else 0.0
        curated_floor = 28.0 if is_seed else (18.0 if (stars == 0 and downloads == 0) else 14.0)
        impact_pts = min(45.0, max(star_sig, dl_sig, curated_floor))
    elif platform == "journals":
        # stars holds OpenAlex cited_by_count
        impact_pts = min(45.0, math.log10(stars + 1) * 16.0 + 10.0)
    else:
        # zenodo, biotools-rsd, spectro-dir, academic-web
        curated_floor = 28.0 if is_seed else (20.0 if platform in ("spectro-dir", "biotools-rsd", "academic-web") else 16.0)
        star_dl = max(
            math.log10(stars + 1) * 14.0,
            math.log10(downloads + 1) * 7.5 if downloads > 0 else 0.0,
        )
        impact_pts = min(45.0, max(curated_floor, star_dl))

    if pushed_days_ago >= 9999 and platform != "github":
        recency_pts = 10.0 if (is_seed or platform in ("cran-bioc", "spectro-dir", "academic-web", "biotools-rsd", "journals")) else 6.0
    else:
        recency_pts = max(0.0, 22.0 * math.exp(-pushed_days_ago / 365.0))

    hygiene_pts = (8.0 if has_release else 0.0) + (6.0 if has_license else 0.0) + (6.0 if has_desc else 0.0)
    provenance_pts = min(13.0, relevance_score / 10.0)
    archive_penalty = 18.0 if archived else 0.0

    quality = round(min(100.0, max(1.0, impact_pts + recency_pts + hygiene_pts + provenance_pts - archive_penalty)), 1)

    is_new = created_days_ago <= 14 or bool(repo.get("newly_discovered"))
    is_non_github = platform != "github"
    if not is_non_github:
        is_niche_gem = (
            not archived
            and stars < 60
            and (pushed_days_ago <= 365 or has_release)
            and (relevance_score >= 35 or is_seed or "joss" in norm_signals or "org" in norm_signals)
        )
    else:
        is_niche_gem = (
            not archived
            and stars < 60
            and downloads < 50_000
            and (
                pushed_days_ago <= 540
                or has_release
                or is_seed
                or platform in ("spectro-dir", "zenodo", "biotools-rsd")
            )
            and (relevance_score >= 35 or is_seed)
        )

    is_joss = ("joss" in norm_signals) or ("openalex" in norm_signals) or bool(repo.get("is_peer_reviewed"))

    flags = 0
    if archived:
        flags |= 1
    if is_new:
        flags |= 2
    if is_niche_gem:
        flags |= 4
    if is_joss:
        flags |= 8
    if is_awesome:
        flags |= 16
    if is_non_github:
        flags |= 32

    return quality, flags


def days_since(iso_ts: str | None, now: datetime | None = None) -> int:
    if not iso_ts:
        return 9999
    now = now or datetime.now(timezone.utc)
    try:
        raw = iso_ts.strip()
        if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
            dt = datetime.fromisoformat(raw).replace(tzinfo=timezone.utc)
        else:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        return max(0, (now - dt).days)
    except Exception:
        return 9999
