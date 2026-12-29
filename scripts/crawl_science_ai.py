"""
OpenChemIndex v2.0 — Science Archives, AI Hubs, Directories & Journals Crawler.

Collects chemistry software, AI models/spaces/datasets, DOI software archives,
peer-reviewed chemistry software articles, and vertical chemistry directories
using Python 3.12 stdlib only, writing normalized records to
`.cache/ext_science_ai.json`.

Sources (10):
  1. Zenodo Software API                (platform="zenodo",       source="zenodo")
  2. Figshare Software API              (platform="zenodo",       source="figshare")
  3. Hugging Face Hub API               (platform="huggingface",  source="huggingface")
  4. bio.tools API                      (platform="biotools-rsd", source="biotools")
  5. Research Software Directory (RSD)  (platform="biotools-rsd", source="rsd")
  6. AiiDA Plugin Registry              (platform="spectro-dir",  source="aiida")
  7. ms-utils.org                       (platform="spectro-dir",  source="msutils")
  8. NMRbox Software Directory          (platform="spectro-dir",  source="nmrbox")
  9. Galaxy ToolShed                    (platform="spectro-dir",  source="galaxy")
 10. OpenAlex Chemistry Software Papers (platform="journals",     source="openalex")
"""

from __future__ import annotations

import argparse
import concurrent.futures
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT_DIR / ".cache" / "ext_science_ai.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_utils import (  # noqa: E402
    DEFAULT_MAX_BYTES,
    ResponseTooLargeError,
    UnsafeURLError,
    read_response_bytes,
    safe_urlopen,
    write_json_atomic,
)
from normalizers import extract_doi, normalize_homepage, sanitize_install_cmd  # noqa: E402
from normalizers import normalize_language as canon_language  # noqa: E402
from normalizers import normalize_license as canon_license  # noqa: E402

USER_AGENT = (
    "OpenChemIndex/2.0 "
    "(https://github.com/felixjiashengfu/open-chem-index; chemistry software index)"
)

# ---------------------------------------------------------------------------
# Shared Text Cleaning, Normalization & Chemistry Relevance Filters
# ---------------------------------------------------------------------------

_TAG_BLOCK_RE = re.compile(r"</?(?:p|br|div|li|tr|h[1-6]|dd|dt)[^>]*>", re.I)
_TAG_ANY_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_PUBMED_BRACKET_RE = re.compile(r"\s*\[\d+\]")
_DATE_YMD_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_DATE_YM_RE = re.compile(r"(\d{4})-(\d{2})")
_DATE_Y_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")

_GITHUB_URL_RE = re.compile(
    r"https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",
    re.I,
)
_GITLAB_URL_RE = re.compile(
    r"https?://(?:www\.)?gitlab\.com/([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+)",
    re.I,
)
_GITHUB_INVALID_OWNERS = {
    "topics", "orgs", "settings", "search", "sponsors", "about", "features",
    "login", "signup", "site", "marketplace", "explore", "collections",
    "trending", "notifications", "pulls", "issues", "pricing", "security",
    "enterprise", "sponsors", "apps", "actions", "codespaces", "copilot",
}

_TRAP_RE = re.compile(
    r"\b("
    r"webcomponents|polymer-element|lit-element|home-assistant|vscode-theme|"
    r"neovim|vim-plugin|wordpress|shopify|woocommerce|minecraft|roblox|"
    r"discord-bot|telegram-bot|flask-admin|flask-login|electron-app|"
    r"ansible-role|selenium-webdriver|ionic-framework|"
    r"numeraire|cryptocurrency|blockchain|erc20|solidity|ethereum|web3|bitcoin|solana|"
    r"forex|quant trading|vexelquant|catalystsec|cybersecurity|pentest|"
    r"battery-indicator|battery-monitor|battery-status|waybar|polybar|"
    r"laptop battery|macbook battery|android battery|ios battery|ups monitor|"
    r"audio spectrum|music visualizer|guitar tuner|radio astronomy|fast radio burst|"
    r"gravitational wave|ligo|virgo|exoplanet|cosmology|astrophysics|quasar|"
    r"supernova|pulsar|telescope|redshift|young stars|spectral energy distribution|"
    r"seismic|earthquake|seismology|lidar|satellite imagery|remote sensing|"
    r"oceanography|meteorology|crop disease|crop parameters|agronomy|"
    r"stable-diffusion|waifu|anime|hentai|nsfw|voice clone|text-to-speech|"
    r"speech recognition|sentiment analysis|stock price|trading bot|"
    r"football|soccer|basketball|chess|sudoku|captcha|real estate|"
    r"invoice|resume parser|chatbot persona|roleplay"
    r")\b",
    re.I,
)

# Clinical imaging / genomics false positives that frequently collide with NMR/MS/Chemistry
_CLINICAL_MRI_RE = re.compile(
    r"\b(f?mri|radiology|neuroimaging|brain tumor|alzheimer|glioma|lesion segmentation|"
    r"chest x-ray|ct scan|ultrasound|ecg|eeg|mammograph\w*|histopatholog\w*|"
    r"echocardiogram|dicom|nifti|brain metastasis|lung cancer|clinical trial)\b",
    re.I,
)

_PURE_GENOMICS_RE = re.compile(
    r"\b(rna-seq|chip-seq|atac-seq|gwas|phylogenet\w*|phylogenom\w*|metagenom\w*|"
    r"genome assembly|variant calling|single-cell rna|scrna-seq|crispr|splicing|"
    r"transcriptom\w*|epigenom\w*|methylation|microbiome|amplicon|16s rrna|"
    r"basecalling|long-read|nanopore sequencing|illumina|fastq|bam file)\b",
    re.I,
)

_ASTRO_HEP_RE = re.compile(
    r"\b(astrophysic\w*|cosmolog\w*|gravitational|black hole|galaxy cluster|"
    r"dark matter|exoplanet|stellar|nebula|solar flare|young stars|radio burst|"
    r"spectral energy distribution|hadron|collider|"
    r"feynman diagram|parton|quark|gluon|neutrino|lattice qcd|high energy physics|"
    r"monte carlo event generator|lhc|cern|cms detector|atlas detector|"
    r"magnetohydrodynamic|tokamak|fusion plasma|fluid turbulence|navier-stokes|"
    r"advection[-–]diffusion|computational fluid dynamics|unstructured grids|"
    r"finite element structural|bridge engineering|traffic flow|epidemiolog\w*)\b",
    re.I,
)

_CHEM_STRONG_RE = re.compile(
    r"\b("
    r"chem\w*|molecul\w*|atom\w*|smiles|inchi\w*|selfies|smarts|smirks|"
    r"rdkit|openbabel|pyscf|psi4|cp2k|lammps|gromacs|openmm|pymatgen|xtb|vasp|orca|gaussian|"
    r"quantum espresso|nwchem|gamess|molpro|turbomole|q-chem|abinit|siesta|gpaw|aiida|ase|"
    r"density functional|dft|kohn-sham|b3lyp|pbe0|ab initio|hartree-fock|coupled cluster|"
    r"ccsd|casscf|mp2|tight-binding|semiempirical|mlip|interatomic potential|force field|"
    r"metadynamics|free energy|molecular dynamics|coarse-grained|md trajectory|ambertools|namd|charmm|"
    r"docking|qsar|admet|pharmacophore|retrosynthesis|virtual screening|ligand|"
    r"catalys\w*|microkinetic\w*|adsorption|reaction\w*|synthesis|reagent|stoichiometr\w*|"
    r"nmr|nuclear magnetic resonance|dosy|chemical shift|j-coupling|spin system|fid|bruker|"
    r"topspin|nmrpipe|sparky|ssnake|simpson|bmrb|"
    r"mass spectrom\w*|ms/ms|msms|mzml|mzxml|lc-ms|gc-ms|maldi|orbitrap|tof-ms|"
    r"chromatograph\w*|hplc|uhplc|elution|retention time|"
    r"raman|ftir|infrared spectr\w*|uv-vis|fluorescence spectr\w*|circular dichroism|"
    r"xps|xanes|exafs|xas|xrd|powder diffraction|diffractogram|rietveld|saxs|sans|synchrotron|"
    r"chemometric\w*|jcamp|peak fitting|baseline correction|spectrophotometr\w*|"
    r"crystallograph\w*|crystal structure|cif|space group|unit cell|bravais|wyckoff|poscar|"
    r"mof|metal-organic framework|zeolite\w*|perovskite\w*|calphad|phonon\w*|band structure|"
    r"alloy|solid-state|bandgap|formation energy|materials informatics|materials science|"
    r"polymer\w*|copolymer\w*|monomer\w*|macromolecul\w*|resin|hydrogel|"
    r"electrochem\w*|cyclic voltammetry|impedance spectroscopy|eis|nyquist|potentiostat|"
    r"electrolyte|cathode|anode|lithium-ion|li-ion|battery cell|pybamm|fuel cell|"
    r"electrocatalys\w*|corrosion|tafel|voltammetry|"
    r"thermodynamic\w*|equation of state|peng-robinson|nrtl|unifac|phase equilibri\w*|"
    r"vle|fugacity|activity coefficient|combustion|ignition delay|flame speed|cantera|"
    r"coolprop|process simulation|distillation|chemical engineering|reactor|"
    r"opentrons|self-driving lab|chemotion|electronic lab notebook|liquid handling|"
    r"metabolom\w*|lipidom\w*|proteom\w*|peptid\w*|glycan\w*|enzym\w*|biochem\w*|"
    r"chembl|pubchem|drugbank|compound\w*|small molecule|medicinal|pharmaceut\w*|"
    r"solubility|lipinski|toxicity prediction|binding affinity|chemberta|molformer|deepchem|"
    r"chemprop|mace|nequip|allegro|chgnet|m3gnet|deepmd|schnet|qm9|oc20|matbench|"
    r"periodic table|molar mass|titration|chemdraw|cdxml|spectra\w*|spectroscop\w*"
    r")\b",
    re.I,
)

# High-precision terms specifically for validating NMR/MS/Materials/HF records
_NMR_SPEC_RE = re.compile(
    r"\b(nmr|nuclear magnetic resonance|chemical shift|j-coupling|spin system|fid|"
    r"bruker|varian|jeol|topspin|nmrpipe|sparky|dosy|cosy|hsqc|noesy|hmqc|tocsy|"
    r"magic angle|mas nmr|solid-state nmr|metabolite|relaxation|bmrb|spinach|simpson|"
    r"nmrglue|nmrium|ccpn|poky|ssnake|dmfit|talos|sparta)\b",
    re.I,
)

