#!/usr/bin/env python3
"""
OpenChemIndex v2.0 — Non-GitHub Code Forges & Package Registries Crawler.

Collects verified chemistry libraries, engines, and tools from:
  1. GitLab.com API v4 (topics, search queries, landmark projects)
  2. Institutional GitLabs (MPCDF, FZ Juelich JuGit, INRIA, ESRF, DESY, GWDG, KIT, Helmholtz, HZDR)
  3. SourceForge (directory discovery + curated classics via REST API)
  4. Codeberg (polite API v1 with graceful HTTP 429 skip)
  5. Anaconda / Conda-Forge & Bioconda (package search API)
  6. CRAN (ChemPhys Task View + CRAN full chemistry index + crandb metadata)
  7. Bioconductor (release bioc/workflows/experiment VIEWS Debian-control metadata)
  8. Maven Central (repo1.maven.org chemistry groups + Solr search)

Outputs normalized records to `.cache/ext_forges_pkgs.json`.
Uses Python 3.12 stdlib only, with per-source fault isolation and polite pacing.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import html
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT_DIR / ".cache" / "ext_forges_pkgs.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_utils import (  # noqa: E402
    DEFAULT_MAX_BYTES,
    ResponseTooLargeError,
    UnsafeURLError,
    read_response_bytes,
    safe_urlopen,
    write_json_atomic,
)
from normalizers import normalize_license as canon_license  # noqa: E402
from normalizers import normalize_language as canon_language  # noqa: E402
from normalizers import normalize_homepage, sanitize_install_cmd  # noqa: E402

SSL_CTX = ssl.create_default_context()
USER_AGENT = "OpenChemIndex-Bot/2.0 (+https://github.com/FelixJiashengFu/open-chem-index)"

# ---------------------------------------------------------------------------
# Chemistry Relevance & False-Positive Trap Filters
# ---------------------------------------------------------------------------

GITHUB_REPO_RE = re.compile(
    r"https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?(?:/|$|\s|#|\?|,|;|\))",
    re.IGNORECASE,
)

HTML_TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

TRAP_RE = re.compile(
    r"(?:"
    r"webcomponents|polymer-element|lit-element|polymer\.js|polymer\s+[123]\b|"
    r"home-assistant|vscode-theme|neovim|vim-plugin|wordpress|shopify|woocommerce|"
    r"minecraft|roblox|discord-bot|telegram-bot|flask-admin|flask-login|electron-app|"
    r"ansible-role|ansible\s+molecule|selenium-webdriver|ionic-framework|"
    r"numeraire|cryptocurrency|blockchain|erc20|solidity|ethereum|\bdefi\b|web3|bitcoin|solana|"
    r"battery-indicator|battery-monitor|battery-status|waybar|polybar|gnome-shell|"
    r"macbook\s+battery|laptop\s+battery|android\s+battery|ios\s+battery|upower|acpi\s+battery|"
    r"audio\s+spectrum|music\s+visualizer|spectrogram\s+audio|fft\s+audio|guitar\s+tuner|"
    r"opencmis|apache\s+chemistry|servicemix|open-esb|normalized\s+message\s+router|"
    r"aws\s+cdk|awscdk|cloud\s+development\s+kit|crystal-lang|cash\s+app\s+molecule|"
    r"json\s*schema|jsonschema|openapi-spec|fsspec|sqlalchemy|marshmallow|schemathesis|"
    r"docker-compose|kubernetes|terraform|webpack|eslint|prettier|"
    r"crispr\s+screen|chip-exo|chip-seq|atac-seq|cosmolog\w*|astrophys\w*|"
    r"photo\s+editor|video\s+editor|game\s+engine|ray\s*tracer|"
    r"stock\s+market|financial\s+portfolio|real\s+estate|sports\s+analytics|football|basketball|"
    r"social\s+network|dating\s+app|e-commerce|invoice|accounting|payroll"
    r")",
    re.IGNORECASE,
)

# Word-boundary strong chemistry matcher (never matches "schema" or "sqlalchemy"!)
STRONG_CHEM_RE = re.compile(
    r"(?<![a-z0-9])("
    r"chemistry|chemical|chemicals|cheminformatics|chemoinformatics|chembio|chemometrics?|"
    r"biochemistry|biochemical|geochemistry|astrochemistry|photochemistry|electrochemistry|"
    r"thermochemistry|stereochemistry|stoichiometry|medicinal\s+chemistry|computational\s+chemistry|"
    r"quantum\s+chemistry|analytical\s+chemistry|organic\s+chemistry|inorganic\s+chemistry|"
    r"physical\s+chemistry|theoretical\s+chemistry|polymer\s+chemistry|supramolecular|"
    r"organometallic|coordination\s+chemistry|chemical\s+engineering|chemical\s+kinetics|"
    r"chemical\s+reaction\w*|chemical\s+formula\w*|chemical\s+structure\w*|chemical\s+shift\w*|"
    r"molecule\w*|molecular|biomolecul\w*|macromolecul\w*|atomistic|interatomic|"
    r"smiles|smarts|smirks|inchi\w*|selfies|molfile|mol2|sdf|pdbqt|xyz\s+coord|\bcif\b|"
    r"rdkit|openbabel|pyscf|psi4|cp2k|lammps|gromacs|openmm|pymatgen|xtb|vasp|orca|gaussian|"
    r"gpaw|openmolcas|molcas|siesta|bigdft|nwchem|gamess|abinit|dftb\w*|mopac|qchem|molpro|"
    r"dalton|dirac|libxc|cclib|plumed|mdanalysis|mdtraj|ambertools|packmol|namd|charmm|tinker|"
    r"density\s+functional|kohn-sham|b3lyp|pbe0|ab\s+initio|hartree-fock|coupled\s+cluster|"
    r"ccsd|casscf|caspt2|mcscf|mp2|tddft|tight-binding|mlip|deepmd|nequip|chgnet|"
    r"force\s+field\w*|metadynamics|free\s+energy|molecular\s+dynamics|umbrella\s+sampling|"
    r"molecular\s+docking|autodock|vina|gnina|qsar|qsps?r|admet|pharmacophore|virtual\s+screening|"
    r"retrosynthesis|catalys\w*|electrocatalys\w*|microkinetic\w*|adsorption\s+isotherm|"
    r"nmr|dosy|mass\s+spectrom\w*|tandem\s+ms|ms/ms|msms|mzml|mzxml|lc-ms|gc-ms|maldi|"
    r"chromatograph\w*|hplc|uhplc|raman|ftir|infrared\s+spectr\w*|uv-vis|fluorescence\s+spectr\w*|"
    r"spectroscop\w*|spectrophotomet\w*|xps|xanes|exafs|xafs|xrd|powder\s+diffract\w*|rietveld|"
    r"saxs|sans|jcamp|hyperspectral|metabolom\w*|proteom\w*|lipidom\w*|peptid\w*|"
    r"crystallograph\w*|crystal\s+structure\w*|space\s+group|wyckoff|bravais|unit\s+cell|poscar|"
    r"mof\b|metal-organic\s+framework\w*|zeolite\w*|perovskite\w*|calphad|phonopy|phonon\w*|spglib|gemmi|"
    r"cyclic\s+voltammetry|voltammetry|impedance\s+spectroscopy|potentiostat|electrolyte|"
    r"cathode|anode|lithium-ion|li-ion|battery\s+model\w*|pybamm|fuel\s+cell|corrosion|"
    r"thermodynamic\w*|equation\s+of\s+state|peng-robinson|saft|nrtl|unifac|uniquac|"
    r"cantera|dwsim|idaes|coolprop|chemkin|combustion|phase\s+equilibri\w*|enthalpy|fugacity|"
    r"molar\s+mass|periodic\s+table|electronegativity|titration|chemdraw|cdxml|isotop\w*|"
    r"opentrons|self-driving\s+lab|chemotion|electronic\s+lab\s+notebook|"
    r"pubchem|chembl|drugbank|chebi|hmdb|massbank|metlin|gnps|sirius|xcms|openms|matchms|"
    r"opsin|biojava|jmol|avogadro|gabedit|xdrawchem|fityk|pymol|apbs|pdb2pqr|chemprop|deepchem|"
    r"materials\s+science|materials\s+informatics|solid-state\s+physics|band\s+structure|"
    r"electronic\s+structure|wavefunction|molecular\s+orbital\w*|ligand\w*|protein-ligand|"
    r"drug\s+discovery|drug\s+design|small\s+molecule\w*|bioactive\s+compound\w*|compound\s+library|"
    r"x-ray\s+diffract\w*|x-ray\s+absorp\w*|x-ray\s+fluorescen\w*|x-ray\s+scatter\w*|synchrotron|"
    r"pharmacokinetic\w*|toxicolog\w*|ecotoxicolog\w*|enzyme\s+kinetics|michaelis-menten|"
    r"electrophoresis|spectrometry|fluorometry|calorimetry|thermogravimetr\w*|potentiometr\w*|"
    r"solubility|pka|acid-base|redox|polymerization|copolymer|monomer|surfactant|colloid|"
    r"alchem\w*|thermoraw|raw\s+ms|ms1|ms2|mass\s+spectr\w*"
    r")(?![a-z0-9])",
    re.IGNORECASE,
)

STRICT_GITLAB_TOPICS = {
    "chemistry", "cheminformatics", "computational-chemistry", "quantum-chemistry",
    "molecular-dynamics", "mass-spectrometry", "crystallography", "electrochemistry",
    "catalysis", "chemical-engineering", "pymatgen", "gromacs", "drug-discovery",
}

CONDA_BLOCKED_NAME_RE = re.compile(
    r"(?:schema|sqlalchemy|docker|fsspec|openapi|pytest|sphinx|firebase|supabase|"
    r"database|rebase|base64|electron|flask|ansible|kubernetes|terraform|webpack|"
    r"eslint|numeraire|solidity|web3|blockchain|crypto|bioconductor-|"
    r"jupyter-server|nbconvert|ipython|matplotlib-base|r-base|r-mass\b|"
    r"r-assert|r-case|r-desc|r-spec|mamba|conda-build|conda-libmamba|"
    r"aws-|google-cloud-|azure-|pybabel|^babel$|opencmis|servicemix|"
    r"libgcc|libstdcxx|gfortran|openblas|lapack|cmake|ninja|meson|cython|setuptools|"
    r"wheel|pip|poetry|hatch|flit|black|ruff|mypy|flake8|pylint|isort|"
    r"fastapi|django|starlette|uvicorn|gunicorn|celery|redis|postgres|mysql|sqlite|"
    r"mongodb|elasticsearch|kafka|rabbitmq|grpc|protobuf|thrift|avro|parquet|"
    r"arrow-cpp|pyarrow|polars|dask|ray|spark|hadoop|airflow|prefect|dagster|"
    r"mlflow|wandb|optuna|hydra|omegaconf|pydantic|attrs|cattrs|click|typer|"
    r"rich|textual|prompt-toolkit|tqdm|loguru|structlog|sentry|prometheus|"
    r"grafana|jaeger|opentelemetry|httpx|aiohttp|requests|urllib3|certifi|"
    r"cryptography|paramiko|fabric|invoke|supervisor|systemd|nginx|caddy|haproxy|"
    r"azure-quantum|ibm-quantum|qiskit-ibm|cirq-google|cirq-ionq|braket|"
    r"cosmolopy|cosmology|astropy|sunpy|healpy|gwpy|gammapy|sherpa|pysynphot|"
    r"r-ggplot|r-dplyr|r-tidyr|r-shiny|r-rmarkdown|r-knitr|r-devtools|r-testthat|"
    r"r-data\.table|r-caret|r-xgboost|r-glmnet|r-lme4|r-survival|r-vegan|^mace$)",
    re.IGNORECASE,
)

CONDA_KNOWN_CHEM_PACKAGES = {
    "ase", "gpaw", "xtb", "psi4", "pyscf", "rdkit", "openmm", "lammps", "gromacs",
    "pymatgen", "cantera", "pybamm", "phonopy", "gemmi", "openbabel", "chemprop",
    "deepchem", "coolprop", "dwsim", "idaes", "mace-torch", "deepmd-kit", "ambertools",
    "dftbplus", "packmol", "spglib", "cclib", "plumed", "mdanalysis", "mdtraj", "parmed",
    "openff-toolkit", "pycalphad", "nmrglue", "spectrochempy", "mendeleev", "chempy",
    "thermo", "chemicals", "mofchecker", "pyxtal", "aiida-core", "libxc", "cp2k",
    "nwchem", "mopac", "qcelemental", "qcengine", "qcdb", "pyiron", "matminer",
    "chgnet", "nequip", "torchani", "schnetpack", "datamol", "molfeat", "mordred",
    "pubchempy", "chembl_webresource_client", "vina", "smina", "gnina", "meeko",
    "biotite", "prody", "biopython", "cobra", "cobrapy", "pyopenms", "matchms",
    "pyteomics", "xraylarch", "impedance", "ixdat", "galvani", "yadg", "pylabrobot",
    "opentrons", "abinit", "elk", "siesta", "qe", "quantum-espresso", "octopus",
    "bigdft", "openmolcas", "mrchem", "xtb-python", "dftd3", "dftd4", "simple-dftd3",
    "tblite", "tblite-python", "crest", "geometric", "berny", "pysisyphus", "pyberny",
    "openfermion", "pennylane", "qiskit-nature", "hoomd", "freud", "garnett", "foyer",
    "mbuild", "gmso", "mosdef-cassandra", "intermol", "openmmtools", "openmmforcefields",
    "openff-forcefields", "openff-interchange", "openff-bespokefit", "openff-qcsubmit",
    "alchemlyb", "pymbar", "feos", "phasepy", "epcsaft", "chemfiles", "chemfiles-python",
    "py3dmol", "nglview", "molplotly", "mols2grid", "chembl-structure-pipeline",
    "molvs", "standardiser", "dimorphite_dl", "scoria", "prolif", "oddt", "plip",
    "spyrmsd", "espaloma", "espaloma_charge", "nagl", "torchdrug", "dgllife",
    "selfies", "deepsmiles", "smact", "robocrys", "crystal-toolkit", "emmet-core",
    "mp-api", "atomate", "atomate2", "custodian", "fireworks", "monty", "phono3py",
    "seekpath", "sumo", "vaspkit", "ase-ext", "ovito", "vmd-python", "pymol-open-source",
    "avogadro2", "avogadrolibs", "apbs", "pdb2pqr", "propka", "freesasa", "dssp",
    "fpocket", "p2rank", "autodock-vina", "openmm-plumed", "openmm-torch", "openmm-ml",
    "eclabfiles", "bdf", "biologic", "pyelectro", "battdat", "cellpy", "beep",
    "pyprocar", "ifermi", "boltztrap2", "amset", "lobsterpy", "hiphive", "icet",
    "dynasor", "kaldo", "alamode", "shengbte", "calorine", "gpumd", "deepmd",
    "dpdata", "dpgen", "allegro", "sevenn", "orb-models", "fairchem-core", "ocp-models",
    "mattersim", "m3gnet", "matgl", "alignn", "cgcnn", "megnet", "jarvis-tools",
    "optimade", "aflow", "nomad-lab", "rmg", "arkane", "cantera-python", "chemkin",
    "pymars", "pyteck", "thermo-py", "fluids", "ht", "pyomo", "idaes-pse", "watertap",
    "prommis", "foqus", "chemdataextractor", "chemdataextractor2", "decimer", "molscribe",
    "rxnmapper", "aizynthfinder", "askcos", "ord-schema", "pymzml", "spectrum_utils",
    "ms2deepscore", "spec2vec", "matchmsextras", "massql", "alphapept", "mokapot",
    "percolator", "comet-ms", "msgf_plus", "xtandem", "openms", "thermorawfileparser",
    "msconvert", "pwiz", "biosaur2", "dinosaur", "hardklor", "kronik", "crux-toolkit",
    "ramanspy", "pybaselines", "lmfit", "fityk", "gsas2pkg", "diffpy.structure",
    "diffpy.pdfgui", "diffpy.cmi", "pyfai", "fabio", "silx", "hplc-py", "mocca",
    "chemometrics", "pychemometrics", "nmrium", "spike", "poky", "ccpnmr", "chargemol",
    "nmrml2isa", "nmrpro", "crystals", "crystalpytools", "easycrystallography",
    "mace", "openfe", "baybe", "bofire", "radonpy", "glycowork", "pybaselines",
    "ramanspy", "pymatviz", "chemformer", "chemcrow", "chembench", "polaris-lib",
    "fairchem-core", "orb-models", "sevenn", "pet-mad", "mattersim", "mattergen",
    "boltz", "protenix", "diffdock", "proteinmpnn", "alchemlyb", "yank", "perses",
    "openff-interchange", "openff-units", "openff-bespokefit", "openff-qcsubmit",
    "chemics", "chemformula", "periodictable", "molmass", "cirpy", "pepsnmr",
    "rnmr1d", "brukeropusreader", "opusfc", "hplc-py", "mocca", "phreeqpy",
    "chemdataextractor", "chemdataextractor2", "decimer", "molscribe", "rxnfp",
    "pyxtal", "mofchecker", "molfeat", "datamol", "yadg", "ixdat", "galvani",
    "eclabfiles", "battdat", "cellpy", "beep", "pyprocar", "ifermi", "lobsterpy",
}

MAVEN_BLOCKED_RE = re.compile(
    r"(?:opencmis|apache\.chemistry|cmis|servicemix|open-esb|awscdk|aws-cdk|"
    r"software\.amazon|cash\.molecule|vtence\.molecule|woody230|wcdevs|"
    r"springframework|quarkus|micronaut|hadoop|spark|kafka|netty|android|"
    r"kotlin-stdlib|compose|jetty|tomcat|hibernate|jackson|logback|slf4j|"
    r"junit|mockito|selenium|playwright|jenkins|gradle|maven-plugin|keycloak|"
    r"image-provider-omero|lib-orbit|map-reduce-)",
    re.IGNORECASE,
)

MAVEN_REPO1_GROUPS: list[tuple[str, str, list[str]]] = [
    ("org.openscience.cdk", "Chemistry Development Kit (CDK) Java cheminformatics module", ["cheminformatics", "chemistry", "cdk"]),
    ("io.github.msdk", "Mass Spectrometry Development Kit (MSDK) Java LC-MS/GC-MS data processing module", ["mass-spectrometry", "chemistry", "msdk"]),
    ("org.biojava", "BioJava structural biology, protein-ligand, and macromolecular chemistry Java library", ["structural-biology", "biochemistry", "biojava"]),
    ("org.rcsb", "RCSB Protein Data Bank Java macromolecular crystallography and mmCIF/PDB toolkit", ["crystallography", "structural-biology", "cif"]),
    ("io.github.dan2097", "JNA-InChI Java Native Access bindings for IUPAC InChI chemical identifiers and SMILES", ["cheminformatics", "inchi", "smiles"]),
    ("uk.ac.cam.ch.opsin", "OPSIN Open Parser for Systematic IUPAC Nomenclature to SMILES/InChI/CML chemical structures", ["cheminformatics", "chemistry", "opsin"]),
    ("uk.ac.ebi.beam", "EMBL-EBI Beam high-performance Java SMILES parser, generator, and kekulization library", ["cheminformatics", "smiles", "chemistry"]),
    ("com.epam.indigo", "EPAM Indigo universal Java cheminformatics, substructure search, and 2D structure toolkit", ["cheminformatics", "chemistry", "indigo"]),
    ("net.sf.jni-inchi", "JNI-InChI Java bindings for IUPAC International Chemical Identifier (InChI)", ["cheminformatics", "inchi", "chemistry"]),
    ("net.sourceforge.jmol", "Jmol Java 3D molecular and crystallographic structure visualization library", ["molecular-visualization", "chemistry", "jmol"]),
    ("com.actelion.research", "OpenChemLib Java cheminformatics library for 2D/3D molecules and descriptors", ["cheminformatics", "chemistry"]),
    ("org.eclipse.chemclipse", "Eclipse ChemClipse analytical chemistry, chromatography & mass spectrometry Java framework", ["chromatography", "mass-spectrometry", "chemistry"]),
    ("de.unijena.bioinf", "SIRIUS and CSI:FingerID computational mass spectrometry & metabolite structure elucidation suite", ["mass-spectrometry", "metabolomics", "chemistry"]),
]

MAVEN_GROUP_LICENSES: dict[str, str] = {
    "org.openscience.cdk": "LGPL-2.1",
    "io.github.msdk": "LGPL-2.1",
    "org.biojava": "LGPL-2.1",
    "org.rcsb": "Apache-2.0",
    "io.github.dan2097": "MIT",
    "uk.ac.cam.ch.opsin": "MIT",
    "uk.ac.ebi.beam": "BSD-2-Clause",
    "com.epam.indigo": "Apache-2.0",
    "net.sf.jni-inchi": "LGPL-3.0",
    "net.sourceforge.jmol": "LGPL-2.1",
    "com.actelion.research": "BSD-3-Clause",
    "org.eclipse.chemclipse": "EPL-1.0",
    "de.unijena.bioinf": "LGPL-3.0",
}

MAVEN_TRUSTED_GROUPS = {g for g, _, _ in MAVEN_REPO1_GROUPS} | {"eu.hoefel", "org.eclipse.chemclipse", "net.openchrom", "org.cheminfo", "de.unijena.bioinf"}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def clean_text(raw: str | None, max_len: int = 420) -> str:
    if not raw:
        return ""
    txt = html.unescape(str(raw))
    txt = HTML_TAG_RE.sub(" ", txt)
    txt = WS_RE.sub(" ", txt).strip()
    if len(txt) > max_len:
        txt = txt[: max_len - 1].rstrip() + "…"
    return txt


def to_ymd(raw: str | int | float | None) -> str:
    if raw is None or raw == "":
        return ""
    if isinstance(raw, (int, float)):
        try:
            ts = float(raw)
            if ts > 1e11:
                ts /= 1000.0
            return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        except Exception:
            return ""
    s = str(raw).strip()
    m = re.search(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        return m.group(1)
    return ""


def extract_github_url(*candidates: str | None) -> str:
    for raw in candidates:
        if not raw:
            continue
        m = GITHUB_REPO_RE.search(str(raw))
        if m:
            slug = m.group(1).rstrip("/.")
            parts = slug.split("/")
            if len(parts) == 2 and parts[0].lower() not in {"topics", "search", "orgs", "sponsors", "features", "marketplace", "apps", "settings"}:
                if parts[1].lower() not in {"issues", "pulls", "wiki", "releases"}:
                    return f"https://github.com/{parts[0]}/{parts[1]}"
    return ""


def normalize_license(raw: str | None) -> str:
    return canon_license(raw)


def infer_language(text: str, default: str = "") -> str:
    low = text.lower()
    if any(k in low for k in ("python", "pypi", "pip install", "pytorch", "numpy", "scipy", "rdkit", "pyscf", "ase")):
        return "Python"
    if any(k in low for k in ("fortran", "f90", "f95", "f77", "openmolcas", "siesta", "q-e")):
        return "Fortran"
    if any(k in low for k in ("c++", "cpp", "cmake", "pybind11", "gromacs", "lammps", "openmm")):
        return "C++"
    if any(k in low for k in ("rust", "cargo", "crates.io")):
        return "Rust"
    if any(k in low for k in ("julia", ".jl")):
        return "Julia"
    if any(k in low for k in ("matlab", "octave")):
        return "MATLAB"
    if any(k in low for k in ("java", "maven", "gradle", "jvm")):
        return "Java"
    if any(k in low for k in ("javascript", "typescript", "webgl", "react", "vue", "node.js")):
        return "JavaScript"
    if re.search(r"\br\s+package\b|\bcran\b|\bbioconductor\b", low):
        return "R"
    return default


def infer_chem_topics(name: str, desc: str) -> list[str]:
    low = f"{name} {desc}".lower()
    topics: list[str] = ["chemistry"]
    if any(k in low for k in ("openms", "matchms", "mzml", "mzxml", "msms", "ms/ms", "mass spectr", "lc-ms", "gc-ms", "maldi", "proteom", "metabolom", "thermoraw", "ms1", "ms2", "pyteomics", "comet-ms", "percolator", "moff", "crux")):
        topics.append("mass-spectrometry")
    if any(k in low for k in ("nmr", "dosy", "nmrml", "nmrglue", "bruker", "spin")):
        topics.append("nmr")
    if any(k in low for k in ("raman", "ftir", "infrared", "uv-vis", "fluorescence", "spectro", "chemometric", "jcamp")):
        topics.append("spectroscopy")
    if any(k in low for k in ("xrd", "xas", "xanes", "exafs", "xps", "saxs", "sans", "diffract", "rietveld", "synchrotron", "pyfai", "diffpy")):
        topics.append("xrd")
    if any(k in low for k in ("chromatog", "hplc", "uhplc", "gc-ms", "elution")):
        topics.append("chromatography")
    if any(k in low for k in ("dft", "pyscf", "psi4", "xtb", "cp2k", "vasp", "orca", "gaussian", "gpaw", "siesta", "abinit", "nwchem", "quantum chem", "ab initio", "electronic structure", "coupled cluster", "libxc", "dftb", "qcelemental", "qcengine", "cclib")):
        topics.append("quantum-chemistry")
    if any(k in low for k in ("molecular dynamics", "gromacs", "lammps", "openmm", "amber", "namd", "charmm", "plumed", "mdanalysis", "mdtraj", "alchem", "free energy", "metadynamics", "force field", "packmol", "parmed", "openff", "hoomd")):
        topics.append("molecular-dynamics")
    if any(k in low for k in ("rdkit", "openbabel", "smiles", "inchi", "selfies", "cheminform", "chemoinform", "datamol", "molfeat", "mordred", "pubchem", "chembl", "molecule")):
        topics.append("cheminformatics")
    if any(k in low for k in ("docking", "vina", "autodock", "gnina", "qsar", "admet", "pharmacophore", "drug discovery", "virtual screening", "ligand")):
        topics.append("drug-discovery")
    if any(k in low for k in ("crystal", "cif", "pymatgen", "spglib", "gemmi", "phonopy", "calphad", "mof", "zeolite", "perovskite", "materials", "pyxtal", "ase", "aiida", "optimade")):
        topics.append("crystallography")
    if any(k in low for k in ("electrochem", "battery", "pybamm", "voltammetry", "impedance", "potentiostat", "cathode", "electrolyte", "fuel cell")):
        topics.append("electrochemistry")
    if any(k in low for k in ("catalys", "retrosynth", "reaction", "microkinetic")):
        topics.append("catalysis")
    if any(k in low for k in ("thermo", "cantera", "coolprop", "dwsim", "idaes", "equation of state", "saft", "combustion", "chemical engineering")):
        topics.append("chemical-thermodynamics")
    if any(k in low for k in ("mlip", "deepmd", "nequip", "chgnet", "mace-torch", "chemprop", "deepchem", "torchani", "schnet", "interatomic potential")):
        topics.append("machine-learning-potentials")
    if any(k in low for k in ("pymol", "avogadro", "jmol", "molstar", "3dmol", "nglview", "ovito", "visualiz", "chemdraw")):
        topics.append("molecular-visualization")
    if any(k in low for k in ("protein", "peptide", "biotite", "prody", "biopython", "cobra", "enzyme", "amino-acid")):
        topics.append("biochemistry")
    return topics


def is_clean_chemistry(
    name: str,
    desc: str,
    topics: list[str],
    require_strong: bool = True,
    force_allow: bool = False,
) -> bool:
    if force_allow:
        return True
    blob = f"{name} {desc} {' '.join(topics)}"
    chem_hits = STRONG_CHEM_RE.findall(blob)
    trap_hits = TRAP_RE.findall(blob)
    if trap_hits and len({h.lower() for h in chem_hits}) < 2:
        return False
    if require_strong and not chem_hits:
        return False
    low = blob.lower()
    if "polymer" in low and any(w in low for w in ("web component", "custom element", "shadow dom", "html element", "lit-html", "paper-", "iron-")):
        if len({h.lower() for h in chem_hits}) < 2:
            return False
    if "nmr" in low and any(w in low for w in ("crypto", "token", "wallet", "numeraire", "coin", "esb", "servicemix")):
        return False
    if "dft" in low and not chem_hits and any(w in low for w in ("fourier", "fft", "audio", "signal", "image", "codec", "dsp")):
        return False
    return True


def make_record(
    *,
    rec_id: str,
    full_name: str,
    platform: str,
    source: str,
    url: str,
    github_url: str = "",
    description: str = "",
    stars: int = 0,
    forks: int = 0,
    downloads: int = 0,
    language: str = "",
    license_str: str = "",
    topics: list[str] | None = None,
    homepage: str = "",
    release_tag: str = "",
    created_at: str = "",
    pushed_at: str = "",
    install_cmd: str = "",
    is_peer_reviewed: bool = False,
) -> dict[str, Any]:
    clean_topics: list[str] = []
    seen_t: set[str] = set()
    for t in (topics or []):
        ts = re.sub(r"\s+", "-", str(t).strip().lower())
        if ts and len(ts) <= 48 and ts not in seen_t:
            seen_t.add(ts)
            clean_topics.append(ts)
            if len(clean_topics) >= 12:
                break

    clean_install_cmd = sanitize_install_cmd(install_cmd)
    return {
        "id": rec_id.strip(),
        "full_name": full_name.strip(),
        "platform": platform.strip(),
        "source": source.strip(),
        "url": url.strip(),
        "github_url": github_url.strip(),
        "description": clean_text(description, 420),
        "stars": max(0, int(stars or 0)),
        "forks": max(0, int(forks or 0)),
        "downloads": max(0, int(downloads or 0)),
        "language": canon_language(language, platform=platform, url=url, topics=clean_topics, install_cmd=clean_install_cmd),
        "license": normalize_license(license_str),
        "topics": clean_topics,
        "homepage": normalize_homepage(homepage)[:300],
        "release_tag": (release_tag or "").strip()[:48],
        "created_at": to_ymd(created_at),
        "pushed_at": to_ymd(pushed_at),
        "install_cmd": clean_install_cmd,
        "is_peer_reviewed": bool(is_peer_reviewed),
    }


def http_get(
    url: str,
    timeout: int = 15,
    retries: int = 1,
    extra_headers: dict[str, str] | None = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    allow_http: bool = False,
    allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
) -> bytes:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, text/html, */*"}
    if extra_headers:
        headers.update(extra_headers)
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with safe_urlopen(
                req,
                timeout=timeout,
                ssl_context=SSL_CTX,
                allow_http=allow_http,
                allowed_hosts=allowed_hosts,
            ) as resp:
                return read_response_bytes(resp, max_bytes=max_bytes)
        except (UnsafeURLError, ResponseTooLargeError):
            raise
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404, 410, 429):
                raise
            last_err = e
        except Exception as e:
            last_err = e
        if attempt < retries:
            time.sleep(0.7 * (attempt + 1))
    assert last_err is not None
    raise last_err


def http_get_json(
    url: str,
    timeout: int = 15,
    retries: int = 1,
    extra_headers: dict[str, str] | None = None,
) -> Any:
    raw = http_get(url, timeout=timeout, retries=retries, extra_headers=extra_headers)
    return json.loads(raw.decode("utf-8", errors="replace"))


# ---------------------------------------------------------------------------
# 1. GitLab.com API v4
# ---------------------------------------------------------------------------


def _gitlab_project_to_record(
    proj: dict[str, Any],
    prefix: str = "gitlab",
    force_allow: bool = False,
    require_strong: bool = True,
) -> dict[str, Any] | None:
    if not isinstance(proj, dict):
        return None
    if proj.get("forked_from_project"):
        return None
    path = (proj.get("path_with_namespace") or "").strip()
    web_url = (proj.get("web_url") or "").strip()
    if not path or not web_url:
        return None
    desc = clean_text(proj.get("description") or "")
    stars = int(proj.get("star_count") or 0)
    forks = int(proj.get("forks_count") or 0)
    topics = list(proj.get("topics") or proj.get("tag_list") or [])

    if not force_allow and stars == 0 and len(desc) < 15:
        return None

    if not is_clean_chemistry(path, desc, topics, require_strong=require_strong, force_allow=force_allow):
        return None

    lic = ""
    lic_obj = proj.get("license")
    if isinstance(lic_obj, dict):
        lic = lic_obj.get("key") or lic_obj.get("nickname") or lic_obj.get("name") or ""
    elif isinstance(lic_obj, str):
        lic = lic_obj

    gh_url = ""
    if not force_allow and re.search(r"\b(?:mirror|fork)\s+of\b", desc, re.IGNORECASE):
        gh_url = extract_github_url(desc)

    lang = infer_language(f"{path} {desc} {' '.join(topics)}")
    rec_id = f"{prefix}:{path}"
    enriched_topics = topics + infer_chem_topics(path, desc) + ["gitlab"]
    return make_record(
        rec_id=rec_id,
        full_name=rec_id,
        platform="gitlab",
        source="gitlab",
        url=web_url,
        github_url=gh_url,
        description=desc,
        stars=stars,
        forks=forks,
        downloads=0,
        language=lang,
        license_str=lic,
        topics=enriched_topics,
        homepage=web_url,
        release_tag="",
        created_at=proj.get("created_at") or "",
        pushed_at=proj.get("last_activity_at") or "",
        install_cmd=f"git clone {web_url}.git",
        is_peer_reviewed=False,
    )


def crawl_gitlab_com(mode: str) -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    token = os.environ.get("GITLAB_TOKEN", "").strip()
    extra_hdrs = {"PRIVATE-TOKEN": token} if token else None
    sleep_s = 0.2 if token else 0.75
    rate_limited = False

    def gl_get(url: str) -> Any:
        nonlocal rate_limited
        if rate_limited:
            return None
        try:
            return http_get_json(url, timeout=14, retries=0, extra_headers=extra_hdrs)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                ra = e.headers.get("Retry-After", "") if e.headers else ""
                try:
                    ra_sec = int(ra)
                except ValueError:
                    ra_sec = 999
                if ra_sec <= 8:
                    time.sleep(ra_sec + 1)
                    try:
                        return http_get_json(url, timeout=14, retries=0, extra_headers=extra_hdrs)
                    except Exception:
                        rate_limited = True
                        return None
                print(f"  [gitlab.com] HTTP 429 (Retry-After={ra}s), skipping remaining gitlab.com requests gracefully.")
                rate_limited = True
                return None
            if e.code == 404:
                return None
            raise

    topics_full = [
        "chemistry", "cheminformatics", "computational-chemistry", "quantum-chemistry",
        "molecular-dynamics", "spectroscopy", "nmr", "mass-spectrometry",
        "materials-science", "crystallography", "electrochemistry", "catalysis",
        "chemical-engineering", "dft", "pymatgen", "gromacs", "biochemistry",
        "thermodynamics", "drug-discovery", "polymer",
    ]
    topics = topics_full if mode == "full" else topics_full[:10]

    for topic in topics:
        if rate_limited:
            break
        require_strong = topic not in STRICT_GITLAB_TOPICS
        url = (
            f"https://gitlab.com/api/v4/projects?topic={urllib.parse.quote(topic)}"
            f"&per_page=100&order_by=star_count&sort=desc"
        )
        try:
            items = gl_get(url)
            if isinstance(items, list):
                for proj in items:
                    rec = _gitlab_project_to_record(proj, prefix="gitlab", require_strong=require_strong)
                    if rec:
                        records.setdefault(rec["id"].lower(), rec)
        except Exception as e:
            print(f"  [gitlab.com] topic={topic} err: {e}")
        time.sleep(sleep_s)

    searches_full = [
        "chemistry", "cheminformatics", "quantum chemistry", "molecular dynamics",
        "spectroscopy", "crystallography", "electrochemistry", "mass spectrometry",
        "nmr", "catalysis", "computational chemistry", "materials science",
    ]
    searches = searches_full if mode == "full" else searches_full[:5]
    for q in searches:
        if rate_limited:
            break
        url = (
            f"https://gitlab.com/api/v4/projects?search={urllib.parse.quote(q)}"
            f"&per_page=100&order_by=star_count&sort=desc"
        )
        try:
            items = gl_get(url)
            if isinstance(items, list):
                for proj in items:
                    rec = _gitlab_project_to_record(proj, prefix="gitlab", require_strong=True)
                    if rec:
                        records.setdefault(rec["id"].lower(), rec)
        except Exception as e:
            print(f"  [gitlab.com] search={q} err: {e}")
        time.sleep(sleep_s)

    landmarks = [
        "ase/ase", "gpaw/gpaw", "gromacs/gromacs", "Molcas/OpenMolcas",
        "octopus-code/octopus", "siesta-project/siesta", "QEF/q-e",
        "l_sim/bigdft-suite", "dalton/dalton", "dirac/dirac",
        "nomad-lab/nomad-FAIR", "exciting/exciting", "elk-code/elk",
        "mrchemsoft/mrchem", "psi4/psi4", "cp2k/cp2k",
        "libxc/libxc", "eT-program/eT", "columbus-program-system/columbus",
        "materials-modeling/icet", "materials-modeling/hiphive",
        "materials-modeling/dynasor",
    ]
    for path in landmarks:
        if rate_limited:
            break
        if f"gitlab:{path}".lower() in records:
            continue
        try:
            enc = urllib.parse.quote(path, safe="")
            proj = gl_get(f"https://gitlab.com/api/v4/projects/{enc}?license=true")
            if isinstance(proj, dict):
                rec = _gitlab_project_to_record(proj, prefix="gitlab", force_allow=True, require_strong=False)
                if rec:
                    records[rec["id"].lower()] = rec
        except Exception:
            pass
        time.sleep(sleep_s)

    return list(records.values())


# ---------------------------------------------------------------------------
# 2. Institutional GitLabs (MPCDF, FZ Juelich, INRIA, ESRF, DESY, GWDG, KIT, Helmholtz, HZDR)
# ---------------------------------------------------------------------------


def _crawl_single_inst_gitlab(
    prefix: str,
    base_url: str,
    queries: list[str],
    landmarks: list[str],
) -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    for path in landmarks:
        try:
            enc = urllib.parse.quote(path, safe="")
            proj = http_get_json(f"{base_url}/api/v4/projects/{enc}", timeout=12, retries=0)
            rec = _gitlab_project_to_record(proj, prefix=prefix, force_allow=True, require_strong=False)
            if rec:
                records[rec["id"].lower()] = rec
        except Exception:
            pass
        time.sleep(0.08)

    for q in queries:
        url = f"{base_url}/api/v4/projects?search={urllib.parse.quote(q)}&license=true&per_page=50"
        try:
            items = http_get_json(url, timeout=12, retries=0)
            if isinstance(items, list):
                for proj in items:
                    rec = _gitlab_project_to_record(proj, prefix=prefix, require_strong=True)
                    if rec:
                        records.setdefault(rec["id"].lower(), rec)
        except Exception:
            pass
        time.sleep(0.1)
    return list(records.values())


def crawl_institutional_gitlabs(mode: str) -> list[dict[str, Any]]:
    instances = [
        (
            "gitlab-mpcdf",
            "https://gitlab.mpcdf.mpg.de",
            ["chemistry", "molecular", "dft", "quantum", "spectroscopy", "crystal", "materials", "nomad", "aims", "vasp", "ase", "gromacs", "lammps", "nmr", "polymer", "catalyst", "battery"],
            ["nomad-lab/nomad-FAIR"],
        ),
        (
            "gitlab-fzj",
            "https://jugit.fz-juelich.de",
            ["chemistry", "quantum", "materials", "dft", "molecular", "electro", "battery", "catalyst", "spectroscopy", "crystal", "polymer", "gromacs", "lammps"],
            [],
        ),
        (
            "gitlab-inria",
            "https://gitlab.inria.fr",
            ["chemistry", "molecular", "biochemistry", "protein", "ligand", "crystal", "quantum", "polymer", "thermodynamics", "spectroscopy"],
            [],
        ),
        (
            "gitlab-esrf",
            "https://gitlab.esrf.fr",
            ["spectroscopy", "diffraction", "xrd", "xas", "crystal", "synchrotron", "xrf", "saxs", "chemistry", "raman"],
            [],
        ),
        (
            "gitlab-desy",
            "https://gitlab.desy.de",
            ["crystal", "diffraction", "spectroscopy", "xrd", "xas", "saxs", "molecular", "chemistry"],
            [],
        ),
        (
            "gitlab-gwdg",
            "https://gitlab.gwdg.de",
            ["chemistry", "molecular", "quantum", "dft", "spectroscopy", "nmr", "crystal", "gromacs", "biochemistry"],
            [],
        ),
        (
            "gitlab-kit",
            "https://gitlab.kit.edu",
            ["chemistry", "materials", "molecular", "dft", "battery", "catalyst", "spectroscopy", "polymer"],
            [],
        ),
        (
            "gitlab-helmholtz",
            "https://codebase.helmholtz.cloud",
            ["molecular", "chemistry", "spectroscopy", "crystal", "materials", "dft", "battery", "catalyst", "xrd", "saxs", "polymer"],
            [],
        ),
        (
            "gitlab-hzdr",
            "https://gitlab.hzdr.de",
            ["molecular", "chemistry", "spectroscopy", "materials", "crystal", "quantum", "dft", "electrochemistry"],
            [],
        ),
        (
            "gitlab-cern",
            "https://gitlab.cern.ch",
            ["chemistry", "molecular", "geant4-chemistry", "spectroscopy", "crystal", "materials"],
            [],
        ),
        (
            "gitlab-ethz",
            "https://gitlab.ethz.ch",
            ["chemistry", "molecular", "quantum", "dft", "spectroscopy", "nmr", "catalysis", "crystal"],
            [],
        ),
        (
            "gitlab-in2p3",
            "https://gitlab.in2p3.fr",
            ["chemistry", "molecular", "spectroscopy", "crystal", "quantum", "materials"],
            [],
        ),
        (
            "framagit",
            "https://framagit.org",
            ["chemistry", "chimie", "molecule", "spectroscopy", "nmr", "periodic-table", "quantum"],
            [],
        ),
    ]

    records: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(instances)) as pool:
        futs = []
        for prefix, base_url, queries, landmarks in instances:
            q_list = queries if mode == "full" else queries[:4]
            futs.append(pool.submit(_crawl_single_inst_gitlab, prefix, base_url, q_list, landmarks))
        for fut in concurrent.futures.as_completed(futs):
            try:
                for rec in fut.result():
                    records.setdefault(rec["id"].lower(), rec)
            except Exception:
                pass

    return list(records.values())


# ---------------------------------------------------------------------------
# 3. SourceForge
# ---------------------------------------------------------------------------


def crawl_sourceforge(mode: str) -> list[dict[str, Any]]:
    curated_classics = [
        "jmol", "avogadro", "gabedit", "openbabel", "cdk", "chemtool",
        "bkchem", "xdrawchem", "fityk", "qtiplot", "molden", "wxmacmolplt",
        "gamess", "gchempaint", "cclib", "pymol", "apbs", "pdb2pqr",
        "elk", "scidavis", "mpqc",
    ]
    verified_chem_slugs = {
        "jmol", "avogadro", "gabedit", "openbabel", "cdk", "xdrawchem",
        "fityk", "cclib", "pymol", "apbs", "pdb2pqr", "elk", "scidavis", "mpqc",
    }
    slugs: list[str] = list(curated_classics)
    seen_slugs: set[str] = set(curated_classics)

    dir_queries = (
        [
            "chemistry", "molecular", "spectroscopy", "crystallography",
            "cheminformatics", "quantum chemistry", "nmr", "thermodynamics",
            "periodic table", "mass spectrometry", "electrochemistry",
            "biochemistry", "docking", "catalysis", "chromatography",
            "molecular dynamics", "raman", "xrd",
        ]
        if mode == "full"
        else ["chemistry", "molecular", "spectroscopy"]
    )

    for q in dir_queries:
        pages = [1, 2] if (mode == "full" and q in {"chemistry", "molecular", "spectroscopy", "crystallography", "mass spectrometry"}) else [1]
        for page in pages:
            url = f"https://sourceforge.net/directory/?q={urllib.parse.quote(q)}&page={page}"
            try:
                raw = http_get(url, timeout=14, retries=0).decode("utf-8", errors="replace")
                found = re.findall(r'href="/projects/([a-z0-9][a-z0-9_-]{1,48})/"', raw, re.IGNORECASE)
                for slug in found:
                    s = slug.lower()
                    if s in {"files", "lists", "support", "reviews", "search", "directory", "create"}:
                        continue
                    if s not in seen_slugs:
                        seen_slugs.add(s)
                        slugs.append(s)
            except Exception:
                pass
            time.sleep(0.12)

    max_hydrate = 320 if mode == "full" else 55

    def hydrate_one(slug: str) -> dict[str, Any] | None:
        try:
            data = http_get_json(f"https://sourceforge.net/rest/p/{urllib.parse.quote(slug)}", timeout=9, retries=0)
            if not isinstance(data, dict) or data.get("private"):
                return None
            name = (data.get("name") or slug).strip()
            summary = clean_text(data.get("summary") or "", 220)
            short_desc = clean_text(data.get("short_description") or "", 360)
            desc = summary if len(summary) >= 30 else (short_desc or summary)
            if summary and short_desc and summary.lower() not in short_desc.lower() and len(summary) < 100:
                desc = clean_text(f"{summary} — {short_desc}", 380)

            cats = data.get("categories") or {}
            lang = ""
            if isinstance(cats.get("language"), list) and cats["language"]:
                lang = str(cats["language"][0].get("fullname") or "")
            lic = ""
            if isinstance(cats.get("license"), list) and cats["license"]:
                lic = str(cats["license"][0].get("fullname") or "")
            topics = []
            if isinstance(cats.get("topic"), list):
                for t in cats["topic"]:
                    sn = (t.get("shortname") or "").strip()
                    if sn:
                        topics.append(sn)
            topics.append("sourceforge")

            force_allow = slug in verified_chem_slugs
            if not is_clean_chemistry(f"{slug} {name}", desc, topics, require_strong=True, force_allow=force_allow):
                return None

            moved_to = data.get("moved_to_url") or ""
            ext_home = data.get("external_homepage") or ""
            gh_url = ""
            if slug not in {"jmol", "gabedit", "xdrawchem", "elk", "mpqc", "scidavis"} and moved_to:
                gh_url = extract_github_url(moved_to)

            proj_url = f"https://sourceforge.net/projects/{slug}/"
            return make_record(
                rec_id=f"sf:{slug}",
                full_name=f"sf:{slug}",
                platform="sourceforge",
                source="sourceforge",
                url=proj_url,
                github_url=gh_url,
                description=desc or f"{name} chemistry software hosted on SourceForge.",
                stars=0,
                forks=0,
                downloads=0,
                language=lang or infer_language(desc),
                license_str=lic,
                topics=topics + infer_chem_topics(name, desc),
                homepage=ext_home or proj_url,
                release_tag="",
                created_at=data.get("creation_date") or "",
                pushed_at="",
                install_cmd=f"Download from {proj_url}",
                is_peer_reviewed=False,
            )
        except Exception:
            return None

    records: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for rec in pool.map(hydrate_one, slugs[:max_hydrate]):
            if rec:
                records.append(rec)

    return records


# ---------------------------------------------------------------------------
# 4. Codeberg (polite 1 req / 1.5s, graceful skip on HTTP 429)
# ---------------------------------------------------------------------------


def crawl_codeberg(mode: str) -> list[dict[str, Any]]:
    queries = ["chemistry", "molecule", "nmr", "spectroscopy", "crystal"]
    if mode != "full":
        queries = queries[:2]
    records: dict[str, dict[str, Any]] = {}

    for idx, q in enumerate(queries):
        if idx > 0:
            time.sleep(1.5)
        url = f"https://codeberg.org/api/v1/repos/search?q={urllib.parse.quote(q)}&limit=50"
        try:
            payload = http_get_json(url, timeout=15, retries=2)
            items = payload.get("data") if isinstance(payload, dict) else []
            if not isinstance(items, list):
                continue
            for repo in items:
                if not isinstance(repo, dict) or repo.get("fork"):
                    continue
                fn = (repo.get("full_name") or "").strip()
                html_url = (repo.get("html_url") or "").strip()
                desc = clean_text(repo.get("description") or "")
                stars = int(repo.get("stars_count") or 0)
                forks = int(repo.get("forks_count") or 0)
                lang = (repo.get("language") or "").strip()
                if not fn or not html_url or (stars == 0 and len(desc) < 15):
                    continue
                if not is_clean_chemistry(fn, desc, [q], require_strong=True):
                    continue
                rec = make_record(
                    rec_id=f"codeberg:{fn}",
                    full_name=f"codeberg:{fn}",
                    platform="gitlab",
                    source="gitlab",
                    url=html_url,
                    github_url="",
                    description=desc,
                    stars=stars,
                    forks=forks,
                    downloads=0,
                    language=lang or infer_language(desc),
                    license_str="",
                    topics=["codeberg", q] + infer_chem_topics(fn, desc),
                    homepage=repo.get("website") or html_url,
                    release_tag="",
                    created_at=repo.get("created_at") or "",
                    pushed_at=repo.get("updated_at") or "",
                    install_cmd=f"git clone {html_url}.git",
                    is_peer_reviewed=False,
                )
                records[rec["id"].lower()] = rec
        except urllib.error.HTTPError as e:
            if e.code in (429, 403):
                ra = e.headers.get("Retry-After", "") if e.headers else ""
                try:
                    wait_s = min(20.0, max(3.0, float(ra)))
                except ValueError:
                    wait_s = 5.0
                print(f"  [codeberg] HTTP {e.code} on q={q}; waiting {wait_s:.0f}s and moving to the next query.")
                time.sleep(wait_s)
                continue
        except Exception as e:
            print(f"  [codeberg] q={q} err: {e}")

    return list(records.values())


# ---------------------------------------------------------------------------
# 5. Anaconda / Conda-Forge & Bioconda
# ---------------------------------------------------------------------------


def crawl_anaconda(mode: str) -> list[dict[str, Any]]:
    queries_full = [
        # Required 43 queries from brief
        "chem", "rdkit", "mol", "nmr", "spec", "mass", "xrd", "crystal",
        "quantum", "dft", "pyscf", "psi4", "xtb", "openmm", "lammps",
        "gromacs", "pymatgen", "ase", "cantera", "thermo", "battery",
        "pybamm", "electro", "catalys", "dock", "smiles", "inchi", "mzml",
        "chromat", "raman", "ftir", "calphad", "mof", "mace", "deepmd",
        "phonopy", "gemmi", "openbabel", "chemprop", "deepchem", "coolprop",
        "dwsim", "idaes",
        # Targeted chemistry substrings to overcome Anaconda's 100-item alphabetical cap
        "chemb", "chemf", "chemi", "chemo", "chemp", "chemr", "chems", "pychem",
        "bioch", "geoch", "photoc", "spectr", "diffract", "atom", "vasp",
        "orca", "gauss", "amber", "charmm", "namd", "cp2k", "nwchem", "siesta",
        "gpaw", "abinit", "qchem", "qcel", "qceng", "plumed", "mdanalysis",
        "mdtraj", "parmed", "openff", "alchem", "vina", "autodock", "ligand",
        "qsar", "admet", "retro", "rxn", "drug", "pharmac", "peptide", "pdb",
        "cif", "spglib", "matmin", "atomate", "aiida", "optimade", "zeo",
        "porous", "polym", "lipid", "metabol", "proteom", "mzxml", "msms",
        "massspec", "openms", "pyteom", "lcms", "gcms", "hplc", "dosy", "epr",
        "xps", "xas", "xafs", "saxs", "sans", "jcamp", "voltam", "imped",
        "potentiost", "fuelcell", "lithium", "cathode", "electrolyt", "saft",
        "combust", "opentron", "pylab", "chemdraw", "mendeleev", "stoich",
        "pyiron", "dftb", "packmol", "biotite", "prody", "matchms", "cclib",
        "mol2", "molf", "molg", "molp", "mols", "molv", "pymol", "avogadro",
        "fityk", "larch", "pyfai", "diffpy", "feos", "ovito", "hoomd",
        "nequip", "chgnet", "matgl", "schnet", "torchani", "datamol",
    ]
    queries = queries_full if mode == "full" else queries_full[:28]

    def fetch_one_query(q: str) -> list[dict[str, Any]]:
        url = f"https://api.anaconda.org/search?name={urllib.parse.quote(q)}"
        try:
            items = http_get_json(url, timeout=14, retries=1)
            return items if isinstance(items, list) else []
        except Exception:
            return []

    selected: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for items in pool.map(fetch_one_query, queries):
            for pkg in items:
                if not isinstance(pkg, dict) or not pkg.get("public", True):
                    continue
                owner = (pkg.get("owner") or "").strip().lower()
                if owner not in ("conda-forge", "bioconda"):
                    continue
                name = (pkg.get("name") or "").strip()
                if not name:
                    continue
                low_name = name.lower()

                if low_name in selected and selected[low_name]["owner"] == "conda-forge" and owner != "conda-forge":
                    continue

                is_known = low_name in CONDA_KNOWN_CHEM_PACKAGES
                if not is_known and CONDA_BLOCKED_NAME_RE.search(low_name):
                    continue

                summary = clean_text(pkg.get("summary") or "", 320)
                desc_full = clean_text(pkg.get("description") or "", 360)
                desc = summary if len(summary) >= 15 else (desc_full or summary)
                home = (pkg.get("home") or "").strip()
                dev_url = (pkg.get("dev_url") or "").strip()
                src_git = (pkg.get("source_git_url") or "").strip()
                doc_url = (pkg.get("doc_url") or "").strip()

                # Always reject hard traps (e.g. bioconda/mace ChIP-exo or cosmology)
                if TRAP_RE.search(f"{name} {desc}"):
                    continue

                if not is_known:
                    check_text = f"{name} {desc} {home} {dev_url}"
                    if not is_clean_chemistry(name, check_text, [owner], require_strong=True):
                        continue
                    if not desc and not STRONG_CHEM_RE.search(name):
                        continue

                selected[low_name] = {
                    "owner": owner,
                    "name": name,
                    "desc": desc,
                    "home": home,
                    "dev_url": dev_url,
                    "src_git": src_git,
                    "doc_url": doc_url,
                    "pkg": pkg,
                }

    records: list[dict[str, Any]] = []
    for low_name, item in selected.items():
        pkg = item["pkg"]
        owner = item["owner"]
        name = item["name"]
        versions = pkg.get("versions") or []
        release_tag = str(versions[-1]) if (isinstance(versions, list) and versions) else str(pkg.get("latest_version") or "")
        builds = pkg.get("builds") or []
        builds_str = " ".join(str(b) for b in builds[:10]) if isinstance(builds, list) else ""

        if low_name.startswith("r-"):
            lang = "R"
        elif re.search(r"\bpy\d|\bpy_", builds_str):
            lang = "Python"
        else:
            lang = infer_language(f"{name} {item['desc']}", default="Python")

        gh_url = extract_github_url(item["dev_url"], item["src_git"], item["home"], item["doc_url"])
        html_url = (pkg.get("html_url") or f"https://anaconda.org/{owner}/{name}").replace("http://", "https://")
        ndownloads = int(pkg.get("ndownloads") or 0)
        topics = infer_chem_topics(name, item["desc"]) + [owner, "conda"]
        records.append(
            make_record(
                rec_id=f"conda:{owner}/{name}",
                full_name=f"{owner}:{name}",
                platform="conda-pypi",
                source="conda",
                url=html_url,
                github_url=gh_url,
                description=item["desc"] or f"{name} scientific chemistry package distributed via {owner}.",
                stars=0,
                forks=0,
                downloads=ndownloads,
                language=lang,
                license_str=str(pkg.get("license") or ""),
                topics=topics,
                homepage=item["home"] or item["doc_url"] or html_url,
                release_tag=release_tag,
                created_at="",
                pushed_at="",
                install_cmd=f"conda install -c {owner} {name}",
                is_peer_reviewed=False,
            )
        )

    return records


# ---------------------------------------------------------------------------
# 6. CRAN (ChemPhys Task View + full CRAN chemistry index via crandb)
# ---------------------------------------------------------------------------


def crawl_cran(mode: str) -> list[dict[str, Any]]:
    pkg_names: list[str] = []
    seen: set[str] = set()
    curated_set: set[str] = set()

    def add_pkg(p: str, is_curated: bool = False) -> None:
        p = p.strip()
        if p and p not in seen and re.match(r"^[A-Za-z][A-Za-z0-9._]*$", p):
            seen.add(p)
            pkg_names.append(p)
            if is_curated:
                curated_set.add(p.lower())

    curated_r = [
        "ChemoSpec", "ChemoSpec2D", "ChemoSpecUtils", "hyperSpec", "PepsNMR",
        "rnmr1d", "mdatools", "prospectr", "pls", "rxylib", "rcdk", "rcdklibs",
        "webchem", "WebChem", "OrgMassSpecR", "enviPat", "Rdisop", "MALDIquant",
        "MALDIquantForeign", "MetaboAnalystR", "CHNOSZ", "AquaEnv", "marelac",
        "PeriodicTable", "RxnSim", "fingerprint", "r3dmol", "bio3d", "Rpdb",
        "readJDX", "baseline", "ptw", "speaq", "MassSpecWavelet", "chemometrics",
        "chemCal", "envalysis", "titrationCurves", "seacarb", "OpenSpecy", "ir",
        "chemodiv", "cry", "photobiology", "photobiologyWavebands", "spectrolab",
        "hsdar", "pavo", "RamanMP", "AlpsNMR", "ASICS",
    ]
    for p in curated_r:
        add_pkg(p, is_curated=True)

    try:
        html_text = http_get("https://cran.r-project.org/web/views/ChemPhys.html", timeout=15).decode("utf-8", errors="replace")
        for m in re.finditer(r'href="\.\./packages/([A-Za-z][A-Za-z0-9._]*)/index\.html"', html_text):
            add_pkg(m.group(1), is_curated=True)
        for m in re.finditer(r"CRAN\.R-project\.org/package=([A-Za-z][A-Za-z0-9._]*)", html_text, re.IGNORECASE):
            add_pkg(m.group(1), is_curated=True)
    except Exception as e:
        print(f"  [cran] ChemPhys Task View fetch err: {e}")

    if mode == "full":
        cran_chem_title_re = re.compile(
            r"\b("
            r"chem\w*|molecul\w*|spectroscop\w*|spectrometr\w*|mass\s+spectr\w*|"
            r"nmr|raman|ftir|infrared|chromatograph\w*|hplc|lc-ms|gc-ms|maldi|"
            r"crystallograph\w*|xrd|diffract\w*|rietveld|electrochem\w*|voltammetr\w*|"
            r"thermodynamic\w*|stoichiometr\w*|isotop\w*|metabolom\w*|proteom\w*|lipidom\w*|"
            r"smiles|inchi|qsar|admet|docking|pharmacokinetic\w*|toxicolog\w*|ecotoxicolog\w*|"
            r"periodic\s+table|titration|pka|solubility|enzym\w*|catalys\w*|kinetics|"
            r"polymer\w*|mineralog\w*|geochem\w*|water\s+chemistry|soil\s+chemistry|"
            r"jcamp|mzml|hyperspectral|chemometric\w*|photobiolog\w*|fluorescence\s+spectr\w*"
            r")\b",
            re.IGNORECASE,
        )
        try:
            idx_html = http_get(
                "https://cran.r-project.org/web/packages/available_packages_by_name.html",
                timeout=20,
            ).decode("utf-8", errors="replace")
            row_re = re.compile(
                r'href="\.\./\.\./web/packages/([A-Za-z][A-Za-z0-9._]*)/index\.html"[^>]*>'
                r'(?:<span[^>]*>)?[^<]+(?:</span>)?</a></td><td>([^<]+)</td>'
            )
            for m in row_re.finditer(idx_html):
                pname = m.group(1)
                ptitle = html.unescape(m.group(2))
                if cran_chem_title_re.search(ptitle) and not TRAP_RE.search(f"{pname} {ptitle}"):
                    add_pkg(pname, is_curated=False)
        except Exception as e:
            print(f"  [cran] available_packages_by_name fetch err: {e}")

    records: list[dict[str, Any]] = []
    seen_out: set[str] = set()
    chunk_size = 50

    for i in range(0, len(pkg_names), chunk_size):
        chunk = pkg_names[i : i + chunk_size]
        keys_param = urllib.parse.quote(json.dumps(chunk), safe="")
        data: dict[str, Any] = {}
        try:
            data = http_get_json(f"https://crandb.r-pkg.org/-/latest?keys={keys_param}", timeout=18)
        except Exception:
            try:
                data = http_get_json(f"https://crandb.r-pkg.org/-/desc?keys={keys_param}", timeout=15)
            except Exception as e2:
                print(f"  [cran] crandb chunk {i} err: {e2}")
                continue

        if not isinstance(data, dict):
            continue

        for pkg_name, meta in data.items():
            if not isinstance(meta, dict):
                continue
            low_p = pkg_name.lower()
            if low_p in seen_out:
                continue
            seen_out.add(low_p)

            title = clean_text(meta.get("Title") or meta.get("title") or "", 180)
            desc_body = clean_text(meta.get("Description") or "", 320)
            desc = f"{title}: {desc_body}" if (title and desc_body and title.lower() not in desc_body.lower()) else (desc_body or title)
            desc = clean_text(desc, 400)

            if TRAP_RE.search(f"{pkg_name} {desc}"):
                continue
            if low_p not in curated_set:
                if not is_clean_chemistry(pkg_name, desc, ["cran"], require_strong=True):
                    continue

            version = str(meta.get("Version") or meta.get("version") or "").strip()
            lic = str(meta.get("License") or "").strip()
            url_field = str(meta.get("URL") or "").strip()
            pub_date = str(meta.get("Date/Publication") or meta.get("date") or meta.get("Date") or "").strip()

            cran_url = f"https://cran.r-project.org/package={pkg_name}"
            first_home = ""
            if url_field:
                for tok in re.split(r"[\s,]+", url_field):
                    if tok.startswith("http"):
                        first_home = tok.rstrip(",;")
                        break

            gh_url = ""
            if pkg_name not in {"ChemoSpec", "ChemoSpec2D", "hyperSpec", "PepsNMR", "rnmr1d", "mdatools", "prospectr", "rxylib", "rcdk", "webchem", "OrgMassSpecR", "enviPat", "MALDIquant", "CHNOSZ"}:
                gh_url = extract_github_url(url_field)

            topics = infer_chem_topics(pkg_name, desc) + ["cran", "r-package", "chemphys"]
            records.append(
                make_record(
                    rec_id=f"cran:{pkg_name}",
                    full_name=f"CRAN:{pkg_name}",
                    platform="cran-bioc",
                    source="cran",
                    url=cran_url,
                    github_url=gh_url,
                    description=desc,
                    stars=0,
                    forks=0,
                    downloads=0,
                    language="R",
                    license_str=lic,
                    topics=topics,
                    homepage=first_home or cran_url,
                    release_tag=version,
                    created_at="",
                    pushed_at=pub_date,
                    install_cmd=f'install.packages("{pkg_name}")',
                    is_peer_reviewed=False,
                )
            )
        time.sleep(0.08)

    return records


# ---------------------------------------------------------------------------
# 7. Bioconductor (bioc + workflows + experiment VIEWS)
# ---------------------------------------------------------------------------


def _parse_dcf_stanzas(text: str) -> list[dict[str, str]]:
    stanzas: list[dict[str, str]] = []
    cur: dict[str, str] = {}
    last_key: str | None = None
    for line in text.splitlines():
        if not line.strip():
            if cur:
                stanzas.append(cur)
                cur = {}
                last_key = None
            continue
        if line[0] in (" ", "\t") and last_key:
            cur[last_key] = cur[last_key] + " " + line.strip()
        elif ":" in line:
            k, v = line.split(":", 1)
            last_key = k.strip()
            cur[last_key] = v.strip()
    if cur:
        stanzas.append(cur)
    return stanzas


def crawl_bioconductor(mode: str) -> list[dict[str, Any]]:
    views_sources = [
        ("bioc", "https://bioconductor.org/packages/release/bioc/VIEWS", "https://bioconductor.org/packages/release/bioc/html/{pkg}.html"),
    ]
    if mode == "full":
        views_sources.extend([
            ("workflows", "https://bioconductor.org/packages/release/workflows/VIEWS", "https://bioconductor.org/packages/release/workflows/html/{pkg}.html"),
            ("data/experiment", "https://bioconductor.org/packages/release/data/experiment/VIEWS", "https://bioconductor.org/packages/release/data/experiment/html/{pkg}.html"),
        ])

    target_views = {
        "massspectrometry", "metabolomics", "proteomics", "cheminformatics",
        "lipidomics", "nmr", "spectroscopy", "chemistry", "smallmolecule",
        "metabolite", "chemicalbiology", "structuralbiology", "compound",
    }
    target_pkgs = {
        "xcms", "spectra", "msnbase", "chemminer", "chemmineob", "metabocoreutils",
        "compounddb", "msbackendmgf", "msbackendmsp", "msbackendrawfilereader",
        "msbackendmassbank", "msbackendsql", "mscoreutils", "msexperiment",
        "msfeatures", "qfeatures", "psm", "fmcsr", "eir", "mzr", "mzid", "camera",
        "ipo", "metaboannotation", "metabosignal", "rdisop", "rforproteomics",
        "dep", "msstats", "msstatsptm", "msstatstmt", "msstatslip", "proda",
        "lipidr", "rgoslin", "metab", "alpsnmr", "pepsnmr", "speaq", "asics",
        "rchemcpp", "biodb", "biodbchebi", "biodbkegg", "biodblipidmaps",
        "biodbpubchem", "biodbhmdb", "biodbmassbank", "massspecwavelet",
        "maldiquant", "metabom8", "rawrr", "msquality", "msmstests", "cleaver",
        "protgenerics", "biocchem", "chromatograms", "msdata", "msdial",
    }
    kw_re = re.compile(
        r"\b(mass\s+spectrom\w*|lc-ms|gc-ms|ms/ms|msms|mzml|mzxml|metabolom\w*|"
        r"proteom\w*|lipidom\w*|cheminformat\w*|nmr|spectroscop\w*|chromatograph\w*|"
        r"small\s+molecule\w*|smiles|inchi|chemical\s+compound\w*|compound\s+database|"
        r"glycomics|peptidomics|isotopolog\w*|molecular\s+formula)\b",
        re.IGNORECASE,
    )

    records: dict[str, dict[str, Any]] = {}
    for repo_kind, views_url, page_tpl in views_sources:
        try:
            raw = http_get(views_url, timeout=25).decode("utf-8", errors="replace")
        except Exception as e:
            print(f"  [bioconductor] {repo_kind} err: {e}")
            continue

        for st in _parse_dcf_stanzas(raw):
            pkg = (st.get("Package") or "").strip()
            if not pkg:
                continue
            low_pkg = pkg.lower()
            if low_pkg in records:
                continue
            views_raw = st.get("biocViews") or ""
            views = [v.strip() for v in views_raw.split(",") if v.strip()]
            views_low = {v.lower() for v in views}

            title = clean_text(st.get("Title") or "", 180)
            desc_body = clean_text(st.get("Description") or "", 320)
            desc = f"{title}: {desc_body}" if (title and desc_body and title.lower() not in desc_body.lower()) else (desc_body or title)
            desc = clean_text(desc, 400)

            matched = (
                low_pkg in target_pkgs
                or bool(views_low & target_views)
                or bool(kw_re.search(f"{pkg} {title} {desc_body}"))
            )
            if not matched:
                continue
            if not (low_pkg in target_pkgs or (views_low & target_views)):
                if TRAP_RE.search(desc):
                    continue

            bioc_url = page_tpl.format(pkg=pkg)
            url_field = st.get("URL") or ""
            first_home = ""
            for tok in re.split(r"[\s,]+", url_field):
                if tok.startswith("http"):
                    first_home = tok.rstrip(",;")
                    break

            gh_url = ""
            if low_pkg not in {"xcms", "spectra", "msnbase", "chemminer", "metabocoreutils", "compounddb", "qfeatures", "psm", "mzr", "camera", "fmcsr", "eir"}:
                gh_url = extract_github_url(url_field)

            topics = infer_chem_topics(pkg, desc) + ["bioconductor", "r-package"] + [v.lower() for v in views[:5]]
            pushed = to_ymd(st.get("git_last_commit_date") or "")

            records[low_pkg] = make_record(
                rec_id=f"bioc:{pkg}",
                full_name=f"Bioc:{pkg}",
                platform="cran-bioc",
                source="bioconductor",
                url=bioc_url,
                github_url=gh_url,
                description=desc,
                stars=0,
                forks=0,
                downloads=0,
                language="R",
                license_str=st.get("License") or "",
                topics=topics,
                homepage=first_home or bioc_url,
                release_tag=(st.get("Version") or "").strip(),
                created_at="",
                pushed_at=pushed,
                install_cmd=f'BiocManager::install("{pkg}")',
                is_peer_reviewed=False,
            )

    return list(records.values())


# ---------------------------------------------------------------------------
# 8. Maven Central (repo1.maven.org chemistry groups + fast Solr search)
# ---------------------------------------------------------------------------


def _fetch_maven_metadata(group_path: str, artifact: str) -> tuple[str, str]:
    url = f"https://repo1.maven.org/maven2/{group_path}/{artifact}/maven-metadata.xml"
    try:
        xml_txt = http_get(url, timeout=5, retries=0).decode("utf-8", errors="replace")
        ver_m = re.search(r"<(?:release|latest)>([^<]+)</(?:release|latest)>", xml_txt)
        ver = ver_m.group(1).strip() if ver_m else ""
        upd_m = re.search(r"<lastUpdated>(\d{8})", xml_txt)
        pushed = f"{upd_m.group(1)[:4]}-{upd_m.group(1)[4:6]}-{upd_m.group(1)[6:8]}" if upd_m else ""
        return ver, pushed
    except Exception:
        return "", ""


def crawl_bitbucket(mode: str) -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    queries_full = [
        "chemistry", "cheminformatics", "nmr", "spectroscopy",
        "crystallography", "quantum chemistry", "molecular dynamics",
        "electrochemistry", "thermodynamics",
    ]
    queries = queries_full if mode == "full" else queries_full[:4]

    for q in queries:
        bb_expr = f'name ~ "{q}" OR description ~ "{q}"'
        url = (
            "https://api.bitbucket.org/2.0/repositories"
            f"?q={urllib.parse.quote(bb_expr)}&pagelen=50"
        )
        try:
            payload = http_get_json(url, timeout=14, retries=1)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                break
            continue
        except Exception:
            continue

        for repo in (payload or {}).get("values") or []:
            if not isinstance(repo, dict):
                continue
            full_name = (repo.get("full_name") or "").strip()
            desc = clean_text(repo.get("description") or "")
            lang = (repo.get("language") or "").strip()
            links = repo.get("links") or {}
            html_url = ((links.get("html") or {}).get("href") or "").strip()
            if not full_name or not html_url:
                continue
            if not is_clean_chemistry(full_name, desc, ["bitbucket", q], require_strong=True):
                continue
            rec_id = f"bitbucket:{full_name}"
            records[rec_id.lower()] = make_record(
                rec_id=rec_id,
                full_name=rec_id,
                platform="gitlab",
                source="gitlab",
                url=html_url,
                github_url=extract_github_url(desc),
                description=desc or f"Bitbucket chemistry repository {full_name}.",
                stars=0,
                forks=0,
                language=lang or infer_language(f"{full_name} {desc}"),
                license_str="",
                topics=["bitbucket", "chemistry"] + infer_chem_topics(full_name, desc),
                homepage=html_url,
                created_at=repo.get("created_on") or "",
                pushed_at=repo.get("updated_on") or "",
                install_cmd=f"git clone {html_url}.git",
                is_peer_reviewed=False,
            )
        time.sleep(0.25)

    return list(records.values())


def crawl_maven(mode: str) -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}

    # Part A: Official Maven Central CDN (repo1.maven.org) for canonical Java chemistry groups (~260 pure artifacts in ~3s!)
    groups = MAVEN_REPO1_GROUPS if mode == "full" else MAVEN_REPO1_GROUPS[:6]
    artifact_tasks: list[tuple[str, str, str, str, list[str]]] = []

    for group_id, base_desc, base_topics in groups:
        group_path = group_id.replace(".", "/")
        try:
            html_txt = http_get(f"https://repo1.maven.org/maven2/{group_path}/", timeout=8, retries=0).decode("utf-8", errors="replace")
            dirs = [d.rstrip("/") for d in re.findall(r'href="([A-Za-z0-9_.-]+/)"', html_txt) if not d.startswith("..")]
            for art in dirs:
                # Skip version directories like 1.2.2beta-r1 or parent/archetype noise
                if re.match(r"^\d+\.\d+", art):
                    continue
                ga = f"{group_id}:{art}"
                if MAVEN_BLOCKED_RE.search(ga):
                    continue
                if group_id == "com.actelion.research" and "chem" not in art.lower():
                    continue
                artifact_tasks.append((group_id, group_path, art, base_desc, base_topics))
        except Exception as e:
            print(f"  [maven-repo1] {group_id} err: {e}")

    def build_repo1_record(task: tuple[str, str, str, str, list[str]]) -> dict[str, Any]:
        group_id, group_path, art, base_desc, base_topics = task
        ver, pushed = _fetch_maven_metadata(group_path, art)
        ga = f"{group_id}:{art}"
        rec_id = f"maven:{ga}"
        maven_url = f"https://central.sonatype.com/artifact/{urllib.parse.quote(group_id)}/{urllib.parse.quote(art)}"
        coord = f"{ga}:{ver}" if ver else ga
        desc = f"{base_desc} — Maven Central artifact {ga}" + (f" (v{ver})." if ver else ".")
        return make_record(
            rec_id=rec_id,
            full_name=rec_id,
            platform="maven",
            source="maven",
            url=maven_url,
            github_url="",
            description=desc,
            stars=0,
            forks=0,
            downloads=0,
            language="Java",
            license_str=MAVEN_GROUP_LICENSES.get(group_id, ""),
            topics=base_topics + ["maven", "java"],
            homepage=maven_url,
            release_tag=ver,
            created_at="",
            pushed_at=pushed,
            install_cmd=f"implementation '{coord}'",
            is_peer_reviewed=False,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        for rec in pool.map(build_repo1_record, artifact_tasks):
            records[rec["id"].lower()] = rec

    # Part B: Quick Solr search for extra Java chemistry artifacts (strictly time-bounded so slow Solr never hangs)
    solr_queries = ["chemistry", "opsin", "smiles", "inchi", "openchrom", "chemclipse"] if mode == "full" else ["chemistry", "opsin"]
    strict_artifact_chem_re = re.compile(
        r"(?:cdk|opsin|inchi|smiles|biojava|chem|jmol|rdkit|indigo|openchrom|"
        r"chemclipse|msdk|mzml|pride|rcsb|cif|crystall|spectro|massspec|"
        r"chebi|pubchem|chembl|blueobelisk|xmlcml|actelion|openchemlib|sirius|beam)",
        re.IGNORECASE,
    )
    t_solr = time.monotonic()
    for q in solr_queries:
        if time.monotonic() - t_solr > 18.0:
            break
        url = f"https://search.maven.org/solrsearch/select?q={urllib.parse.quote(q)}&rows=50&wt=json"
        try:
            payload = http_get_json(url, timeout=6, retries=0)
            docs = (payload.get("response") or {}).get("docs") or []
            for doc in docs:
                g = (doc.get("g") or "").strip()
                a = (doc.get("a") or "").strip()
                ver = (doc.get("latestVersion") or "").strip()
                ts = doc.get("timestamp")
                if not g or not a:
                    continue
                ga = f"{g}:{a}"
                if MAVEN_BLOCKED_RE.search(ga):
                    continue
                is_trusted = any(g == tg or g.startswith(tg + ".") for tg in MAVEN_TRUSTED_GROUPS)
                if not is_trusted and not strict_artifact_chem_re.search(ga):
                    continue
                if a.lower() in {"nmr", "molecule", "cdk", "crystal"} and not any(
                    tok in g.lower() for tok in ("chem", "bio", "science", "mol", "nmr", "spec", "cryst")
                ):
                    continue
                rec_id = f"maven:{ga}"
                if rec_id.lower() in records:
                    continue
                maven_url = f"https://central.sonatype.com/artifact/{urllib.parse.quote(g)}/{urllib.parse.quote(a)}"
                coord = f"{ga}:{ver}" if ver else ga
                maven_lic = ""
                for tg, gl in MAVEN_GROUP_LICENSES.items():
                    if g == tg or g.startswith(tg + "."):
                        maven_lic = gl
                        break
                records[rec_id.lower()] = make_record(
                    rec_id=rec_id,
                    full_name=rec_id,
                    platform="maven",
                    source="maven",
                    url=maven_url,
                    github_url="",
                    description=f"Java chemistry Maven Central library {ga} (version {ver or 'latest'}).",
                    stars=0,
                    forks=0,
                    downloads=0,
                    language="Java",
                    license_str=maven_lic,
                    topics=["maven", "java", "chemistry"] + infer_chem_topics(ga, ""),
                    homepage=maven_url,
                    release_tag=ver,
                    created_at="",
                    pushed_at=to_ymd(ts),
                    install_cmd=f"implementation '{coord}'",
                    is_peer_reviewed=False,
                )
        except Exception:
            pass
        time.sleep(0.35)

    return list(records.values())


# ---------------------------------------------------------------------------
# Main Orchestrator (parallel across independent hosts)
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="Crawl non-GitHub code forges and package registries for OpenChemIndex.")
    parser.add_argument("--mode", choices=["full", "weekly"], default="full", help="Crawl mode (full or weekly)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output JSON path")
    args = parser.parse_args()

    t0 = time.monotonic()
    print(f"[crawl_forges_pkgs] Starting mode={args.mode} output={args.output}")

    stages = [
        ("gitlab_com", crawl_gitlab_com),
        ("gitlab_institutional", crawl_institutional_gitlabs),
        ("bitbucket", crawl_bitbucket),
        ("sourceforge", crawl_sourceforge),
        ("codeberg", crawl_codeberg),
        ("anaconda", crawl_anaconda),
        ("cran", crawl_cran),
        ("bioconductor", crawl_bioconductor),
        ("maven", crawl_maven),
    ]

    def run_stage(stage_name: str, fn: Any) -> tuple[str, list[dict[str, Any]], float, str | None]:
        st0 = time.monotonic()
        try:
            recs = fn(args.mode)
            return stage_name, recs, time.monotonic() - st0, None
        except Exception as e:
            return stage_name, [], time.monotonic() - st0, f"{type(e).__name__}: {e}"

    stage_results: dict[str, list[dict[str, Any]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(stages)) as pool:
        futs = [pool.submit(run_stage, name, fn) for name, fn in stages]
        for fut in concurrent.futures.as_completed(futs):
            sname, recs, dt, err = fut.result()
            stage_results[sname] = recs
            if err:
                print(f"  [error] {sname} failed (isolated, {dt:.1f}s): {err}")
            else:
                print(f"  [ok] {sname}: {len(recs)} records ({dt:.1f}s)")

    all_records: dict[str, dict[str, Any]] = {}
    counts: dict[str, int] = {}
    for stage_name, _ in stages:
        added = 0
        for r in stage_results.get(stage_name, []):
            key = r["id"].lower()
            if key not in all_records:
                all_records[key] = r
                added += 1
        counts[stage_name] = added

    out_list = sorted(all_records.values(), key=lambda r: (r["platform"], r["source"], -r["stars"], r["id"].lower()))
    write_json_atomic(args.output, out_list, indent=2)

    elapsed = time.monotonic() - t0
    print(f"[crawl_forges_pkgs] DONE: {len(out_list)} total unique records written to {args.output} in {elapsed:.1f}s")
    print("[crawl_forges_pkgs] Per-source counts:", json.dumps(counts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
