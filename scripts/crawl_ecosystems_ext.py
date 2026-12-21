#!/usr/bin/env python3
"""
OpenChemIndex v2.2 — Extended Chemistry Ecosystems Crawler.

Expands OpenChemIndex across 5 previously under-covered ecosystems (Python 3.12 stdlib only):
  1. PyPI Chemistry (ecosyste.ms + PyPI JSON API)       -> conda-pypi / conda
  2. Julia Chemistry Registry (ecosyste.ms + GitHub)     -> julia-matlab / julia
  3. MATLAB Chemistry Toolboxes (GitHub Search API)      -> julia-matlab / matlab
  4. Debian DebiChem Packaging (Salsa GitLab API)        -> conda-pypi / conda
  5. Spack HPC Chemistry Packages (packages.spack.io)    -> conda-pypi / conda

Outputs normalized records to `.cache/ext_ecosystems.json` atomically.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT_DIR / ".cache" / "ext_ecosystems.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_utils import (  # noqa: E402
    ConnectorHealthTracker,
    HostRateLimiter,
    http_fetch_json,
    write_json_atomic,
)
from normalizers import (  # noqa: E402
    extract_github_slug,
    normalize_homepage,
    normalize_language,
    normalize_license,
    sanitize_install_cmd,
)

RATE_LIMITER = HostRateLimiter()

TRAP_RE = re.compile(
    r"\b("
    r"webcomponents|polymer-element|lit-element|home-assistant|vscode-theme|"
    r"neovim|vim-plugin|wordpress|shopify|woocommerce|minecraft|roblox|"
    r"discord-bot|telegram-bot|flask-admin|flask-login|electron-app|"
    r"ansible-role|selenium-webdriver|ionic-framework|saltstack|sqlalchemy|"
    r"jsonschema|fsspec|openapi|fastapi|django|starlette|uvicorn|gunicorn|"
    r"numeraire|cryptocurrency|blockchain|erc20|solidity|ethereum|web3|bitcoin|"
    r"battery-indicator|battery-monitor|laptop battery|gnome-shell|"
    r"audio spectrum|music visualizer|guitar tuner|cosmology|astrophysics|"
    r"stock market|backtesting|trading bot|video player|ad blocker|uBlock"
    r")\b",
    re.IGNORECASE,
)

STRONG_CHEM_RE = re.compile(
    r"(?<![a-z0-9])("
    r"chemistry|chemical|cheminformatics|chemoinformatics|chembio|chemometrics?|"
    r"biochemistry|biochemical|geochemistry|astrochemistry|photochemistry|electrochemistry|"
    r"thermochemistry|stereochemistry|stoichiometry|computational\s+chemistry|quantum\s+chemistry|"
    r"analytical\s+chemistry|organic\s+chemistry|inorganic\s+chemistry|physical\s+chemistry|"
    r"polymer\s+chemistry|medicinal\s+chemistry|molecule\w*|molecular|biomolecul\w*|atomistic|interatomic|"
    r"smiles|smarts|smirks|inchi\w*|selfies|molfile|mol2|sdf|pdbqt|\bcif\b|"
    r"rdkit|openbabel|pyscf|psi4|cp2k|lammps|gromacs|openmm|pymatgen|xtb|vasp|orca|gaussian|"
    r"gpaw|openmolcas|molcas|siesta|bigdft|nwchem|gamess|abinit|dftb\w*|mopac|qchem|molpro|"
    r"dalton|dirac|libxc|cclib|plumed|mdanalysis|mdtraj|ambertools|packmol|namd|charmm|tinker|"
    r"density\s+functional|kohn-sham|ab\s+initio|hartree-fock|coupled\s+cluster|tight-binding|mlip|"
    r"force\s+field\w*|metadynamics|free\s+energy|molecular\s+dynamics|docking|autodock|vina|gnina|"
    r"qsar|admet|pharmacophore|virtual\s+screening|retrosynthesis|catalys\w*|electrocatalys\w*|"
    r"nmr|dosy|epr|electron\s+paramagnetic|mass\s+spectrom\w*|ms/ms|msms|mzml|mzxml|lc-ms|gc-ms|maldi|chromatograph\w*|hplc|"
    r"raman|ftir|uv-vis|spectroscop\w*|xps|xanes|exafs|xrd|powder\s+diffract\w*|rietveld|"
    r"saxs|sans|jcamp|metabolom\w*|proteom\w*|lipidom\w*|crystallograph\w*|space\s+group|"
    r"metal-organic\s+framework\w*|\bmof\b|zeolite\w*|perovskite\w*|calphad|phonopy|spglib|gemmi|"
    r"cyclic\s+voltammetry|impedance\s+spectroscopy|potentiostat|electrolyte|cathode|anode|"
    r"lithium-ion|pybamm|thermodynamic\w*|equation\s+of\s+state|peng-robinson|nrtl|unifac|cantera|"
    r"dwsim|idaes|coolprop|combustion|phase\s+equilibri\w*|molar\s+mass|periodic\s+table|"
    r"opentrons|self-driving\s+lab|chemotion|pubchem|chembl|drugbank|chemprop|deepchem|"
    r"mace|nequip|chgnet|deepmd|mattersim|mattergen|bayesian\s+optimization"
    r")(?![a-z0-9])",
    re.IGNORECASE,
)

CURATED_PYPI_PACKAGES = [
    "rdkit", "pyscf", "ase", "pymatgen", "openmm", "mdanalysis", "mdtraj",
    "cantera", "thermo", "chemicals", "fluids", "coolprop", "pybamm",
    "impedance", "ixdat", "yadg", "nmrglue", "spectrochempy", "pyopenms",
    "matchms", "pyteomics", "mendeleev", "chemprop", "deepchem", "datamol",
    "molfeat", "mofchecker", "pyxtal", "phonopy", "phono3py", "spglib",
    "gemmi", "cclib", "qcengine", "qcelemental", "qcdb", "openff-toolkit",
    "openff-interchange", "openff-units", "parmed", "plumed", "alchemlyb",
    "pymbar", "feos", "pubchempy", "chembl-webresource-client", "biotite",
    "prody", "biopython", "cobra", "pylabrobot", "opentrons", "baybe",
    "bofire", "aizynthfinder", "rxnmapper", "chemdataextractor2", "radonpy",
    "glycowork", "openfe", "mace-torch", "chgnet", "matgl", "orb-models",
    "sevenn", "fairchem-core", "mattersim", "mattergen", "pybaselines",
    "ramanspy", "xraylarch", "pyfai", "fabio", "pycalphad", "dftd4",
    "simple-dftd3", "tblite", "geometric", "pysisyphus", "xtb",
    "pymol-open-source", "py3dmol", "nglview", "mols2grid", "pymatviz",
    "selfies", "deepsmiles", "molvs", "meeko", "dimorphite-dl", "prolif",
    "oddt", "plip", "spyrmsd", "cellpy", "galvani", "eclabfiles",
    "battdat", "pymzml", "ms2deepscore", "spec2vec", "alphapept",
    "ord-schema", "hplc-py", "diffpy.structure", "crystals",
    "easycrystallography", "chempy", "chemiscope", "atomate2", "emmet-core",
    "mp-api", "optimade", "nomad-lab", "aiida-core", "torchdrug",
    "dgllife", "thermorawfileparser", "pyprocar", "ifermi", "lobsterpy",
    "sumo", "calorine", "dpdata", "dpgen", "nequip", "torchani",
    "schnetpack", "espaloma", "smact", "robocrys", "freud-analysis",
    "hoomd", "foyer", "mbuild", "gmso", "phasepy", "epcsaft", "scoria",
    "propka", "freesasa", "biosaur2", "mokapot", "massql", "poky",
    "openbabel-wheel", "molscribe", "decimer", "pyiron", "custodian",
    "monty", "seekpath", "vaspkit", "hiphive", "icet", "kaldo",
    "beep", "pyelectro", "polaris-lib", "rxnfp", "thermo-py", "chnosz",
    "chemics", "stoichiometry", "chemformula", "periodictable", "molmass",
    "cinfony", "pubchem-py", "pybel", "opsin", "cirpy", "nci-cactus",
    "jcamp", "nmrium", "pepsnmr", "rnmr1d", "brukeropusreader", "opusfc",
]

PYPI_SEARCH_QUERIES = [
    "chemistry", "cheminformatics", "quantum chemistry", "molecular dynamics",
    "spectroscopy", "nmr", "mass spectrometry", "crystallography",
    "electrochemistry", "catalysis", "thermodynamics", "rdkit",
    "pymatgen", "pyscf", "chemometrics", "drug discovery",
    "interatomic potential", "polymer",
]

JULIA_QUERIES = [
    "chemistry", "molecular", "quantum", "crystal", "thermodynamics",
    "electrochemistry", "spectroscopy", "catalysis", "atomistic", "polymer",
]

CURATED_SPACK_CHEM = {
    "abinit", "amber", "ambertools", "apbs", "berkeleygw", "bigdft", "cantera",
    "charmm", "cp2k", "dftbplus", "elk", "exciting", "fhi-aims", "gamess",
    "gaussian", "gpaw", "gromacs", "lammps", "libxc", "mdanalysis", "mopac",
    "namd", "nwchem", "octopus", "openbabel", "openmm", "openmolcas", "orca",
    "packmol", "pdb2pqr", "phonopy", "plumed", "psi4", "py-ase", "py-cclib",
    "py-mdtraj", "py-pymatgen", "py-pyscf", "py-rdkit", "qmcpack",
    "quantum-espresso", "siesta", "spglib", "tinker", "turbomole", "vasp",
    "wannier90", "wien2k", "xtb", "yambo", "ambertools", "autodock-vina",
}

_WS_RE = re.compile(r"\s+")


def _clean_desc(text: str | None, max_len: int = 380) -> str:
    if not text:
        return ""
    s = _WS_RE.sub(" ", str(text)).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip(" ,;:-") + "…"
    return s


def _to_ymd(raw: Any) -> str:
    if not raw:
        return ""
    m = re.search(r"(\d{4}-\d{2}-\d{2})", str(raw))
    return m.group(1) if m else ""


def _is_chem_clean(name: str, desc: str, topics: list[str], *, force_allow: bool = False) -> bool:
    blob = f"{name} {desc} {' '.join(topics)}"
    if TRAP_RE.search(blob) and not force_allow:
        if len(set(m.lower() for m in STRONG_CHEM_RE.findall(blob))) < 2:
            return False
    if force_allow:
        return True
    return bool(STRONG_CHEM_RE.search(blob))


def _make_record(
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

    hp = normalize_homepage(homepage)
    norm_lic = normalize_license(license_str)
    clean_install_cmd = sanitize_install_cmd(install_cmd)
    norm_lang = normalize_language(language, platform=platform, url=url, topics=clean_topics, install_cmd=clean_install_cmd)

    return {
        "id": rec_id.strip(),
        "full_name": full_name.strip(),
        "platform": platform.strip(),
        "source": source.strip(),
        "url": url.strip(),
        "github_url": github_url.strip(),
        "description": _clean_desc(description),
        "stars": max(0, int(stars or 0)),
        "forks": max(0, int(forks or 0)),
        "downloads": max(0, int(downloads or 0)),
        "language": norm_lang,
        "license": norm_lic,
        "topics": clean_topics,
        "homepage": hp[:300],
        "release_tag": (release_tag or "").strip()[:48],
        "created_at": _to_ymd(created_at),
        "pushed_at": _to_ymd(pushed_at),
        "install_cmd": clean_install_cmd,
        "is_peer_reviewed": bool(is_peer_reviewed),
    }


def _github_headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json"}
    tok = (
        os.environ.get("CRAWLER_TOKEN")
        or os.environ.get("GH_PAT")
        or os.environ.get("GITHUB_TOKEN")
        or ""
    ).strip()
    if not tok:
        try:
            tok = subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL).strip()
        except Exception:
            tok = ""
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    return headers


def _extract_pypi_license(info: dict[str, Any]) -> str:
    lic = (info.get("license_expression") or info.get("license") or "").strip()
    if lic and len(lic) <= 60:
        normed = normalize_license(lic)
        if normed:
            return normed
    for cls in info.get("classifiers") or []:
        if isinstance(cls, str) and cls.startswith("License ::"):
            part = cls.split("::")[-1].strip()
            normed = normalize_license(part)
            if normed:
                return normed
    return normalize_license(lic[:60] if lic else "")


def _fetch_single_pypi_pkg(pkg_name: str, *, force_allow: bool = False) -> dict[str, Any] | None:
    enc = urllib.parse.quote(pkg_name.strip(), safe="")
    data = http_fetch_json(
        f"https://pypi.org/pypi/{enc}/json",
        timeout=15.0,
        retries=2,
        rate_limiter=RATE_LIMITER,
        min_interval=0.05,
    )
    if not isinstance(data, dict) or not isinstance(data.get("info"), dict):
        return None
    info = data["info"]
    name = str(info.get("name") or pkg_name).strip()
    summary = str(info.get("summary") or "").strip()
    keywords_raw = info.get("keywords") or ""
    kw_list = [k.strip() for k in re.split(r"[,\s]+", str(keywords_raw)) if k.strip()] if keywords_raw else []
    topics = ["pypi", "python"] + kw_list[:8]
    if not _is_chem_clean(name, summary, topics, force_allow=force_allow):
        return None

    proj_urls = info.get("project_urls") or {}
    gh_url = ""
    hp = str(info.get("home_page") or info.get("package_url") or "").strip()
    candidates = [hp] + [str(v) for v in proj_urls.values() if isinstance(v, str)]
    for cand in candidates:
        slug = extract_github_slug(cand)
        if slug:
            gh_url = f"https://github.com/{slug}"
            break
    if not hp and isinstance(proj_urls, dict):
        hp = str(proj_urls.get("Homepage") or proj_urls.get("Documentation") or "").strip()

    ver = str(info.get("version") or "").strip()
    releases = data.get("releases") or {}
    pushed = ""
    if ver and isinstance(releases.get(ver), list) and releases[ver]:
        pushed = _to_ymd(releases[ver][-1].get("upload_time_iso_8601") or releases[ver][-1].get("upload_time"))
    if not pushed and isinstance(data.get("urls"), list) and data["urls"]:
        pushed = _to_ymd(data["urls"][-1].get("upload_time_iso_8601"))

    pkg_url = f"https://pypi.org/project/{urllib.parse.quote(name)}/"
    return _make_record(
        rec_id=f"pypi:{name.lower()}",
        full_name=f"PyPI:{name}",
        platform="conda-pypi",
        source="conda",
        url=pkg_url,
        github_url=gh_url,
        description=summary or f"Python chemistry package {name} on PyPI.",
        stars=0,
        downloads=0,
        language="Python",
        license_str=_extract_pypi_license(info),
        topics=topics,
        homepage=hp or pkg_url,
        release_tag=ver,
        pushed_at=pushed,
        install_cmd=f"pip install {name}",
    )


def crawl_pypi_chemistry(mode: str = "full") -> list[dict[str, Any]]:
    by_name: dict[str, dict[str, Any]] = {}
    curated = CURATED_PYPI_PACKAGES if mode == "full" else CURATED_PYPI_PACKAGES[:45]

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(_fetch_single_pypi_pkg, p, force_allow=True) for p in curated]
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            if rec:
                by_name[rec["id"].lower()] = rec

    queries = PYPI_SEARCH_QUERIES if mode == "full" else PYPI_SEARCH_QUERIES[:6]
    discovered_names: list[str] = []
    seen_disc: set[str] = {p.lower() for p in curated}

    for q in queries:
        url = (
            "https://packages.ecosyste.ms/api/v1/registries/pypi.org/packages"
            f"?q={urllib.parse.quote(q)}&per_page=80"
        )
        items = http_fetch_json(url, timeout=20.0, retries=2, rate_limiter=RATE_LIMITER, min_interval=0.2)
        if not isinstance(items, list):
            continue
        for it in items:
            if not isinstance(it, dict):
                continue
            pname = str(it.get("name") or "").strip()
            pdesc = str(it.get("description") or "").strip()
            ptopics = ["pypi", "python"] + [str(t) for t in (it.get("keywords_array") or [])[:6]]
            if not pname or pname.lower() in seen_disc:
                continue
            if not _is_chem_clean(pname, pdesc, ptopics):
                continue
            seen_disc.add(pname.lower())
            repo_url = str(it.get("repository_url") or "")
            slug = extract_github_slug(repo_url)
            gh_url = f"https://github.com/{slug}" if slug else ""
            lic = ""
            if isinstance(it.get("licenses"), list) and it["licenses"]:
                lic = str(it["licenses"][0])
            elif isinstance(it.get("normalized_licenses"), list) and it["normalized_licenses"]:
                lic = str(it["normalized_licenses"][0])
            ver = str(it.get("latest_release_number") or "")
            pushed = _to_ymd(it.get("latest_release_published_at") or it.get("updated_at"))
            pkg_url = f"https://pypi.org/project/{urllib.parse.quote(pname)}/"
            by_name[f"pypi:{pname.lower()}"] = _make_record(
                rec_id=f"pypi:{pname.lower()}",
                full_name=f"PyPI:{pname}",
                platform="conda-pypi",
                source="conda",
                url=pkg_url,
                github_url=gh_url,
                description=pdesc or f"Python chemistry package {pname} on PyPI.",
                stars=int(it.get("repo_metadata", {}).get("stargazers_count") or 0) if isinstance(it.get("repo_metadata"), dict) else 0,
                downloads=int(it.get("downloads") or 0),
                language="Python",
                license_str=lic,
                topics=ptopics,
                homepage=str(it.get("homepage") or pkg_url),
                release_tag=ver,
                pushed_at=pushed,
                install_cmd=f"pip install {pname}",
            )
            discovered_names.append(pname)

    return list(by_name.values())


def crawl_julia_registry(mode: str = "full") -> list[dict[str, Any]]:
    by_key: dict[str, dict[str, Any]] = {}
    queries = JULIA_QUERIES if mode == "full" else JULIA_QUERIES[:4]

    for q in queries:
        url = (
            "https://packages.ecosyste.ms/api/v1/registries/juliahub.com/packages"
            f"?q={urllib.parse.quote(q)}&per_page=80"
        )
        items = http_fetch_json(url, timeout=18.0, retries=2, rate_limiter=RATE_LIMITER, min_interval=0.2)
        if not isinstance(items, list):
            continue
        for it in items:
            if not isinstance(it, dict):
                continue
            name = str(it.get("name") or "").strip()
            desc = str(it.get("description") or "").strip()
            topics = ["julia", "juliahub"] + [str(t) for t in (it.get("keywords_array") or [])[:6]]
            if not name or not _is_chem_clean(name, desc, topics):
                continue
            repo_url = str(it.get("repository_url") or "")
            slug = extract_github_slug(repo_url)
            gh_url = f"https://github.com/{slug}" if slug else ""
            pkg_stem = name[:-3] if name.endswith(".jl") else name
            disp = name if name.endswith(".jl") else f"{name}.jl"
            rec_key = f"julia:{disp.lower()}"
            pkg_url = str(it.get("registry_url") or f"https://juliahub.com/ui/Packages/General/{urllib.parse.quote(pkg_stem)}")
            lic = ""
            if isinstance(it.get("normalized_licenses"), list) and it["normalized_licenses"]:
                lic = str(it["normalized_licenses"][0])
            by_key[rec_key] = _make_record(
                rec_id=rec_key,
                full_name=f"Julia:{disp}",
                platform="julia-matlab",
                source="julia",
                url=pkg_url,
                github_url=gh_url,
                description=desc or f"Julia scientific chemistry package {disp}.",
                stars=int(it.get("repo_metadata", {}).get("stargazers_count") or 0) if isinstance(it.get("repo_metadata"), dict) else 0,
                language="Julia",
                license_str=lic,
                topics=topics,
                homepage=str(it.get("homepage") or repo_url or pkg_url),
                release_tag=str(it.get("latest_release_number") or ""),
                pushed_at=_to_ymd(it.get("latest_release_published_at") or it.get("updated_at")),
                install_cmd=f'julia -e \'using Pkg; Pkg.add("{pkg_stem}")\'',
            )

    # Supplement with GitHub Search API for Julia chemistry packages
    gh_headers = _github_headers()
    gh_queries = [
        "language:Julia topic:chemistry fork:false",
        "language:Julia topic:quantum-chemistry fork:false",
        "language:Julia topic:molecular-dynamics fork:false",
        "language:Julia topic:crystallography fork:false",
        "language:Julia topic:thermodynamics fork:false",
        "language:Julia topic:electrochemistry fork:false",
        "org:JuliaMolSim fork:false",
        "org:JuliaChem fork:false",
        "org:ClapeyronThermo fork:false",
        "org:AtomsBase fork:false",
    ]
    if mode != "full":
        gh_queries = gh_queries[:4]

    for gq in gh_queries:
        api_url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(gq)}&sort=stars&per_page=60"
        res = http_fetch_json(api_url, headers=gh_headers, timeout=18.0, retries=2, rate_limiter=RATE_LIMITER, min_interval=1.2)
        for repo in (res or {}).get("items") or []:
            if not isinstance(repo, dict):
                continue
            slug = str(repo.get("full_name") or "")
            if not slug or "/" not in slug:
                continue
            repo_name = slug.split("/", 1)[1]
            desc = str(repo.get("description") or "").strip()
            topics = ["julia"] + [str(t) for t in (repo.get("topics") or [])[:8]]
            if not _is_chem_clean(slug, desc, topics):
                continue
            pkg_stem = repo_name[:-3] if repo_name.endswith(".jl") else repo_name
            disp = repo_name if repo_name.endswith(".jl") else f"{repo_name}.jl"
            rec_key = f"julia:{disp.lower()}"
            if rec_key in by_key:
                continue
            lic = ((repo.get("license") or {}).get("spdx_id") or "") if isinstance(repo.get("license"), dict) else ""
            by_key[rec_key] = _make_record(
                rec_id=rec_key,
                full_name=f"Julia:{disp}",
                platform="julia-matlab",
                source="julia",
                url=f"https://juliahub.com/ui/Packages/General/{urllib.parse.quote(pkg_stem)}",
                github_url=f"https://github.com/{slug}",
                description=desc or f"Julia chemistry package {disp} ({slug}).",
                stars=int(repo.get("stargazers_count") or 0),
                forks=int(repo.get("forks_count") or 0),
                language="Julia",
                license_str=lic,
                topics=topics,
                homepage=str(repo.get("homepage") or f"https://github.com/{slug}"),
                created_at=repo.get("created_at"),
                pushed_at=repo.get("pushed_at"),
                install_cmd=f'julia -e \'using Pkg; Pkg.add("{pkg_stem}")\'',
            )

    return list(by_key.values())


def crawl_matlab_chemistry(mode: str = "full") -> list[dict[str, Any]]:
    by_key: dict[str, dict[str, Any]] = {}
    gh_headers = _github_headers()
    gh_queries = [
        "language:MATLAB topic:chemistry fork:false",
        "language:MATLAB topic:nmr OR topic:spectroscopy OR topic:electrochemistry fork:false",
        "language:MATLAB chemometrics OR cyclic-voltammetry OR xrd OR raman OR ftir fork:false",
        "language:MATLAB crystallography OR thermodynamics OR molecular-dynamics fork:false",
    ]
    if mode != "full":
        gh_queries = gh_queries[:2]

    for gq in gh_queries:
        api_url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(gq)}&sort=stars&per_page=60"
        res = http_fetch_json(api_url, headers=gh_headers, timeout=18.0, retries=2, rate_limiter=RATE_LIMITER, min_interval=1.2)
        for repo in (res or {}).get("items") or []:
            if not isinstance(repo, dict):
                continue
            slug = str(repo.get("full_name") or "")
            if not slug or "/" not in slug:
                continue
            desc = str(repo.get("description") or "").strip()
            topics = ["matlab"] + [str(t) for t in (repo.get("topics") or [])[:8]]
            if not _is_chem_clean(slug, desc, topics):
                continue
            rec_key = f"matlab:{slug.lower()}"
            lic = ((repo.get("license") or {}).get("spdx_id") or "") if isinstance(repo.get("license"), dict) else ""
            html_url = str(repo.get("html_url") or f"https://github.com/{slug}")
            by_key[rec_key] = _make_record(
                rec_id=rec_key,
                full_name=f"MATLAB:{slug}",
                platform="julia-matlab",
                source="matlab",
                url=html_url,
                github_url=f"https://github.com/{slug}",
                description=desc or f"MATLAB chemistry toolbox ({slug}).",
                stars=int(repo.get("stargazers_count") or 0),
                forks=int(repo.get("forks_count") or 0),
                language="MATLAB",
                license_str=lic,
                topics=topics,
                homepage=str(repo.get("homepage") or html_url),
                created_at=repo.get("created_at"),
                pushed_at=repo.get("pushed_at"),
                install_cmd=f"git clone {html_url}.git",
            )

    return list(by_key.values())


def crawl_debichem(mode: str = "full") -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    max_pages = 6 if mode == "full" else 2
    for page in range(1, max_pages + 1):
        url = (
            "https://salsa.debian.org/api/v4/groups/debichem-team/projects"
            f"?per_page=100&include_subgroups=true&simple=false&page={page}"
        )
        items = http_fetch_json(url, timeout=20.0, retries=2, rate_limiter=RATE_LIMITER, min_interval=0.25)
        if not isinstance(items, list) or not items:
            break
        for proj in items:
            if not isinstance(proj, dict):
                continue
            path = str(proj.get("path_with_namespace") or proj.get("path") or "").strip()
            pkg_name = str(proj.get("path") or path.split("/")[-1]).strip()
            web_url = str(proj.get("web_url") or "").strip()
            if not pkg_name or not web_url:
                continue
            if pkg_name.lower() in ("debichem", "debichem-team", "meta", "website"):
                continue
            desc = str(proj.get("description") or "").strip() or f"Debian DebiChem computational chemistry & cheminformatics package {pkg_name}."
            topics = ["debichem", "debian", "chemistry"] + [str(t) for t in (proj.get("topics") or [])[:6]]
            slug = extract_github_slug(desc)
            lic = ""
            if isinstance(proj.get("license"), dict):
                lic = str(proj["license"].get("key") or proj["license"].get("name") or "")
            rec_key = f"debichem:{pkg_name.lower()}"
            records[rec_key] = _make_record(
                rec_id=rec_key,
                full_name=f"DebiChem:{pkg_name}",
                platform="conda-pypi",
                source="conda",
                url=web_url,
                github_url=f"https://github.com/{slug}" if slug else "",
                description=desc,
                stars=int(proj.get("star_count") or 0),
                forks=int(proj.get("forks_count") or 0),
                language="",
                license_str=lic,
                topics=topics,
                homepage=web_url,
                created_at=proj.get("created_at"),
                pushed_at=proj.get("last_activity_at"),
                install_cmd=f"sudo apt install {pkg_name}",
            )
        if len(items) < 100:
            break
    return list(records.values())


def crawl_spack_chemistry(mode: str = "full") -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    data = http_fetch_json(
        "https://packages.spack.io/data/packages.json",
        timeout=25.0,
        retries=2,
        rate_limiter=RATE_LIMITER,
        min_interval=0.2,
    )

    entries: list[dict[str, Any]] = []
    if isinstance(data, list):
        entries = [x for x in data if isinstance(x, dict)]
    elif isinstance(data, dict):
        if isinstance(data.get("packages"), list):
            entries = [x for x in data["packages"] if isinstance(x, dict)]
        else:
            for k, v in data.items():
                if isinstance(v, dict):
                    entries.append({"name": k, **v})

    for item in entries:
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        desc = str(item.get("description") or item.get("summary") or "").strip()
        homepage = str(item.get("homepage") or "").strip()
        is_curated = name.lower() in CURATED_SPACK_CHEM
        if not _is_chem_clean(name, desc, ["spack"], force_allow=is_curated):
            continue
        if not is_curated and not desc:
            continue
        slug = extract_github_slug(homepage)
        versions = item.get("versions") or []
        latest_ver = ""
        if isinstance(versions, list) and versions:
            first_v = versions[0]
            latest_ver = str(first_v.get("name") if isinstance(first_v, dict) else first_v)
        spack_url = f"https://packages.spack.io/package.html?name={urllib.parse.quote(name)}"
        rec_key = f"spack:{name.lower()}"
        records[rec_key] = _make_record(
            rec_id=rec_key,
            full_name=f"Spack:{name}",
            platform="conda-pypi",
            source="conda",
            url=spack_url,
            github_url=f"https://github.com/{slug}" if slug else "",
            description=desc or f"Spack HPC chemistry/materials software package {name}.",
            stars=0,
            language="",
            license_str=str(item.get("license") or ""),
            topics=["spack", "hpc", "chemistry"],
            homepage=homepage or spack_url,
            release_tag=latest_ver,
            install_cmd=f"spack install {name}",
        )

    return list(records.values())


CONNECTORS = [
    ("pypi", crawl_pypi_chemistry),
    ("julia", crawl_julia_registry),
    ("matlab", crawl_matlab_chemistry),
    ("debichem", crawl_debichem),
    ("spack", crawl_spack_chemistry),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenChemIndex Extended Chemistry Ecosystems Crawler")
    parser.add_argument("--mode", choices=["full", "weekly"], default="full")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--sources", type=str, default="", help="Comma-separated connector subset")
    args = parser.parse_args()

    selected = {s.strip().lower() for s in args.sources.split(",") if s.strip()} if args.sources else None
    active = [(n, fn) for n, fn in CONNECTORS if selected is None or n in selected]
    if not active:
        print("No matching connectors selected.", file=sys.stderr)
        return 1

    t0 = time.monotonic()
    tracker = ConnectorHealthTracker()
    results_by_source: dict[str, list[dict[str, Any]]] = {}

    def run_one(name: str, fn: Any) -> tuple[str, list[dict[str, Any]], float, str]:
        st = time.monotonic()
        try:
            recs = fn(args.mode)
            dt = time.monotonic() - st
            tracker.record(name, "ok", len(recs), dt)
            return name, recs, dt, ""
        except Exception as e:
            dt = time.monotonic() - st
            err = f"{type(e).__name__}: {e}"
            tracker.record(name, "error", 0, dt, err)
            return name, [], dt, err

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(active)) as pool:
        futs = [pool.submit(run_one, n, fn) for n, fn in active]
        for fut in concurrent.futures.as_completed(futs):
            name, recs, dt, err = fut.result()
            results_by_source[name] = recs
            if err:
                print(f"  [error] {name}: {err} ({dt:.1f}s)")
            else:
                print(f"  [ok] {name}: {len(recs)} records ({dt:.1f}s)")

    dedup: dict[str, dict[str, Any]] = {}
    for name, _ in active:
        for r in results_by_source.get(name, []):
            dedup.setdefault(r["id"].lower(), r)

    out_list = sorted(dedup.values(), key=lambda r: (r["platform"], r["source"], -r["stars"], r["id"].lower()))
    write_json_atomic(args.output, out_list, indent=2)
    tracker.flush(ROOT_DIR / ".cache" / "crawl_health_ecosystems.json")
    print(f"[crawl_ecosystems_ext] DONE: {len(out_list)} records -> {args.output} in {time.monotonic() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