_HF_NON_CHEM_TAGS = {
    "text-to-image", "image-to-image", "text-to-video", "image-to-video",
    "text-to-audio", "text-to-speech", "automatic-speech-recognition",
    "audio-to-audio", "audio-classification", "voice-activity-detection",
    "object-detection", "image-segmentation", "depth-estimation",
    "lora", "controlnet", "stable-diffusion", "stable-diffusion-xl", "flux",
}

_HF_CHEM_ID_OR_TAG_RE = re.compile(
    r"(?:chem|mol(?:ecul|former|gpt|bert|net|2vec|gen|ecule|prop|diffusion|s\b)|"
    r"smiles|selfies|inchi|rdkit|admet|qsar|dock(?:ing)?|rxn|retro(?:synth)?|"
    r"catalys|oc20|oc22|qm9|matbench|materials?|crystal|cif|mof|zeolite|"
    r"perovskite|mlip|mace|nequip|chgnet|m3gnet|orb-?models|sevennet|mattergen|mattersim|"
    r"deepchem|chemprop|chemberta|chemcrow|chemllm|chemdf|chembench|txgemma|"
    r"nmr|raman|ftir|mass-?spec|msms|mzml|spectra|spectroscop|xrd|xps|"
    r"electrochem|battery|cathode|electrolyte|li-?ion|lithium|polymer|monomer|copolymer|"
    r"drug|pharma|ligand|binding|protein|peptide|enzyme|metabol|biochem|compound|"
    r"thermo|kinetics|dft|quantum-?chem|atomistic|interatomic|force-?field|"
    r"open-?catalyst|pubchem|chembl|zinc|tox21|bbbp|esol|freesolv|lipophilicity|"
    r"clintox|sider|bace|hiv|muv|pcba|guacamol|moses|uspto|ord-|pfas|solubility|pka)",
    re.I,
)


def clean_html(text: str | None, max_len: int = 420) -> str:
    if not text:
        return ""
    s = _TAG_BLOCK_RE.sub(" ", str(text))
    s = _TAG_ANY_RE.sub("", s)
    s = html.unescape(s)
    s = _PUBMED_BRACKET_RE.sub("", s)
    s = _WS_RE.sub(" ", s).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip(" ,;:-") + "…"
    return s


def clean_title(text: str | None, max_len: int = 78) -> str:
    s = clean_html(text, max_len=max_len + 20)
    s = s.replace("\r", " ").replace("\n", " ").strip(" .")
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip(" ,;:-") + "…"
    return s


def norm_date(val: Any) -> str:
    if not val:
        return ""
    s = str(val).strip()
    m = _DATE_YMD_RE.search(s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = _DATE_YM_RE.search(s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-01"
    m = _DATE_Y_RE.search(s)
    if m:
        return f"{m.group(1)}-01-01"
    return ""


def norm_license(val: Any) -> str:
    if not val:
        return ""
    if isinstance(val, dict):
        val = val.get("id") or val.get("name") or ""
    return canon_license(str(val))


def infer_lang_from_text(text: str) -> str:
    low = (text or "").lower()
    if re.search(r"\b(?:python\s+(?:package|library|toolkit|module|framework|implementation)|written\s+in\s+python|pip\s+install)\b", low):
        return "Python"
    if re.search(r"\b(?:r\s+package|bioconductor|cran\s+package|shiny\s+app)\b", low):
        return "R"
    if re.search(r"\b(?:julia\s+(?:package|library)|written\s+in\s+julia|\.jl)\b", low):
        return "Julia"
    if re.search(r"\b(?:c\+\+\s+(?:library|code|package|program)|written\s+in\s+c\+\+)\b", low):
        return "C++"
    if re.search(r"\b(?:rust\s+(?:crate|library|package|tool)|written\s+in\s+rust|cargo\s+install)\b", low):
        return "Rust"
    if re.search(r"\b(?:fortran\s+(?:code|program|package)|written\s+in\s+fortran)\b", low):
        return "Fortran"
    if re.search(r"\b(?:java\s+(?:library|toolkit|application)|written\s+in\s+java)\b", low):
        return "Java"
    if re.search(r"\b(?:matlab\s+(?:toolbox|package|script)|written\s+in\s+matlab)\b", low):
        return "MATLAB"
    return ""


def norm_topics(raw_topics: list[str], limit: int = 10) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for t in raw_topics:
        if not t:
            continue
        s = clean_html(str(t), max_len=48).lower()
        s = re.sub(r"[^a-z0-9+._ -]", "", s)
        s = re.sub(r"\s+", "-", s).strip("-")
        if not s or len(s) < 2 or len(s) > 40:
            continue
        if s in ("none", "null", "other", "general", "software", "regionus", "region-us"):
            continue
        if s not in seen:
            seen.add(s)
            out.append(s)
            if len(out) >= limit:
                break
    return out


def extract_github_url(*candidates: Any, allow_subpath: bool = True) -> str:
    """Extract canonical https://github.com/<owner>/<repo> from strings/lists/dicts."""
    texts: list[str] = []
    for c in candidates:
        if not c:
            continue
        if isinstance(c, str):
            texts.append(c)
        elif isinstance(c, (list, tuple)):
            for item in c:
                if isinstance(item, str):
                    texts.append(item)
                elif isinstance(item, dict):
                    for k in ("url", "identifier", "href", "link"):
                        if item.get(k):
                            texts.append(str(item[k]))
        elif isinstance(c, dict):
            for v in c.values():
                if isinstance(v, str):
                    texts.append(v)

    for text in texts:
        for m in _GITHUB_URL_RE.finditer(text):
            owner, repo = m.group(1), m.group(2)
            # If allow_subpath is False, skip monorepo subdirectory links like /tree/master/...
            if not allow_subpath:
                after = text[m.end(): m.end() + 10].lower()
                if after.startswith("/tree/") or after.startswith("/blob/"):
                    continue
            owner_l = owner.lower()
            if owner_l in _GITHUB_INVALID_OWNERS:
                continue
            repo = repo.rstrip(".,;:)]}'\"")
            if repo.lower().endswith(".git"):
                repo = repo[:-4]
            if not repo or repo.lower() in ("issues", "pulls", "releases", "wiki", "blob", "tree"):
                continue
            return f"https://github.com/{owner}/{repo}"
    return ""


def is_clean_chemistry(
    title: str,
    desc: str = "",
    tags: list[str] | None = None,
    *,
    strict_title_or_desc: bool = False,
    allow_biochem: bool = True,
) -> bool:
    """Filter out non-chemistry traps, clinical MRI, astrophysics/HEP, and pure genomics."""
    tag_str = " ".join(tags or [])
    body = f"{title} {desc}".strip()
    full = f"{body} {tag_str}".strip()
    if not body:
        return False

    # Hard block traps
    if _TRAP_RE.search(full):
        chem_hits = set(m.lower() for m in _CHEM_STRONG_RE.findall(body))
        if len(chem_hits) < 3:
            return False

    # Block astrophysics / HEP / plasma / civil-eng noise
    if _ASTRO_HEP_RE.search(body):
        chem_hits = set(m.lower() for m in _CHEM_STRONG_RE.findall(body))
        # Only keep if explicitly molecular/chemical/quantum-chemistry
        if not re.search(r"\b(chemist\w*|molecul\w*|quantum chem\w*|dft|density functional|crystallograph\w*|spectroscop\w*)\b", body, re.I):
            return False
        if len(chem_hits) < 2:
            return False

    # Block clinical MRI / radiology unless real NMR spectroscopy
    if _CLINICAL_MRI_RE.search(body) and not _NMR_SPEC_RE.search(body):
        if not re.search(r"\b(cheminform\w*|drug discovery|molecular docking|qsar|admet|smiles|rdkit|mass spectrom\w*)\b", body, re.I):
            return False

    # Block pure genomics/NGS unless chemistry/MS/NMR/metabolomics/docking/small molecules
    if _PURE_GENOMICS_RE.search(body):
        if not re.search(
            r"\b(chemist\w*|cheminform\w*|mass spectrom\w*|metabolom\w*|lipidom\w*|"
            r"nmr|small molecule|docking|ligand|smiles|qsar|admet|molecular dynamics|crystal\w*)\b",
            body,
            re.I,
        ):
            return False

    target = body if strict_title_or_desc else full
    hits = _CHEM_STRONG_RE.findall(target)
    if not hits:
        return False

    if not allow_biochem:
        non_bio_hits = [
            h for h in hits
            if h.lower() not in ("protein", "proteins", "peptide", "peptides", "enzyme", "enzymes", "biochemistry")
        ]
        if not non_bio_hits:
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
    clean_topics = norm_topics(topics or [], limit=10)
    clean_install_cmd = sanitize_install_cmd(install_cmd)
    resolved_lang = canon_language(language, platform=platform, url=url, topics=clean_topics, install_cmd=clean_install_cmd)
    if resolved_lang == "Other":
        resolved_lang = infer_lang_from_text(description) or "Other"
    return {
        "id": str(rec_id).strip(),
        "full_name": str(full_name).strip(),
        "platform": platform,
        "source": source,
        "url": str(url).strip(),
        "github_url": str(github_url).strip(),
        "description": clean_html(description, max_len=420),
        "stars": max(0, int(stars or 0)),
        "forks": max(0, int(forks or 0)),
        "downloads": max(0, int(downloads or 0)),
        "language": resolved_lang,
        "license": norm_license(license_str),
        "topics": clean_topics,
        "homepage": normalize_homepage(homepage),
        "release_tag": str(release_tag or "").strip()[:32],
        "created_at": norm_date(created_at),
        "pushed_at": norm_date(pushed_at or created_at),
        "install_cmd": clean_install_cmd,
        "is_peer_reviewed": bool(is_peer_reviewed),
    }


# ---------------------------------------------------------------------------
# Resilient HTTP Helpers (stdlib urllib only)
# ---------------------------------------------------------------------------

def http_get_text(
    url: str,
    *,
    timeout: int = 20,
    retries: int = 2,
    headers: dict[str, str] | None = None,
    return_headers: bool = False,
    max_bytes: int = DEFAULT_MAX_BYTES,
    allow_http: bool = False,
    allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
) -> tuple[str, dict[str, str]] | str:
    hdrs = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
    }
    if headers:
        hdrs.update(headers)
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with safe_urlopen(
                req,
                timeout=timeout,
                allow_http=allow_http,
                allowed_hosts=allowed_hosts,
            ) as resp:
                raw = read_response_bytes(resp, max_bytes=max_bytes).decode("utf-8", errors="replace")
                resp_hdrs = {k.lower(): v for k, v in resp.headers.items()}
                return (raw, resp_hdrs) if return_headers else raw
        except (UnsafeURLError, ResponseTooLargeError):
            raise
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code == 429 and attempt < retries:
                retry_after = e.headers.get("Retry-After") if e.headers else None
                wait = min(35.0, float(retry_after) + 1.0) if (retry_after and retry_after.isdigit()) else (4.0 * (attempt + 1))
                time.sleep(wait)
                continue
            if e.code in (500, 502, 503, 504) and attempt < retries:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise
        except Exception as e:
            last_err = e
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
    assert last_err is not None
    raise last_err


def http_get_json(
    url: str,
    *,
    timeout: int = 20,
    retries: int = 2,
    headers: dict[str, str] | None = None,
    return_headers: bool = False,
) -> Any:
    res = http_get_text(url, timeout=timeout, retries=retries, headers=headers, return_headers=return_headers)
    if return_headers:
        text, hdrs = res  # type: ignore[misc]
        return json.loads(text), hdrs
    return json.loads(res)  # type: ignore[arg-type]


def http_post_json(
    url: str,
    payload: dict[str, Any],
    *,
    timeout: int = 20,
    retries: int = 2,
    max_bytes: int = DEFAULT_MAX_BYTES,
    allow_http: bool = False,
    allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
) -> Any:
    data = json.dumps(payload).encode("utf-8")
    hdrs = {
        "User-Agent": USER_AGENT,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs, method="POST")
            with safe_urlopen(
                req,
                timeout=timeout,
                allow_http=allow_http,
                allowed_hosts=allowed_hosts,
            ) as resp:
                return json.loads(read_response_bytes(resp, max_bytes=max_bytes).decode("utf-8", errors="replace"))
        except (UnsafeURLError, ResponseTooLargeError):
            raise
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2.5 * (attempt + 1))
                continue
            raise
        except Exception as e:
            last_err = e
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
    assert last_err is not None
    raise last_err


# ---------------------------------------------------------------------------
# 1. Zenodo Software API
# ---------------------------------------------------------------------------

ZENODO_QUERIES = [
    "chemistry",
    "cheminformatics",
    "quantum chemistry",
    "molecular dynamics",
    "NMR spectroscopy",
    "mass spectrometry",
    "crystallography",
    "electrochemistry",
    "chromatography",
    "Raman spectroscopy",
    "FTIR",
    "XRD",
    "catalysis",
    "chemical engineering",
    "materials science",
    "computational chemistry",
    "drug discovery",
    "thermodynamics",
    "retrosynthesis",
    "chemometrics",
    "interatomic potential",
    "battery modeling",
    "polymer informatics",
    "self-driving lab",
    "XPS",
    "CALPHAD",
]


def crawl_zenodo(mode: str) -> list[dict[str, Any]]:
    """
    Crawl Zenodo software records.
    Note: Unauthenticated Zenodo caps `size=25` and rate-limits at 30 req/min.
    We respect `x-ratelimit-remaining` / `x-ratelimit-reset` dynamically and
    deduplicate by conceptrecid (keeping the newest/richest version).
    """
    token = os.environ.get("ZENODO_TOKEN", "").strip()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    page_size = 100 if token else 25

    if mode == "weekly":
        plan = [(q, "mostrecent", 1) for q in ZENODO_QUERIES[:12]]
    else:
        # 20 bestmatch queries (2 pages for top 10, 1 page for next 10 = 30 calls)
        # plus 12 mostrecent queries (1 page each = 12 calls) -> 42 calls (~2 min with 1 window reset)
        plan = []
        for idx, q in enumerate(ZENODO_QUERIES):
            pages = 2 if idx < 10 else 1
            for p in range(1, pages + 1):
                plan.append((q, "bestmatch", p))
        for q in ZENODO_QUERIES[:12]:
            plan.append((q, "mostrecent", 1))

    by_concept: dict[str, dict[str, Any]] = {}
    req_count = 0

    for q, sort_mode, page in plan:
        q_param = f'"{q}"' if " " in q else q
        params = urllib.parse.urlencode({
            "type": "software",
            "q": q_param,
            "size": str(page_size),
            "page": str(page),
            "sort": sort_mode,
        })
        url = f"https://zenodo.org/api/records?{params}"
        try:
            data, resp_hdrs = http_get_json(url, timeout=20, retries=2, headers=headers, return_headers=True)
            req_count += 1
        except Exception as e:
            print(f"  [zenodo] warn q={q!r} p={page} sort={sort_mode}: {e}", flush=True)
            time.sleep(2.0)
            continue

        hits = (data.get("hits") or {}).get("hits") or []
        for h in hits:
            meta = h.get("metadata") or {}
            title = clean_title(meta.get("title") or "", max_len=76)
            desc = clean_html(meta.get("description") or "", max_len=420)
            keywords = meta.get("keywords") or []
            if isinstance(keywords, str):
                keywords = [keywords]
            if not title:
                continue
            if not is_clean_chemistry(title, desc, [q] + list(keywords), strict_title_or_desc=True):
                continue

            rec_id = str(h.get("id") or "")
            concept_id = str(h.get("conceptrecid") or rec_id)
            doi = str(h.get("doi") or meta.get("doi") or "").strip()
            if doi.startswith("https://doi.org/"):
                doi = doi[len("https://doi.org/"):]
            rec_url = (h.get("links") or {}).get("self_html") or h.get("doi_url") or f"https://zenodo.org/records/{rec_id}"

            rel_ids = meta.get("related_identifiers") or []
            gh_url = extract_github_url(rel_ids, desc)
            stats = h.get("stats") or {}
            downloads = int(stats.get("unique_downloads") or stats.get("downloads") or 0)
            pub_date = norm_date(meta.get("publication_date") or h.get("created"))
            mod_date = norm_date(h.get("modified") or pub_date)
            ver = str(meta.get("version") or "").strip()
            lic = meta.get("license") or {}
            lic_id = lic.get("id") if isinstance(lic, dict) else str(lic)

            rec = make_record(
                rec_id=f"zenodo:{concept_id}",
                full_name=f"zenodo/{title}",
                platform="zenodo",
                source="zenodo",
                url=rec_url,
                github_url=gh_url,
                description=desc or f"Zenodo chemistry software archive: {title}",
                stars=0,
                downloads=downloads,
                language="",
                license_str=lic_id or "",
                topics=[q] + list(keywords) + ["zenodo"],
                homepage=f"https://doi.org/{doi}" if doi else rec_url,
                release_tag=ver,
                created_at=pub_date,
                pushed_at=mod_date,
                install_cmd=f"DOI: {doi}" if doi else "",
                is_peer_reviewed=False,
            )

            prev = by_concept.get(concept_id)
            if prev is None:
                by_concept[concept_id] = rec
            else:
                # Prefer newer publication or one with GitHub link / richer description
                if (rec["pushed_at"] > prev["pushed_at"]) or (rec["github_url"] and not prev["github_url"]):
                    merged_topics = norm_topics(prev["topics"] + rec["topics"], limit=10)
                    rec["topics"] = merged_topics
                    rec["downloads"] = max(prev["downloads"], rec["downloads"])
                    if not rec["github_url"]:
                        rec["github_url"] = prev["github_url"]
                    by_concept[concept_id] = rec
                else:
                    prev["topics"] = norm_topics(prev["topics"] + rec["topics"], limit=10)
                    prev["downloads"] = max(prev["downloads"], rec["downloads"])

        # Polite dynamic rate-limit handling for Zenodo (30 req/min unauthenticated)
        rem_s = resp_hdrs.get("x-ratelimit-remaining")
        reset_s = resp_hdrs.get("x-ratelimit-reset")
        if rem_s is not None and rem_s.isdigit() and int(rem_s) <= 2:
            wait = 22.0
            if reset_s and reset_s.isdigit():
                wait = max(2.0, min(65.0, float(int(reset_s) - int(time.time())) + 2.0))
            print(f"  [zenodo] rate-limit near 0 after {req_count} reqs, sleeping {wait:.1f}s...", flush=True)
            time.sleep(wait)
        else:
            time.sleep(0.35)

    return list(by_concept.values())


# ---------------------------------------------------------------------------
# 2. Figshare Software API
# ---------------------------------------------------------------------------

FIGSHARE_QUERIES = [
    "chemistry",
    "cheminformatics",
    "spectroscopy",
    "NMR",
    "mass spectrometry",
    "molecular dynamics",
    "crystallography",
    "electrochemistry",
    "catalysis",
    "quantum chemistry",
    "Raman",
    "XRD",
    "battery",
    "thermodynamics",
]


def crawl_figshare(mode: str) -> list[dict[str, Any]]:
    queries = FIGSHARE_QUERIES[:6] if mode == "weekly" else FIGSHARE_QUERIES
    page_size = 25 if mode == "weekly" else 50
    by_id: dict[str, dict[str, Any]] = {}

    for q in queries:
        try:
            items = http_post_json(
                "https://api.figshare.com/v2/articles/search",
                {"search_for": q, "item_type": 9, "page_size": page_size},
                timeout=20,
                retries=2,
            )
        except Exception as e:
            print(f"  [figshare] warn q={q!r}: {e}", flush=True)
            continue

        if not isinstance(items, list):
            continue

        for item in items:
            art_id = str(item.get("id") or "")
            title = clean_title(item.get("title") or "", max_len=76)
            if not art_id or not title:
                continue
            # Figshare search is full-text; require chemistry terms right in the title
            if not is_clean_chemistry(title, "", [q], strict_title_or_desc=True):
                continue

            doi = str(item.get("doi") or "").strip()
            if doi.startswith("https://doi.org/"):
                doi = doi[len("https://doi.org/"):]
            url = str(item.get("url_public_html") or "").strip()
            if not url:
                url = f"https://doi.org/{doi}" if doi else f"https://figshare.com/articles/software/{art_id}"
            pub = norm_date(item.get("published_date") or (item.get("timeline") or {}).get("posted"))

            rec = make_record(
                rec_id=f"figshare:{art_id}",
                full_name=f"figshare/{title}",
                platform="zenodo",
                source="figshare",
                url=url,
                github_url="",
                description=f"Figshare chemistry software ({q}): {clean_html(item.get('title') or '', max_len=320)}",
                stars=0,
                downloads=0,
                language="",
                license_str="",
                topics=[q, "figshare", "software-archive"],
                homepage=f"https://doi.org/{doi}" if doi else url,
                release_tag="",
                created_at=pub,
                pushed_at=pub,
                install_cmd=f"DOI: {doi}" if doi else "",
                is_peer_reviewed=False,
            )
            if art_id not in by_id:
                by_id[art_id] = rec
            else:
                by_id[art_id]["topics"] = norm_topics(by_id[art_id]["topics"] + [q], limit=10)

        time.sleep(0.3)

    return list(by_id.values())


# ---------------------------------------------------------------------------
# 3. Hugging Face Hub API (models, spaces, datasets)
# ---------------------------------------------------------------------------

HF_QUERIES = [
    "chemistry",
    "molecule",
    "smiles",
    "cheminformatics",
    "drug",
    "catalyst",
    "materials",
    "crystal",
    "spectroscopy",
    "nmr",
    "retrosynthesis",
    "mlip",
    "polymer",
    "battery",
    "chemberta",
    "molformer",
    "qm9",
    "admet",
    "mace",
    "mattersim",
    "mattergen",
    "orb-models",
    "sevennet",
    "fairchem",
    "chgnet",
    "nequip",
    "boltz",
    "protenix",
    "diffdock",
    "txgemma",
    "chemdfm",
    "chembench",
    "llasmol",
    "mol-instructions",
    "chemllm",
    "raman",
    "ftir",
    "mass-spec",
    "xrd",
    "mof",
    "zeolite",
    "electrolyte",
]

HF_AMBIGUOUS_QUERIES = {"drug", "catalyst", "materials", "crystal", "polymer", "battery"}


def _is_valid_hf_entry(kind: str, item: dict[str, Any], query: str) -> bool:
    hf_id = str(item.get("id") or "")
    if not hf_id or item.get("private") or item.get("disabled"):
        return False

    likes = int(item.get("likes") or 0)
    downloads = int(item.get("downloads") or 0)
    if kind == "space":
        if likes < 1:
            return False
    else:
        if likes < 2 and downloads < 50:
            return False

    tags = [str(t).lower() for t in (item.get("tags") or [])]
    tag_set = set(tags)
    pipeline = str(item.get("pipeline_tag") or "").lower()

    # Reject image-gen / audio / LoRA / generic non-chem tasks unless explicitly molecular/chem in ID
    has_non_chem_tag = bool(tag_set & _HF_NON_CHEM_TAGS) or pipeline in _HF_NON_CHEM_TAGS
    id_chem = bool(_HF_CHEM_ID_OR_TAG_RE.search(hf_id))
    if "lora" in hf_id.lower() or "for-lora" in hf_id.lower() or "for_lora" in hf_id.lower():
        if not re.search(r"(?:smiles|rdkit|mol(?:ecul|former|gpt)|chemberta|nmr|mass-?spec|mlip)", hf_id, re.I):
            return False
    if has_non_chem_tag and not re.search(r"(?:chem(?:berta|llm|prop|crow|df|bench)|mol(?:ecul|former|gpt)|smiles|rdkit|nmr|mass-?spec|crystal-?structure|mof|mlip)", hf_id, re.I):
        return False

    # Check trap patterns
    joined = f"{hf_id} {' '.join(tags)}"
    if _TRAP_RE.search(joined) or _CLINICAL_MRI_RE.search(joined):
        return False

    # Reject known Hugging Face non-chem collisions
    low_id = hf_id.lower()
    for bad in (
        "crystalchat", "crystalcoder", "vexel", "catalystsec", "audit",
        "drug-review", "drug_review", "drug-sentiment", "drug-abuse",
        "battery-status", "battery-life", "polymer-js", "polymerjs",
        "catalyst-team", "nvidia/parakeet", "crystal-clear", "crystal_clear",
        "material-design", "material_design", "materials-ui", "pbr-material",
        "game-material", "3d-material", "texture-material", "shader",
        "drug-ner-clinical", "medical-qa", "symptom", "anime", "waifu",
        "minecraft", "pokemon", "tarot", "horoscope", "astrology",
        "images-for-lora", "images_for_lora",
    ):
        if bad in low_id:
            return False

    # For ambiguous queries, require explicit chemistry signal in the repo ID or tags
    if query in HF_AMBIGUOUS_QUERIES:
        if not id_chem:
            chem_tag_hits = sum(1 for t in tags if _HF_CHEM_ID_OR_TAG_RE.search(t))
            if chem_tag_hits == 0:
                return False
        # Extra precision for crystal/materials/battery/drug/catalyst/polymer:
        if query == "crystal" and not re.search(
            r"(?:crystal(?:lograph|structure|lm|former|net|gnn|diff|gen|flow|graph|mat)|"
            r"cif|spacegroup|mof|zeolite|perovskite|matbench|materials?|chem|mol|atom|dft|mlip|xrd|wyckoff|polymorph)",
            joined,
            re.I,
        ):
            return False
        if query == "materials" and not re.search(
            r"(?:matbench|materials?-?(?:project|science|gen|sim|net|bert|gpt|llm|informatics|discovery)|"
            r"crystal|cif|mof|zeolite|perovskite|alloy|bandgap|dft|mlip|atom|chem|mol|battery|catalyst|polymer|superconductor)",
            joined,
            re.I,
        ):
            return False
        if query == "battery" and not re.search(
            r"(?:lithium|li-?ion|electrolyte|cathode|anode|electrochem|sei|soh|rul|cell|pybamm|batterydata|battery-?chem|battery-?mat|solid-?state|chem|mol)",
            joined,
            re.I,
        ):
            return False
        if query == "drug" and not re.search(
            r"(?:drug-?(?:discovery|design|target|likeness|response|property|screen|mol|chem|gen|bind|rep|bank|tox)|"
            r"smiles|chem|mol|admet|qsar|dock|ligand|protein|target|ic50|ki\b|chembl|pubchem|tdc|deepchem|rdkit|txgemma|biomed|pharma)",
            joined,
            re.I,
        ):
            return False
        if query == "catalyst" and not re.search(
            r"(?:open-?catalyst|oc20|oc22|electrocatal|photocatal|heterogeneous-?catal|catalysis|adsorb|adsorption|slab|surface|dft|mlip|chem|mol|atom|reaction|mace|equiformer|gemnet|schnet)",
            joined,
            re.I,
        ):
            return False
        if query == "polymer" and not re.search(
            r"(?:polymer|copolymer|monomer|smiles|psmiles|bigsmiles|polybert|transpolymer|polyinfo|macromol|tg\b|glass-?transition|chem|mol|resin|polyimide)",
            joined,
            re.I,
        ):
            return False
    else:
        # Even for non-ambiguous queries (e.g. `nmr`, `spectroscopy`, `smiles`), verify chemistry relevance
        if not id_chem and not _CHEM_STRONG_RE.search(joined):
            return False

    return True


def crawl_huggingface(mode: str) -> list[dict[str, Any]]:
    queries = HF_QUERIES[:10] if mode == "weekly" else HF_QUERIES
    limit = 25 if mode == "weekly" else 50
    by_key: dict[str, dict[str, Any]] = {}

    endpoints = [
        ("model", "https://huggingface.co/api/models", "downloads"),
        ("space", "https://huggingface.co/api/spaces", "likes"),
        ("dataset", "https://huggingface.co/api/datasets", "downloads"),
    ]

    for kind, base_url, sort_field in endpoints:
        for q in queries:
            params = urllib.parse.urlencode({
                "search": q,
                "sort": sort_field,
                "direction": "-1",
                "limit": str(limit),
            })
            try:
                items = http_get_json(f"{base_url}?{params}", timeout=20, retries=2)
            except Exception as e:
                print(f"  [huggingface] warn {kind} q={q!r}: {e}", flush=True)
                continue

            if not isinstance(items, list):
                continue

            for item in items:
                if not _is_valid_hf_entry(kind, item, q):
                    continue
                hf_id = str(item.get("id") or "").strip()
                key = f"hf:{kind}/{hf_id}"
                likes = int(item.get("likes") or 0)
                downloads = int(item.get("downloads") or 0)
                raw_tags = [str(t) for t in (item.get("tags") or []) if not str(t).startswith(("region:", "arxiv:", "base_model:", "license:", "size_categories:"))]
                lic = ""
                for t in (item.get("tags") or []):
                    ts = str(t)
                    if ts.startswith("license:"):
                        lic = ts.split(":", 1)[1]
                        break

                pipeline = str(item.get("pipeline_tag") or "").strip()
                lib = str(item.get("library_name") or item.get("sdk") or "").strip()
                created = norm_date(item.get("createdAt"))
                pushed = norm_date(item.get("lastModified") or created)

                if kind == "model":
                    url = f"https://huggingface.co/{hf_id}"
                    install_cmd = f"huggingface-cli download {hf_id}"
                    kind_label = "AI model"
                elif kind == "space":
                    url = f"https://huggingface.co/spaces/{hf_id}"
                    install_cmd = ""
                    kind_label = "interactive Space"
                else:
                    url = f"https://huggingface.co/datasets/{hf_id}"
                    install_cmd = f"huggingface-cli download --repo-type dataset {hf_id}"
                    kind_label = "dataset"

                meta_bits = [b for b in (lib, pipeline) if b]
                meta_str = f" ({' / '.join(meta_bits)})" if meta_bits else ""
                tag_preview = ", ".join(norm_topics(raw_tags, limit=5))
                desc = f"Hugging Face chemistry {kind_label}{meta_str} for {q}"
                if tag_preview:
                    desc += f" — tags: {tag_preview}"

                topics = norm_topics([q, f"hf-{kind}"] + raw_tags, limit=10)

                if key not in by_key:
                    by_key[key] = make_record(
                        rec_id=key,
                        full_name=key,
                        platform="huggingface",
                        source="huggingface",
                        url=url,
                        github_url="",
                        description=desc,
                        stars=likes,
                        downloads=downloads,
                        language="Python",
                        license_str=lic,
                        topics=topics,
                        homepage=url,
                        release_tag="",
                        created_at=created,
                        pushed_at=pushed,
                        install_cmd=install_cmd,
                        is_peer_reviewed=False,
                    )
                else:
                    prev = by_key[key]
                    prev["topics"] = norm_topics(prev["topics"] + [q], limit=10)
                    prev["stars"] = max(prev["stars"], likes)
                    prev["downloads"] = max(prev["downloads"], downloads)

            time.sleep(0.12)

    return list(by_key.values())


# ---------------------------------------------------------------------------
# 4. bio.tools API
# ---------------------------------------------------------------------------

# Verified against live bio.tools API: quoted exact topic terms + quoted full-text
# queries for Mass spectrometry / NMR avoid bio.tools' unquoted OR fuzzy noise.
BIOTOOLS_QUERIES: list[tuple[str, str, int, str]] = [
    # (param_name, param_value, max_pages_full, tag)
    ("topic", '"Cheminformatics"', 10, "cheminformatics"),
    ("topic", '"Chemistry"', 12, "chemistry"),
    ("topic", '"NMR"', 10, "nmr"),
    ("q", '"NMR"', 8, "nmr"),
    ("q", '"mass spectrometry"', 10, "mass-spectrometry"),
    ("topic", '"Metabolomics"', 10, "metabolomics"),
    ("topic", '"Molecular modelling"', 8, "molecular-modelling"),
    ("topic", '"Small molecules"', 6, "small-molecules"),
    ("topic", '"Proteomics"', 5, "proteomics"),
]


def crawl_biotools(mode: str) -> list[dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}

    for param_key, param_val, max_pages_full, tag in BIOTOOLS_QUERIES:
        max_pages = min(2, max_pages_full) if mode == "weekly" else max_pages_full
        for page in range(1, max_pages + 1):
            params = urllib.parse.urlencode({
                "format": "json",
                param_key: param_val,
                "page": str(page),
            })
            url = f"https://bio.tools/api/t/?{params}"
            try:
                data = http_get_json(url, timeout=25, retries=2)
            except Exception as e:
                print(f"  [biotools] warn {param_key}={param_val} p={page}: {e}", flush=True)
                break

            items = data.get("list") or []
            if not items:
                break

            for item in items:
                bt_id = str(item.get("biotoolsID") or "").strip()
                name = clean_title(item.get("name") or bt_id, max_len=64)
                desc = clean_html(item.get("description") or "", max_len=420)
                if not bt_id or not name:
                    continue

                topic_terms = [
                    str(tp.get("term") or "")
                    for tp in (item.get("topic") or [])
                    if isinstance(tp, dict) and tp.get("term")
                ]
                func_terms: list[str] = []
                for fn in (item.get("function") or []):
                    if isinstance(fn, dict):
                        for op in (fn.get("operation") or []):
                            if isinstance(op, dict) and op.get("term"):
                                func_terms.append(str(op["term"]))

                # Keep genuine chemistry / cheminformatics / MS / NMR / metabolomics / molecular modelling tools
                all_tags = [tag] + topic_terms + func_terms[:4]
                strict_check = tag in ("chemistry", "small-molecules", "proteomics", "molecular-modelling")
                if not is_clean_chemistry(name, desc, all_tags, strict_title_or_desc=strict_check):
                    continue

                homepage = str(item.get("homepage") or "").strip()
                links = item.get("link") or []
                gh_url = extract_github_url(homepage, links)

                langs = item.get("language") or []
                lang = str(langs[0]).strip() if isinstance(langs, list) and langs else ""
                lic = str(item.get("license") or "").strip()
                versions = item.get("version") or []
                ver = str(versions[0]).strip() if isinstance(versions, list) and versions else ""

                # Extract publication DOI & citation count if present
                doi = ""
                max_cites = 0
                for pub in (item.get("publication") or []):
                    if not isinstance(pub, dict):
                        continue
                    if not doi and pub.get("doi"):
                        doi = str(pub["doi"]).strip()
                    pmeta = pub.get("metadata") or {}
                    if isinstance(pmeta, dict):
                        cites = int(pmeta.get("citationCount") or 0)
                        if cites > max_cites:
                            max_cites = cites

                if doi.startswith("https://doi.org/"):
                    doi = doi[len("https://doi.org/"):]

                key = bt_id.lower()
                if key not in by_id:
                    by_id[key] = make_record(
                        rec_id=f"biotools:{key}",
                        full_name=f"biotools/{name}",
                        platform="biotools-rsd",
                        source="biotools",
                        url=f"https://bio.tools/{bt_id}",
                        github_url=gh_url,
                        description=desc or f"bio.tools chemistry/spectroscopy tool: {name}",
                        stars=max_cites,
                        downloads=0,
                        language=lang,
                        license_str=lic,
                        topics=all_tags + ["biotools"],
                        homepage=homepage or f"https://bio.tools/{bt_id}",
                        release_tag=ver,
                        created_at=norm_date(item.get("additionDate")),
                        pushed_at=norm_date(item.get("lastUpdate") or item.get("additionDate")),
                        install_cmd=f"DOI: {doi}" if doi else "",
                        is_peer_reviewed=False,
                    )
                else:
                    by_id[key]["topics"] = norm_topics(by_id[key]["topics"] + [tag], limit=10)

            if not data.get("next"):
                break
            time.sleep(0.2)

    return list(by_id.values())


# ---------------------------------------------------------------------------
# 5. Research Software Directory (RSD)
# ---------------------------------------------------------------------------

def crawl_rsd(mode: str) -> list[dict[str, Any]]:
    _ = mode
    url = (
        "https://research-software-directory.org/api/v1/software?"
        "select=slug,brand_name,short_statement,get_started_url,concept_doi,"
        "created_at,updated_at,repository_url(url,code_platform,star_count,languages,license),"
        "keyword(value)&limit=2000"
    )
    items = http_get_json(url, timeout=25, retries=2)
    if not isinstance(items, list):
        return []

    records: list[dict[str, Any]] = []
    for item in items:
        slug = str(item.get("slug") or "").strip()
        brand = clean_title(item.get("brand_name") or slug, max_len=68)
        stmt = clean_html(item.get("short_statement") or "", max_len=420)
        kws = [str(k.get("value") or "") for k in (item.get("keyword") or []) if isinstance(k, dict)]

        if not slug or not brand:
            continue
        if not is_clean_chemistry(brand, stmt, kws, strict_title_or_desc=True):
            continue

        repo_entries = item.get("repository_url") or []
        repo_url = ""
        stars = 0
        lang = ""
        lic = ""
        if isinstance(repo_entries, list) and repo_entries:
            r0 = repo_entries[0] if isinstance(repo_entries[0], dict) else {}
            repo_url = str(r0.get("url") or "").strip()
            stars = int(r0.get("star_count") or 0)
            lic = str(r0.get("license") or "").strip()
            langs_map = r0.get("languages")
            if isinstance(langs_map, dict) and langs_map:
                lang = str(max(langs_map.items(), key=lambda kv: int(kv[1] or 0))[0])

        get_started = str(item.get("get_started_url") or "").strip()
        gh_url = extract_github_url(repo_url, get_started)
        doi = str(item.get("concept_doi") or "").strip()
        if doi.startswith("https://doi.org/"):
            doi = doi[len("https://doi.org/"):]

        records.append(
            make_record(
                rec_id=f"rsd:{slug}",
                full_name=f"rsd/{brand}",
                platform="biotools-rsd",
                source="rsd",
                url=f"https://research-software-directory.org/software/{slug}",
                github_url=gh_url,
                description=stmt or f"Research Software Directory chemistry software: {brand}",
                stars=stars,
                downloads=0,
                language=lang,
                license_str=lic,
                topics=kws + ["research-software-directory", "rsd"],
                homepage=get_started or repo_url or f"https://research-software-directory.org/software/{slug}",
                release_tag="",
                created_at=norm_date(item.get("created_at")),
                pushed_at=norm_date(item.get("updated_at") or item.get("created_at")),
                install_cmd=f"DOI: {doi}" if doi else "",
                is_peer_reviewed=False,
            )
        )

    return records


# ---------------------------------------------------------------------------
# 6. AiiDA Plugin Registry (Materials Cloud)
# ---------------------------------------------------------------------------

def crawl_aiida(mode: str) -> list[dict[str, Any]]:
    _ = mode
    data = http_get_json(
        "https://aiidateam.github.io/aiida-registry/plugins_metadata.json",
        timeout=25,
        retries=2,
    )
    plugins = data.get("plugins") if isinstance(data, dict) else {}
    if not isinstance(plugins, dict):
        return []

    records: list[dict[str, Any]] = []
    for key_name, info in plugins.items():
        if not isinstance(info, dict):
            continue
        name = str(info.get("name") or key_name).strip()
        if not name:
            continue
        meta = info.get("metadata") or {}
        if not isinstance(meta, dict):
            meta = {}

        desc = clean_html(meta.get("description") or info.get("description") or "", max_len=420)
        if not desc:
            desc = f"AiiDA plugin `{name}` for automated computational chemistry & materials workflows."

        code_home = str(info.get("code_home") or "").strip()
        doc_url = str(info.get("documentation_url") or "").strip()
        pip_url = str(info.get("pip_url") or "").strip()
        dev_status = str(info.get("development_status") or "").strip()
        version = str(meta.get("version") or "").strip()
        gh_url = extract_github_url(code_home, pip_url, doc_url)

        lic = str(info.get("license") or meta.get("license") or "").strip()
        classifiers = meta.get("classifiers") or []
        if not lic and isinstance(classifiers, list):
            for c in classifiers:
                cs = str(c)
                if "License :: OSI Approved ::" in cs:
                    lic = cs.split("::")[-1].strip()
                    break

        extra_topics = ["aiida", "materials-science", "computational-chemistry"]
        if dev_status:
            extra_topics.append(dev_status)
        if isinstance(meta.get("keywords"), list):
            extra_topics.extend(str(k) for k in meta["keywords"])
        elif isinstance(meta.get("keywords"), str):
            extra_topics.extend(re.split(r"[,\s]+", meta["keywords"]))

        # Derive package-specific chemistry topic hints from name
        low_n = name.lower()
        for hint in (
            "vasp", "quantumespresso", "cp2k", "nwchem", "gaussian", "orca",
            "lammps", "gromacs", "phonopy", "siesta", "abinit", "fleur",
            "turbomole", "yambo", "wannier90", "crystal", "dft", "zeopp",
            "raspa", "plumed", "kkr", "castep", "elk", "gpaw", "xtb",
        ):
            if hint in low_n:
                extra_topics.append(hint)

        url = code_home or doc_url or f"https://aiidateam.github.io/aiida-registry/"
        display_name = name if low_n.startswith("aiida") else f"aiida/{name}"
        install = f"pip install {name}"

        records.append(
            make_record(
                rec_id=f"aiida:{low_n}",
                full_name=display_name,
                platform="spectro-dir",
                source="aiida",
                url=url,
                github_url=gh_url,
                description=desc,
                stars=0,
                downloads=0,
                language="Python",
                license_str=lic,
                topics=extra_topics,
                homepage=doc_url or code_home,
                release_tag=version,
                created_at="",
                pushed_at="",
                install_cmd=install,
                is_peer_reviewed=False,
            )
        )

    return records


# ---------------------------------------------------------------------------
# 7. ms-utils.org (Mass Spectrometry Software Directory)
# ---------------------------------------------------------------------------

def crawl_msutils(mode: str) -> list[dict[str, Any]]:
    _ = mode
    raw_html = http_get_text("https://www.ms-utils.org/", timeout=25, retries=2)
    assert isinstance(raw_html, str)

    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", raw_html, re.S | re.I)
    records: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    current_section = ""

    for row in rows:
        # Check section heading rows
        sec_m = re.search(r"<td[^>]*colspan[^>]*>.*?<span[^>]*>(.*?)</span>", row, re.S | re.I)
        if sec_m:
            sec_text = clean_html(sec_m.group(1), max_len=60)
            if sec_text and sec_text != "&nbsp;":
                current_section = sec_text
            continue

        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)
        if len(cells) < 2:
            continue

        # First cell must contain a tool link
        link_m = re.search(r"<a[^>]+href=['\"]([^'\"]+)['\"][^>]*>(.*?)</a>", cells[0], re.S | re.I)
        if not link_m:
            continue
        href = html.unescape(link_m.group(1)).strip()
        name = clean_title(link_m.group(2), max_len=64)
        if not name or not href or href.startswith("#") or href.startswith("mailto:"):
            continue
        if href.startswith("/"):
            href = "https://www.ms-utils.org" + href
        elif not href.startswith(("http://", "https://")):
            href = "https://www.ms-utils.org/" + href.lstrip("/")

        desc = clean_html(cells[1], max_len=380)
        if not desc:
            desc = f"Mass spectrometry software listed on ms-utils.org ({current_section or 'MS tool'})."

        # Optional language in cell 2
        lang = ""
        if len(cells) >= 3:
            c2 = clean_html(cells[2], max_len=32)
            if c2 and not c2.startswith(("http", "www.")) and len(c2) <= 24:
                # Normalize common language labels
                c2_low = c2.lower()
                if any(k in c2_low for k in ("c++", "python", "java", "perl", "matlab", "r", "c#", "ruby", "rust", "go", "javascript", "php", "fortran", "scala", "julia")):
                    lang = c2

        # Extract any GitHub URL from tool link or description HTML
        desc_hrefs = re.findall(r"href=['\"]([^'\"]+)['\"]", cells[1], re.I)
        gh_url = extract_github_url(href, desc_hrefs)

        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if not slug or slug in seen_slugs:
            continue
        seen_slugs.add(slug)

        topics = ["mass-spectrometry", "ms-utils"]
        if current_section:
            for tok in re.split(r"[,/&]+", current_section.lower()):
                tok = tok.strip()
                if tok and len(tok) >= 3:
                    topics.append(tok)

        records.append(
            make_record(
                rec_id=f"msutils:{slug}",
                full_name=f"ms-utils/{name}",
                platform="spectro-dir",
                source="msutils",
                url=href,
                github_url=gh_url,
                description=desc,
                stars=0,
                downloads=0,
                language=lang,
                license_str="",
                topics=topics,
                homepage=href,
                release_tag="",
                created_at="",
                pushed_at="",
                install_cmd="",
                is_peer_reviewed=False,
            )
        )

    return records


# ---------------------------------------------------------------------------
# 8. NMRbox Software Directory (Live HTML check + Curated Iconic NMRbox Tools)
# ---------------------------------------------------------------------------

# Iconic NMRbox & biomolecular / solid-state / analytical NMR software packages
NMRBOX_CURATED: list[dict[str, str]] = [
    {
        "name": "NMRPipe",
        "url": "https://www.ibbr.umd.edu/nmrpipe/",
        "desc": "Comprehensive multidimensional NMR spectral processing, reconstruction (IST/NUS), visualization (NMRDraw), and analysis suite from Frank Delaglio / NIST IBBR.",
        "lang": "C",
        "tags": "nmr-processing,nus,2d-nmr,3d-nmr",
    },
    {
        "name": "NMRFAM-SPARKY",
        "url": "https://nmrfam.wisc.edu/nmrfam-sparky-distribution/",
        "desc": "Enhanced biomolecular NMR assignment, peak picking, visualization, and structure calculation suite integrated with I-PINE and PONDEROSA.",
        "lang": "Python",
        "tags": "biomolecular-nmr,peak-picking,assignment",
    },
    {
        "name": "Poky",
        "url": "https://poky.clas.ucdenver.edu/",
        "desc": "Modern Python 3 successor to NMRFAM-SPARKY for integrative biomolecular NMR spectroscopy, AI-assisted assignment, and structure analysis.",
        "lang": "Python",
        "tags": "biomolecular-nmr,assignment,visualization",
    },
    {
        "name": "CcpNmr Analysis",
        "url": "https://ccpn.ac.uk/software/version-3/",
        "desc": "CCPN Version 3 software suite (AnalysisAssign, AnalysisScreen, AnalysisMetabolomics, AnalysisStructure) for multidimensional NMR data analysis.",
        "lang": "Python",
        "tags": "ccpn,assignment,metabolomics,screening",
    },
    {
        "name": "CARA",
        "url": "http://cara.nmr.ch/",
        "desc": "Computer Aided Resonance Assignment software for interactive protein NMR backbone and side-chain resonance assignment and NOESY analysis.",
        "lang": "C++",
        "tags": "resonance-assignment,protein-nmr,noesy",
    },
    {
        "name": "TopSpin",
        "url": "https://www.bruker.com/en/products-and-solutions/mr/nmr-software/topspin.html",
        "desc": "Bruker standard NMR acquisition, processing, multiplet analysis, and quantitative NMR software (free academic license available; preinstalled on NMRbox).",
        "lang": "Java",
        "tags": "bruker,nmr-processing,qnmr,acquisition",
    },
    {
        "name": "MestReNova",
        "url": "https://mestrelab.com/software/mnova-software/",
        "desc": "Mnova multi-platform analytical chemistry suite for 1D/2D NMR, LC/GC-MS, qNMR, reaction monitoring, and structure verification.",
        "lang": "C++",
        "tags": "mnova,1d-nmr,2d-nmr,qnmr,structure-verification",
    },
    {
        "name": "Relax",
        "url": "https://www.nmr-relax.com/",
        "desc": "Open-source software for molecular dynamics analysis of biomacromolecules via NMR relaxation (R1, R2, NOE), model-free, relaxation dispersion, and N-state models.",
        "lang": "Python",
        "tags": "nmr-relaxation,model-free,relaxation-dispersion",
    },
    {
        "name": "SIMPSON",
        "url": "https://inano.au.dk/about/research-centers-and-projects/nmr/software/simpson/",
        "desc": "General simulation program for solid-state NMR spectroscopy supporting arbitrary pulse sequences, magic-angle spinning (MAS), and spin-system optimization.",
        "lang": "C",
        "tags": "solid-state-nmr,spin-simulation,mas-nmr",
    },
    {
        "name": "SpinEvolution",
        "url": "https://spinevolution.com/",
        "desc": "High-performance numerical spin dynamics simulator for solid-state and solution NMR, DNP, and quadrupolar nuclei.",
        "lang": "C++",
        "tags": "solid-state-nmr,spin-dynamics,dnp",
    },
    {
        "name": "GSim",
        "url": "https://sourceforge.net/projects/gsim/",
        "desc": "Visualization, processing, and deconvolution program for solid-state and solution 1D/2D NMR spectra with SIMPSON/pNMRsim integration.",
        "lang": "C++",
        "tags": "solid-state-nmr,visualization,deconvolution",
    },
    {
        "name": "ssNake",
        "url": "https://www.ru.nl/science/magneticresonance/research/software/ssnake/",
        "desc": "Cross-platform open-source Python software for processing, simulation, and fitting of solid-state and liquid-state NMR spectra (quadrupolar, CSA, Czjzek).",
        "lang": "Python",
        "tags": "solid-state-nmr,quadrupolar,lineshape-fitting",
    },
    {
        "name": "dmfit",
        "url": "https://nmr.cemhti.cnrs-orleans.fr/dmfit/",
        "desc": "Widely used solid-state NMR lineshape modeling and fitting software for quadrupolar, CSA, MAS, MQMAS, and disordered glass/ceramic spectra.",
        "lang": "C++",
        "tags": "solid-state-nmr,lineshape-fitting,mqmas,quadrupolar",
    },
    {
        "name": "jsv",
        "url": "https://nmrbox.nmrhub.org/software",
        "desc": "JCAMP-DX spectral viewer and NMR/IR/UV spectroscopy visualization tool included in the NMRbox software environment.",
        "lang": "Java",
        "tags": "jcamp-dx,spectrum-viewer",
    },
    {
        "name": "Rowland NMR Toolkit",
        "url": "https://rnmrtk.uchc.edu/",
        "desc": "RNMRTK high-resolution multidimensional NMR processing and Maximum Entropy (MaxEnt) non-uniform sampling reconstruction toolkit.",
        "lang": "Fortran",
        "tags": "maxent,nus,nmr-processing",
    },
    {
        "name": "hmsIST",
        "url": "https://gwagner.med.harvard.edu/intranet/hmsIST/",
        "desc": "Harvard Medical School Iterative Soft Thresholding (IST) reconstruction toolkit for non-uniformly sampled (NUS) multidimensional NMR spectra.",
        "lang": "C",
        "tags": "nus,ist,nmr-reconstruction",
    },
    {
        "name": "SMILED",
        "url": "https://spin.niddk.nih.gov/bax/software/SMILE/",
        "desc": "Sparse Multidimensional Iterative Lineshape-Enhanced (SMILE) reconstruction software for high-fidelity NUS NMR processing integrated with NMRPipe.",
        "lang": "C",
        "tags": "nus,smile,nmr-reconstruction",
    },
    {
        "name": "ARTINA",
        "url": "https://nmrtist.org/",
        "desc": "Artificial Intelligence for Automated NMR Structure Determination (NMRtist): deep-learning peak picking, resonance assignment, and 3D structure calculation.",
        "lang": "Python",
        "tags": "ai-nmr,automated-assignment,structure-determination",
    },
    {
        "name": "PINE-SPARKY",
        "url": "https://i-pine.nmrfam.wisc.edu/",
        "desc": "Probabilistic Interaction Network of Evidence (I-PINE / PINE-SPARKY.2) automated biomolecular NMR assignment and secondary structure platform.",
        "lang": "Python",
        "tags": "automated-assignment,biomolecular-nmr",
    },
    {
        "name": "TALOS-N",
        "url": "https://spin.niddk.nih.gov/bax/software/TALOS-N/",
        "desc": "Artificial neural network software predicting protein backbone (phi/psi) and side-chain (chi1) torsion angles from NMR chemical shifts.",
        "lang": "C++",
        "tags": "chemical-shift,torsion-angles,protein-nmr",
    },
    {
        "name": "SPARTA+",
        "url": "https://spin.niddk.nih.gov/bax/software/SPARTA+/",
        "desc": "Neural network predictor of protein backbone and C-beta NMR chemical shifts directly from 3D coordinates.",
        "lang": "C++",
        "tags": "chemical-shift-prediction,protein-nmr",
    },
    {
        "name": "SHIFTX2",
        "url": "http://www.shiftx2.ca/",
        "desc": "Rapid and accurate hybrid machine-learning + sequence-homology predictor of diamagnetic 1H, 13C, and 15N NMR chemical shifts in proteins.",
        "lang": "Python",
        "tags": "chemical-shift-prediction,protein-nmr",
    },
    {
        "name": "BMRB Tools",
        "url": "https://bmrb.io/software/",
        "desc": "Biological Magnetic Resonance Data Bank (BMRB) NMR-STAR parsers (PyNMRSTAR), chemical shift validation, and metabolomics NMR reference tools.",
        "lang": "Python",
        "tags": "nmr-star,bmrb,chemical-shifts,metabolomics",
    },
    {
        "name": "CYANA",
        "url": "https://www.las.jp/english/products/cyana.html",
        "desc": "Combined assignment and torsion-angle dynamics algorithm for automated NMR structure calculation of proteins and nucleic acids.",
        "lang": "Fortran",
        "tags": "structure-calculation,noesy,protein-nmr",
    },
    {
        "name": "XPLOR-NIH",
        "url": "https://nmr.cit.nih.gov/xplor-nih/",
        "desc": "Biomolecular structure determination and refinement software driven by NMR NOEs, RDCs, PREs, chemical shifts, and SAXS restraints.",
        "lang": "C++",
        "tags": "structure-refinement,rdc,noe,protein-nmr",
    },
    {
        "name": "ARIA",
        "url": "https://aria.pasteur.fr/",
        "desc": "Ambiguous Restraints for Iterative Assignment — automated NOE assignment and CNS-based NMR biomolecular structure calculation.",
        "lang": "Python",
        "tags": "noe-assignment,structure-calculation",
    },
    {
        "name": "NMRViewJ",
        "url": "https://nmrfx.org/",
        "desc": "NMRFx / NMRViewJ Java-based platform for 1D/2D/nD NMR spectral processing, visualization, relaxation analysis, and peak assignment.",
        "lang": "Java",
        "tags": "nmrfx,nmr-processing,visualization",
    },
    {
        "name": "SpinWorks",
        "url": "https://home.cc.umanitoba.ca/~wolowiec/spinworks/",
        "desc": "Free NMR processing and spin-system simulation software (NUMARIT) supporting Bruker, Varian, JEOL, and JCAMP-DX data formats.",
        "lang": "C++",
        "tags": "1d-nmr,spin-simulation,nmr-processing",
    },
    {
        "name": "GNAT",
        "url": "https://www.nmr.chemistry.manchester.ac.uk/?q=node/432",
        "desc": "General NMR Analysis Toolbox (University of Manchester) for DOSY diffusion NMR, relaxation, kinetics, and multivariate spectral decomposition (SCORE/DECRA).",
        "lang": "MATLAB",
        "tags": "dosy,diffusion-nmr,chemometrics",
    },
    {
        "name": "NESSY",
        "url": "https://nmrbox.nmrhub.org/software",
        "desc": "NMR Relaxation Dispersion Spectroscopy analysis suite for CPMG and R1rho chemical exchange dynamics.",
        "lang": "Python",
        "tags": "relaxation-dispersion,cpmg,chemical-exchange",
    },
]


def crawl_nmrbox(mode: str) -> list[dict[str, Any]]:
    _ = mode
    records: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()

    # Attempt live inspection of NMRbox software page for any embedded JSON / static entries
    try:
        raw_html = http_get_text("https://nmrbox.nmrhub.org/software", timeout=15, retries=1)
        assert isinstance(raw_html, str)
        for m in re.finditer(r"<script[^>]+type=['\"]application/(?:ld\+)?json['\"][^>]*>(.*?)</script>", raw_html, re.S | re.I):
            try:
                blob = json.loads(m.group(1))
                items = blob if isinstance(blob, list) else [blob]
                for it in items:
                    if isinstance(it, dict) and it.get("name") and it.get("@type") in ("SoftwareApplication", "SoftwareSourceCode"):
                        nm = clean_title(str(it["name"]), max_len=64)
                        slug = re.sub(r"[^a-z0-9]+", "-", nm.lower()).strip("-")
                        if slug and slug not in seen_slugs:
                            seen_slugs.add(slug)
                            u = str(it.get("url") or "https://nmrbox.nmrhub.org/software")
                            records.append(
                                make_record(
                                    rec_id=f"nmrbox:{slug}",
                                    full_name=f"nmrbox/{nm}",
                                    platform="spectro-dir",
                                    source="nmrbox",
                                    url=u,
                                    github_url=extract_github_url(u, it.get("codeRepository")),
                                    description=str(it.get("description") or f"NMRbox software: {nm}"),
                                    topics=["nmr", "nmr-spectroscopy", "nmrbox"],
                                    homepage=u,
                                )
                            )
            except Exception:
                pass
    except Exception as e:
        print(f"  [nmrbox] live page note (using curated catalog): {e}", flush=True)

    # Merge curated canonical NMRbox catalog
    for entry in NMRBOX_CURATED:
        name = entry["name"]
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if slug in seen_slugs:
            continue
        seen_slugs.add(slug)
        url = entry["url"]
        extra_tags = [t.strip() for t in entry.get("tags", "").split(",") if t.strip()]
        records.append(
            make_record(
                rec_id=f"nmrbox:{slug}",
                full_name=f"nmrbox/{name}",
                platform="spectro-dir",
                source="nmrbox",
                url=url,
                github_url=extract_github_url(url),
                description=entry["desc"],
                stars=0,
                downloads=0,
                language=entry.get("lang", ""),
                license_str="",
                topics=["nmr", "nmr-spectroscopy", "nmrbox"] + extra_tags,
                homepage=url,
                release_tag="",
                created_at="",
                pushed_at="",
                install_cmd="",
                is_peer_reviewed=False,
            )
        )

    return records


# ---------------------------------------------------------------------------
# 9. Galaxy ToolShed
# ---------------------------------------------------------------------------

GALAXY_QUERIES = [
    "chemistry",
    "cheminformatics",
    "rdkit",
    "openbabel",
    "docking",
    "metabolomics",
    "mass spectrometry",
    "nmr",
    "xcms",
]


def crawl_galaxy(mode: str) -> list[dict[str, Any]]:
    max_pages = 1 if mode == "weekly" else 2
    by_id: dict[str, dict[str, Any]] = {}

    for q in GALAXY_QUERIES:
        for page in range(1, max_pages + 1):
            params = urllib.parse.urlencode({"q": q, "page": str(page), "page_size": "50"})
            url = f"https://toolshed.g2.bx.psu.edu/api/repositories?{params}"
            try:
                data = http_get_json(url, timeout=20, retries=2)
            except Exception as e:
                print(f"  [galaxy] warn q={q!r} p={page}: {e}", flush=True)
                break

            hits = data.get("hits") or []
            if not hits:
                break

            for hit in hits:
                repo = hit.get("repository") if isinstance(hit, dict) else None
                if not isinstance(repo, dict):
                    continue
                name = str(repo.get("name") or "").strip()
                owner = str(repo.get("repo_owner_username") or "toolshed").strip()
                desc = clean_html(repo.get("description") or "", max_len=280)
                long_desc = clean_html(repo.get("long_description") or "", max_len=400)
                full_desc = desc if len(desc) >= 24 else (long_desc or desc)
                if not name:
                    continue

                if not is_clean_chemistry(name, f"{desc} {long_desc}", [q], strict_title_or_desc=True):
                    continue

                homepage = str(repo.get("homepage_url") or "").strip()
                remote_url = str(repo.get("remote_repository_url") or "").strip()
                # Avoid collapsing 30 distinct Galaxy wrappers onto one monorepo like bgruening/galaxytools
                gh_url = ""
                cand_gh = extract_github_url(homepage, allow_subpath=False)
                if cand_gh and not any(m in cand_gh.lower() for m in ("galaxytools", "tools-iuc", "galaxy-tools", "/rdkit/rdkit", "/openbabel/openbabel")):
                    gh_url = cand_gh

                key = f"{owner}/{name}".lower()
                pushed = norm_date(repo.get("full_last_updated") or repo.get("last_update"))
                downloads = int(repo.get("times_downloaded") or 0)

                if key not in by_id:
                    by_id[key] = make_record(
                        rec_id=f"galaxy:{key}",
                        full_name=f"galaxy/{owner}/{name}",
                        platform="spectro-dir",
                        source="galaxy",
                        url=f"https://toolshed.g2.bx.psu.edu/view/{owner}/{name}",
                        github_url=gh_url,
                        description=full_desc or f"Galaxy ToolShed chemistry wrapper `{name}` by {owner}.",
                        stars=0,
                        downloads=downloads,
                        language="Python",
                        license_str="",
                        topics=[q, "galaxy", "galaxy-toolshed"],
                        homepage=homepage or remote_url or f"https://toolshed.g2.bx.psu.edu/view/{owner}/{name}",
                        release_tag="",
                        created_at=pushed,
                        pushed_at=pushed,
                        install_cmd=f"shed-tools install --name {name} --owner {owner}",
                        is_peer_reviewed=False,
                    )
                else:
                    by_id[key]["topics"] = norm_topics(by_id[key]["topics"] + [q], limit=10)

            if len(hits) < 50:
                break
            time.sleep(0.2)

    return list(by_id.values())


# ---------------------------------------------------------------------------
# 10. OpenAlex Peer-Reviewed Chemistry Software Articles
# ---------------------------------------------------------------------------

def _reconstruct_abstract(inv_idx: dict[str, list[int]] | None) -> str:
    if not isinstance(inv_idx, dict) or not inv_idx:
        return ""
    pos_map: dict[int, str] = {}
    for word, positions in inv_idx.items():
        if not isinstance(positions, list):
            continue
        for p in positions:
            if isinstance(p, int) and p < 1200:
                pos_map[p] = word
    if not pos_map:
        return ""
    return " ".join(pos_map[p] for p in sorted(pos_map))


_SOFTWARE_PAPER_RE = re.compile(
    r"\b("
    r"software|package|toolkit|library|program|codebase|open[- ]source|"
    r"github\.com|gitlab\.com|web[- ]server|web application|desktop application|"
    r"python\s+(?:package|library|toolkit|module)|r\s+package|julia\s+package|"
    r"c\+\+\s+library|rust\s+crate|command[- ]line\s+tool|benchmark\s+suite|"
    r"database|repository|plugin|workflow\s+engine|simulator|solver"
    r")\b",
    re.I,
)


def crawl_openalex(mode: str) -> list[dict[str, Any]]:
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    select_fields = (
        "id,doi,title,publication_year,publication_date,cited_by_count,"
        "primary_location,keywords,concepts,abstract_inverted_index"
    )

    if mode == "weekly":
        queries = [
            ("jcheminf", "1758-2946", "software OR package OR toolkit OR database OR web server OR open source", "publication_date:desc", 50, False, False),
            ("softwarex", "2352-7110", "chemistry OR spectroscopy OR molecular OR crystal OR catalysis OR electrochemistry OR nmr OR mass spectrometry", "publication_date:desc", 50, True, False),
            ("cpc", "0010-4655", "quantum chemistry OR molecular dynamics OR density functional OR crystal OR spectroscopy", "publication_date:desc", 50, True, False),
            ("jcim", "1549-9596", "open source OR github OR python package OR software OR toolkit OR web server", "publication_date:desc", 50, True, True),
            ("jctc", "1549-9618", "open source OR github OR software package OR code OR library", "publication_date:desc", 50, True, True),
            ("jcc", "0192-8651", "open source OR github OR software OR program OR package", "publication_date:desc", 40, True, True),
            ("digitaldiscovery", "2635-098X", "open source OR github OR python package OR software OR toolkit", "publication_date:desc", 50, True, True),
            ("analchem", "0003-2700", "open source OR github OR python package OR r package OR software", "publication_date:desc", 40, True, True),
        ]
    else:
        queries = [
            ("jcheminf", "1758-2946", "software OR package OR toolkit OR database OR web server OR open source", "cited_by_count:desc", 250, False, False),
            ("jcheminf", "1758-2946", "software OR package OR toolkit OR database OR web server OR open source", "publication_date:desc", 100, False, False),
            ("softwarex", "2352-7110", "chemistry OR spectroscopy OR molecular OR crystal OR catalysis OR electrochemistry OR nmr OR mass spectrometry", "cited_by_count:desc", 250, True, False),
            ("cpc", "0010-4655", "quantum chemistry OR molecular dynamics OR density functional OR crystal OR spectroscopy", "cited_by_count:desc", 250, True, False),
            ("jcim", "1549-9596", "open source OR github OR python package OR software OR toolkit OR web server", "cited_by_count:desc", 150, True, True),
            ("jctc", "1549-9618", "open source OR github OR software package OR code OR library", "cited_by_count:desc", 120, True, True),
            ("jcc", "0192-8651", "open source OR github OR software OR program OR package", "cited_by_count:desc", 100, True, True),
            ("digitaldiscovery", "2635-098X", "open source OR github OR python package OR software OR toolkit", "cited_by_count:desc", 100, True, True),
            ("analchem", "0003-2700", "open source OR github OR python package OR r package OR software", "cited_by_count:desc", 100, True, True),
        ]

    by_work: dict[str, dict[str, Any]] = {}

    for journal_slug, issn, search_q, sort_by, target_n, strict_chem, require_software_signal in queries:
        fetched = 0
        page = 1
        while fetched < target_n:
            per_page = min(200, target_n - fetched)
            qparams: dict[str, str] = {
                "filter": f"primary_location.source.issn:{issn}",
                "search": search_q,
                "sort": sort_by,
                "per-page": str(per_page),
                "page": str(page),
                "select": select_fields,
                "mailto": "openchemindex@users.noreply.github.com",
            }
            auth = {"Authorization": f"Bearer {api_key}"} if api_key else None
            url = f"https://api.openalex.org/works?{urllib.parse.urlencode(qparams)}"
            try:
                data = http_get_json(url, timeout=25, retries=2, headers=auth)
            except Exception as e:
                print(f"  [openalex] warn {journal_slug} p={page}: {e}", flush=True)
                break

            results = data.get("results") or []
            if not results:
                break

            for w in results:
                oa_id = str(w.get("id") or "").strip()
                short_id = oa_id.rsplit("/", 1)[-1] if oa_id else ""
                title = clean_title(w.get("title") or "", max_len=82)
                if not short_id or not title:
                    continue

                abstract = _reconstruct_abstract(w.get("abstract_inverted_index"))
                kw_list = [
                    str(k.get("display_name") or "")
                    for k in (w.get("keywords") or [])
                    if isinstance(k, dict) and k.get("display_name")
                ]
                concept_list = [
                    str(c.get("display_name") or "")
                    for c in (w.get("concepts") or [])
                    if isinstance(c, dict) and float(c.get("score") or 0) >= 0.35 and c.get("display_name")
                ]

                if require_software_signal and not _SOFTWARE_PAPER_RE.search(f"{title} {abstract}"):
                    continue

                # Strict chemistry check on general/broad journals to reject LIGO, HEP, plasma, CFD, astrophysics, wet-lab noise
                if strict_chem:
                    if not is_clean_chemistry(title, abstract, kw_list + concept_list[:5], strict_title_or_desc=True):
                        continue
                    if not _CHEM_STRONG_RE.search(title):
                        distinct_hits = set(m.lower() for m in _CHEM_STRONG_RE.findall(f"{title} {abstract}"))
                        if len(distinct_hits) < 2:
                            continue
                else:
                    low_t = title.lower()
                    if any(low_t.startswith(p) for p in ("erratum:", "correction:", "retraction:", "editorial:")):
                        continue

                doi_url = str(w.get("doi") or "").strip()
                ploc = w.get("primary_location") or {}
                landing = str(ploc.get("landing_page_url") or "").strip() if isinstance(ploc, dict) else ""
                oa_lic = str(ploc.get("license") or "").strip() if isinstance(ploc, dict) else ""
                if not doi_url and landing:
                    doi_url = landing
                if not doi_url:
                    doi_url = oa_id

                doi_clean = extract_doi(doi_url)

                gh_url = extract_github_url(abstract, landing)
                gitlab_m = _GITLAB_URL_RE.search(abstract) if abstract else None
                code_home = gh_url or (gitlab_m.group(0) if gitlab_m else "")

                cites = int(w.get("cited_by_count") or 0)
                pub_date = norm_date(w.get("publication_date") or w.get("publication_year"))
                journal_label = {
                    "jcheminf": "Journal of Cheminformatics",
                    "softwarex": "SoftwareX",
                    "cpc": "Computer Physics Communications",
                    "jcim": "Journal of Chemical Information and Modeling",
                    "jctc": "Journal of Chemical Theory and Computation",
                    "jcc": "Journal of Computational Chemistry",
                    "digitaldiscovery": "Digital Discovery",
                    "analchem": "Analytical Chemistry",
                }[journal_slug]

                desc = clean_html(abstract, max_len=400) if abstract else f"Peer-reviewed chemistry software article in {journal_label}: {title}"
                topics = [journal_slug, "peer-reviewed"] + kw_list[:5] + concept_list[:4]
                inferred_lang = infer_lang_from_text(f"{title} {abstract}")

                if short_id not in by_work:
                    by_work[short_id] = make_record(
                        rec_id=f"openalex:{short_id}",
                        full_name=f"{journal_slug}/{title}",
                        platform="journals",
                        source="openalex",
                        url=doi_url,
                        github_url=gh_url,
                        description=desc,
                        stars=cites,
                        downloads=0,
                        language=inferred_lang,
                        license_str=oa_lic,
                        topics=topics,
                        homepage=code_home or landing or doi_url,
                        release_tag=str(w.get("publication_year") or ""),
                        created_at=pub_date,
                        pushed_at=pub_date,
                        install_cmd=f"DOI: {doi_clean}" if doi_clean else "",
                        is_peer_reviewed=True,
                    )

            fetched += len(results)
            if len(results) < per_page:
                break
            page += 1
            time.sleep(0.25)

    return list(by_work.values())


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

CONNECTORS = [
    ("zenodo", crawl_zenodo),
    ("figshare", crawl_figshare),
    ("huggingface", crawl_huggingface),
    ("biotools", crawl_biotools),
    ("rsd", crawl_rsd),
    ("aiida", crawl_aiida),
    ("msutils", crawl_msutils),
    ("nmrbox", crawl_nmrbox),
    ("galaxy", crawl_galaxy),
    ("openalex", crawl_openalex),
]


def _run_connector(name: str, fn: Any, mode: str) -> tuple[str, list[dict[str, Any]], float, str]:
    t0 = time.monotonic()
    try:
        recs = fn(mode)
        dt = time.monotonic() - t0
        print(f"[done] {name:<12} -> {len(recs):>4} records ({dt:.1f}s)", flush=True)
        return name, recs, dt, ""
    except Exception as e:
        dt = time.monotonic() - t0
        print(f"[FAIL] {name:<12} -> 0 records ({dt:.1f}s): {type(e).__name__}: {e}", flush=True)
        return name, [], dt, f"{type(e).__name__}: {e}"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Crawl science archives, AI hubs, directories, and peer-reviewed journals for OpenChemIndex."
    )
    parser.add_argument("--mode", choices=["full", "weekly"], default="full")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--sources",
        type=str,
        default="",
        help="Optional comma-separated subset of sources to run (default: all 10).",
    )
    args = parser.parse_args()

    selected = {s.strip().lower() for s in args.sources.split(",") if s.strip()} if args.sources else None
    active = [(n, fn) for n, fn in CONNECTORS if selected is None or n in selected]
    if not active:
        print("No matching sources selected.", file=sys.stderr)
        return 1

    print(
        f"OpenChemIndex crawl_science_ai.py starting (mode={args.mode}, sources={len(active)}) "
        f"at {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%SZ')}",
        flush=True,
    )
    t_start = time.monotonic()

    results_by_source: dict[str, list[dict[str, Any]]] = {}
    errors: dict[str, str] = {}

    # Run independent hosts concurrently (one worker per source, zero parallel hits to the same host)
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(active))) as pool:
        futs = [pool.submit(_run_connector, name, fn, args.mode) for name, fn in active]
        for fut in concurrent.futures.as_completed(futs):
            name, recs, _dt, err = fut.result()
            results_by_source[name] = recs
            if err:
                errors[name] = err

    # Deterministic ordering & global ID deduplication
    all_records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    per_source_counts: dict[str, int] = {}
    github_linked = 0

    for name, _ in active:
        recs = results_by_source.get(name, [])
        kept = 0
        for rec in recs:
            rid = rec.get("id")
            if not rid or rid in seen_ids or not rec.get("url") or not rec.get("full_name"):
                continue
            seen_ids.add(rid)
            all_records.append(rec)
            kept += 1
            if rec.get("github_url"):
                github_linked += 1
        per_source_counts[name] = kept

    # Atomic write
    write_json_atomic(args.out, all_records, compact=True)

    elapsed = time.monotonic() - t_start
    size_mb = args.out.stat().st_size / (1024 * 1024)
    print("\n=== crawl_science_ai.py Summary ===", flush=True)
    for name, cnt in per_source_counts.items():
        err_note = f"  [ERR: {errors[name]}]" if name in errors else ""
        print(f"  {name:<12}: {cnt:>5}{err_note}", flush=True)
    print(f"  TOTAL       : {len(all_records):>5} records ({github_linked} with github_url)", flush=True)
    print(f"  Output      : {args.out} ({size_mb:.2f} MB) in {elapsed:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
