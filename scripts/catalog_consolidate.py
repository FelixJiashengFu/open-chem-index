"""
Tool-level consolidation for the merged OpenChemIndex catalog.

`merge_all_platforms.py` already folds an external record into a GitHub repository when the record
*links* to it. Registries often do not: conda-forge, Debian, bio.tools and Galaxy name a homepage or
nothing at all, so RDKit was listed as four tools and 129 personal forks of OpenMolcas as 129 tools.
This pass runs after every merge, on every record, and keeps one card per tool:

  1. noise_reason             Hugging Face hits that only match an account name ("RamAnanth1" is not
                              Raman spectroscopy), quantised re-uploads, personal profile pages
  2. drop_unofficial_copies   same-description forks/mirrors of a stronger repository
  3. collapse_model_families  checkpoints/subsets of one Hugging Face release -> its best-known member
  4. fold_aliases             curated duplicates from data/tool_aliases.json
  5. fold_packages            registry listings of one tool -> `packages` of its canonical card
  6. collapse_maven_modules   the 38 artifacts of one Maven group -> one listing

Every rule needs evidence beyond an equal name; ambiguous homonyms are left alone.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from normalizers import extract_github_slug, normalize_homepage, normalize_url
from taxonomy import SOURCE_BIT

PEER_REVIEWED_FLAG = 8
ALIASES_PATH = Path(__file__).resolve().parents[1] / "data" / "tool_aliases.json"

# Lower rank = more canonical home for a tool.
_PLATFORM_RANK = {
    "github": 0, "gitlab": 1, "cran-bioc": 2, "academic-web": 3, "sourceforge": 4, "julia-matlab": 5,
    "conda-pypi": 6, "biotools-rsd": 7, "spectro-dir": 8, "maven": 9,
}
# Registries and directories that *list* a tool made elsewhere.
FOLDABLE_PLATFORMS = {"sourceforge", "julia-matlab", "conda-pypi", "biotools-rsd", "spectro-dir", "maven"}

_REGISTRY_LABELS = (
    ("conda-forge:", "conda-forge"), ("bioconda:", "Bioconda"), ("pypi:", "PyPI"), ("debichem:", "Debian"),
    ("spack:", "Spack"), ("biotools", "bio.tools"), ("galaxy/", "Galaxy ToolShed"), ("julia:", "JuliaHub"),
    ("matlab:", "MATLAB File Exchange"), ("maven:", "Maven Central"), ("sf:", "SourceForge"),
    ("ms-utils/", "ms-utils.org"), ("nmrbox", "NMRbox"), ("aiida", "AiiDA registry"), ("rsd", "Research Software Directory"),
    ("academic:", "Official site"), ("gitlab", "GitLab"), ("cran:", "CRAN"), ("bioc:", "Bioconductor"), ("bioconductor:", "Bioconductor"),
)
_PLATFORM_LABELS = {
    "sourceforge": "SourceForge", "julia-matlab": "Julia / MATLAB", "conda-pypi": "Conda / PyPI",
    "biotools-rsd": "bio.tools / RSD", "spectro-dir": "Directory", "maven": "Maven Central",
}

# Words too common in this catalog to prove that two records are the same tool.
_WEAK_WORDS = {
    "chemistry", "chemical", "chemicals", "molecular", "molecule", "molecules", "structure", "structures",
    "computational", "scientific", "software", "package", "packages", "library", "python", "program",
    "programs", "source", "toolkit", "tools", "using", "based", "data", "analysis", "various", "debian",
    "packaging", "debichem", "conda", "bioconda", "biotools", "galaxy", "module", "modules", "project",
    "simple", "simulation", "simulations", "calculation", "calculations", "method", "methods", "model",
    "models", "which", "their", "these", "other", "files", "format", "support", "provides", "including",
    "development", "implementation", "framework", "github", "https", "bioinformatics", "biology", "science",
}

# Names that say nothing about which tool this is.
_GENERIC_KEYS = {
    "core", "common", "utils", "util", "client", "server", "data", "model", "models", "tools", "tool", "test",
    "tests", "docs", "examples", "example", "chemistry", "chem", "molecule", "molecules", "website", "plugin",
    "library", "package", "packages", "science", "base", "main", "code", "scripts", "analysis",
}
# A name made only of these words ("Molecular-Dynamics-Simulation") is a topic, not a tool.
_TOPIC_WORDS = {
    "molecular", "molecule", "molecules", "dynamics", "simulation", "simulations", "simulator", "periodic", "table",
    "calculator", "chemistry", "chemical", "chem", "structure", "structures", "viewer", "spectra", "spectrum",
    "analysis", "analyzer", "docking", "drug", "discovery", "quantum", "toolkit", "tools", "kinetics", "reaction",
    "reactions", "mass", "spectrometry", "spectroscopy", "battery", "crystal", "energy", "force", "field", "machine",
    "learning", "nmr", "ms", "md", "dft", "data", "processing", "gaussian", "potential", "python", "py", "app", "web",
    "atom", "atoms", "atomic", "design", "generation", "generator", "prediction", "model", "models", "library", "thermo",
}
# Accounts that republish other people's models in quantised formats.
_REQUANTISERS = {
    "mradermacher", "richarderkhov", "bartowski", "thebloke", "quantfactory", "introvoyz041", "tensorblock",
    "lmstudio-community", "unsloth", "second-state", "devquasar",
}
# Research accounts whose name contains the keyword on purpose.
_TOPICAL_ACCOUNTS = {"batterydata"}


def tool_key(full_name: str) -> str:
    """'conda-forge:open-babel', 'biotools/Open Babel', 'openbabel/openbabel' -> 'openbabel'."""
    tail = (full_name or "").split("/")[-1].split(":")[-1].lower()
    # Keep ".jl": ASE.jl is a binding for ase, not the same tool.
    return re.sub(r"[^a-z0-9]", "", tail)


def _is_topic_name(full_name: str) -> bool:
    tail = (full_name or "").split("/")[-1].split(":")[-1]
    words = re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", tail).lower())
    return bool(words) and all(w in _TOPIC_WORDS or w in _GENERIC_KEYS for w in words)


def _norm_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def _words(rec: dict[str, Any], key: str) -> set[str]:
    text = f"{rec.get('desc') or ''} {' '.join(rec.get('topics') or [])}".lower()
    return {w for w in re.findall(r"[a-z]{5,}", text) if w not in _WEAK_WORDS and w != key}


def _listing_words(rec: dict[str, Any], key: str) -> set[str]:
    """Words a registry listing says about itself. Conda and PyPI listings carry no topics of their own:
    the crawler writes its search label there ("quantum-chemistry" on the task scheduler conda-forge:orca),
    which says nothing about which tool it is. bio.tools topics are curated EDAM terms and count."""
    if rec.get("platform") == "conda-pypi":
        text = (rec.get("desc") or "").lower()
        return {w for w in re.findall(r"[a-z]{5,}", text) if w not in _WEAK_WORDS and w != key}
    return _words(rec, key)


def _upstream_slug(rec: dict[str, Any]) -> str:
    for link in (rec.get("homepage"), rec.get("url")):
        slug = extract_github_slug(link or "")
        if slug:
            return slug.lower()
    return ""


def _conflicting_upstream(rec: dict[str, Any], home: dict[str, Any]) -> bool:
    """The listing points at a GitHub repository other than the candidate home: a different tool."""
    slug = _upstream_slug(rec)
    home_slugs = {s for s in (
        str(home.get("full_name") or "").lower() if (home.get("platform") or "github") == "github" else "",
        _upstream_slug(home),
    ) if s}
    if not slug or not home_slugs or slug in home_slugs:
        return False
    # A repository renamed or moved upstream keeps a related name (arose/nglview -> nglviewer/nglview).
    name = _norm_text(slug.split("/")[-1])
    return not any(
        name and (name in _norm_text(h.split("/")[-1]) or _norm_text(h.split("/")[-1]) in name) for h in home_slugs
    )


def _owner_matches(rec: dict[str, Any], key: str) -> bool:
    name = str(rec.get("full_name") or "").split(":", 1)[-1]
    owner = _norm_text(name.rpartition("/")[0])
    return bool(owner) and (key in owner or (len(owner) >= 4 and owner in key))


def _has_source(rec: dict[str, Any], source: str) -> bool:
    return bool(int(rec.get("src_mask") or 0) & SOURCE_BIT[source])


def _is_strong_home(rec: dict[str, Any], key: str) -> bool:
    """A record that can own a tool name: not a random fork that happens to be called 'gromacs'."""
    plat = rec.get("platform") or "github"
    if plat == "github":
        owner = str(rec.get("full_name") or "").partition("/")[0]
        return (
            _norm_text(owner) == key
            or int(rec.get("stars") or 0) >= 25
            or any(_has_source(rec, s) for s in ("seed", "joss", "org"))
        )
    if plat == "gitlab":
        return _has_source(rec, "seed") or int(rec.get("stars") or 0) >= 5
    return True


def _links_to(rec: dict[str, Any], home: dict[str, Any]) -> bool:
    home_name = str(home.get("full_name") or "").lower()
    if (home.get("platform") or "github") == "github":
        for link in (rec.get("url"), rec.get("homepage")):
            if extract_github_slug(link or "") == home_name:
                return True
    a = normalize_url(normalize_homepage(rec.get("homepage")))
    if not a or a.count("/") < 2:
        return False
    return a in {normalize_url(normalize_homepage(home.get("homepage"))), normalize_url(home.get("url") or "")}


def _match_score(rec: dict[str, Any], home: dict[str, Any], key: str) -> int:
    """0 = no evidence that both records are one tool."""
    if _links_to(rec, home):
        return 100
    if key in _GENERIC_KEYS or _is_topic_name(home["full_name"]) or registry_label(rec) == registry_label(home):
        return 0  # one registry never lists a tool twice under one id: equal names are different tools
    if _conflicting_upstream(rec, home):
        return 0  # conda-forge:orca points at udst/orca, a task scheduler, not the ORCA quantum chemistry program
    shared = len(_listing_words(rec, key) & _words(home, key))
    if len(key) == 3 and shared < 3:  # TPP is both Trans-Proteomic Pipeline and thermal proteome profiling
        return 0
    score = shared
    if len(key) >= 8:
        score += 3
    is_debichem = str(rec.get("full_name") or "").lower().startswith("debichem:")
    if len(key) >= 4 and (shared or is_debichem) and _owner_matches(home, key):
        score += 5
    elif is_debichem and len(key) >= 4 and (home.get("platform") or "github") != "github":
        score += 1  # DebiChem packages chemistry software only
    elif is_debichem and len(key) >= 4 and int(home.get("stars") or 0) >= 100:
        score += 1
    return score


def registry_label(rec: dict[str, Any]) -> str:
    name = str(rec.get("full_name") or "").lower()
    for prefix, label in _REGISTRY_LABELS:
        if name.startswith(prefix):
            return label
    return _PLATFORM_LABELS.get(rec.get("platform") or "", "Registry")


def _package_entry(rec: dict[str, Any]) -> list[str]:
    name = str(rec.get("full_name") or "").split("/")[-1].split(":")[-1]
    cmd = str(rec.get("install_cmd") or "")
    if cmd.startswith(("DOI:", "Download ", "Cite:", "See ")):  # a citation or a link, not something to run
        cmd = ""
    return [registry_label(rec), name, str(rec.get("url") or ""), cmd]


def add_package(home: dict[str, Any], entry: list[str]) -> None:
    packages = home.setdefault("packages", [])
    if entry[2] and all(p[2] != entry[2] for p in packages):
        packages.append(entry)
        packages.sort(key=lambda p: (p[0].lower(), p[1].lower()))


def fold_into(home: dict[str, Any], rec: dict[str, Any], entry: list[str] | None = None) -> None:
    """Move a listing's provenance, peer-review flag and install command onto the tool's card."""
    add_package(home, entry or _package_entry(rec))
    for inherited in rec.get("packages") or []:
        add_package(home, inherited)
    home["src_mask"] = int(home.get("src_mask") or 0) | int(rec.get("src_mask") or 0)
    home["flags"] = int(home.get("flags") or 0) | (int(rec.get("flags") or 0) & PEER_REVIEWED_FLAG)
    home["quality"] = max(float(home.get("quality") or 0), float(rec.get("quality") or 0))
    for field in ("install_cmd", "desc", "license"):
        if not home.get(field) and rec.get(field):
            home[field] = rec[field]


def load_aliases(path: Path = ALIASES_PATH) -> dict[str, str]:
    if not path.exists():
        return {}
    return {k.lower(): v.lower() for k, v in json.loads(path.read_text(encoding="utf-8")).get("aliases", {}).items()}


def fold_aliases(records: list[dict[str, Any]], aliases: dict[str, str]) -> tuple[list[dict[str, Any]], int]:
    by_name = {str(r.get("full_name") or "").lower(): r for r in records}
    removed: set[int] = set()
    for listing, target in aliases.items():
        rec, home = by_name.get(listing), by_name.get(target)
        if rec is None or home is None or rec is home:
            continue
        fold_into(home, rec)
        removed.add(id(rec))
    return [r for r in records if id(r) not in removed], len(removed)


def collapse_maven_modules(records: list[dict[str, Any]], min_size: int = 3) -> tuple[list[dict[str, Any]], int]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        name = str(r.get("full_name") or "")
        if r.get("platform") == "maven" and name.lower().startswith("maven:") and name.count(":") == 2:
            groups[name.split(":")[1].lower()].append(r)
    homes = {
        tool_key(r["full_name"]): r for r in sorted(records, key=lambda r: int(r.get("stars") or 0))
        if (r.get("platform") or "github") == "github" and int(r.get("stars") or 0) >= 25
        and _owner_matches(r, tool_key(r["full_name"]))
    }
    removed: set[int] = set()
    for group_id, modules in groups.items():
        if len(modules) < min_size:
            continue
        project = tool_key(group_id.split(".")[-1])
        first = sorted(modules, key=lambda r: (tool_key(r["full_name"]) != project, "core" not in r["full_name"].lower(), len(r["full_name"]), r["full_name"]))[0]
        listing = ["Maven Central", f"{group_id} ({len(modules)} modules)", f"https://central.sonatype.com/namespace/{group_id}", str(first.get("install_cmd") or "")]
        home = homes.get(project) if project not in _GENERIC_KEYS else None
        keep = home or first
        for r in modules:
            if r is not keep:
                fold_into(keep, r, entry=listing)
                removed.add(id(r))
    return [r for r in records if id(r) not in removed], len(removed)


def fold_packages(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        if (r.get("platform") or "github") in _PLATFORM_RANK:
            k = tool_key(str(r.get("full_name") or ""))
            if len(k) >= 3:
                groups[k].append(r)

    removed: set[int] = set()
    for key, group in groups.items():
        foldable = [r for r in group if r.get("platform") in FOLDABLE_PLATFORMS]
        if not foldable or len(group) < 2:
            continue
        homes = [r for r in group if _is_strong_home(r, key)]
        for rec in sorted(foldable, key=lambda r: -_PLATFORM_RANK[r["platform"]]):
            rank = _PLATFORM_RANK[rec["platform"]]
            candidates = [
                h for h in homes
                if h is not rec and id(h) not in removed
                and (_PLATFORM_RANK[h.get("platform") or "github"], -int(h.get("stars") or 0), h["full_name"].lower())
                < (rank, -int(rec.get("stars") or 0), rec["full_name"].lower())
            ]
            scored = sorted(
                ((_match_score(rec, h, key), -_PLATFORM_RANK[h.get("platform") or "github"], int(h.get("stars") or 0), h)
                 for h in candidates),
                key=lambda t: t[:3], reverse=True,
            )
            scored = [s for s in scored if s[0] > 0]
            if not scored:
                continue
            best = scored[0]
            rivals = [
                s for s in scored[1:]
                if s[0] == best[0] and s[1] == best[1] and s[2] * 10 > best[2]
            ]
            if rivals:  # two comparable projects share the name (SIRIUS the MS tool vs SIRIUS the DFT library)
                continue
            fold_into(home=best[3], rec=rec)
            removed.add(id(rec))
    return [r for r in records if id(r) not in removed], len(removed)


def drop_unofficial_copies(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Forge repositories that repeat a stronger repository's description word for word."""
    by_desc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        if (r.get("platform") or "github") in ("github", "gitlab"):
            d = _norm_text(r.get("desc") or "")
            if len(d) >= 24:
                by_desc[d].append(r)

    dropped: set[int] = set()
    for group in by_desc.values():
        if len(group) < 2:
            continue
        def strength(r: dict[str, Any]) -> tuple[int, int, int]:
            return (int(_has_source(r, "seed")), int(r.get("stars") or 0), int((r.get("platform") or "github") == "github"))
        best = max(group, key=strength)
        best_key = tool_key(best["full_name"])
        for r in group:
            if r is best or _has_source(r, "seed"):
                continue
            stars, top = int(r.get("stars") or 0), int(best.get("stars") or 0)
            clearly_weaker = stars <= 1 or stars * 20 <= top
            same_name = tool_key(r["full_name"]) == best_key
            on_gitlab = r.get("platform") == "gitlab"  # GitLab search returns forks without marking them
            if clearly_weaker and (same_name or (on_gitlab and stars == 0)) and strength(best) > strength(r):
                dropped.add(id(r))
    names = [r["full_name"] for r in records if id(r) in dropped]
    return [r for r in records if id(r) not in dropped], names


_HF_KEYWORD_RE = re.compile(r"\bfor ([\w\- ]+?) \u2014 tags: (.*)$")
_QUANT_RE = re.compile(r"(?:^|[-_./])(?:i1-)?(?:gguf|gptq|awq|exl2|mlx|[48]bit|[48]-bit|q[2-8]_[0k])(?:$|[-_./])", re.I)
_PROFILE_RE = re.compile(
    r"\b(?:profile (?:readme|repo|repository|page)|github profile|my profile|personal (?:web ?)?(?:site|page|website|homepage)|"
    r"personal portfolio|portfolio (?:website|site)|curriculum vitae)\b|\bprofile\b.*\bportfolio\b", re.I,
)
_TITLE_RE = re.compile(r"\b(?:student|undergraduate|researcher|engineer|scientist|professor|ph\.?d)\b", re.I)


# --- Homonyms: a chemistry keyword that means something else in this repository -------------------
_CHEM_CONTEXT_RE = re.compile(
    r"chemi|chemo|molec|quantum chem|computational chem|electronic.structure|\bdft\b|ab.initio|xtb|casscf|faccts|"
    r"spectr|photoelectron|photoemission|peak.?fit|crystal|materials.scien|atomistic|lab automation|"
    r"input[- ]?file|\.inp\b|orca[-_ ]?(?:output|input|parser)|orca[-_]?py\b|\bopi\b|conformer|vibration|solvat|excited.state|interatomic|\bmlips?\b|transition.state|thermochem|geometry.optimi|"
    r"lab(?:oratory)? instrument|qm[-/_ ]?mm|\bbader\b|grimme|gromacs|\borca ?[3-6]\+?\b.*(?:result|output)|nmr", re.I,
)
_HOMONYMS: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
    # reason, keyword that let the record in, what it really is
    ("homonym:xps_laptop", re.compile(r"xps", re.I), re.compile(
        r"\bdell\b|hackintosh|\u9ed1\u82f9\u679c|mac ?os|\bosx\b|ubuntu|linux|nixos|laptop|notebook|dotfiles|open ?core|\bbios\b|"
        r"touchpad|fingerprint|fprint|xps[-_ ]?(?:1[357]z?|9\d{3}|7\d{3})", re.I)),
    ("homonym:orca_software", re.compile(r"(?<![a-z])orca(?![a-z])", re.I), re.compile(
        r"slicer|3d.?print|filament|screen.?reader|accessib|crowd|collision|reciprocal|coding|\bagents?\b|orchestrat|"
        r"vs ?code|\bgit\b|worktree|terminal|plugin|theme|robot|plotly|csv|whale|kafka|kubernetes|oracle|stablecoin|"
        r"defi|solana|rss|notes|workspace|dashboard|whirlpool|bots?\b|launcher|relay|\bide\b|codex|claude|sdk|api client|"
        r"game|music|midi|installer|quota|docker|pathfinding|graphlet|cycling", re.I)),
    ("homonym:topspin_game", re.compile(r"topspin", re.I), re.compile(r"2k25|2k26|cheat|tennis|trainer", re.I)),
    ("homonym:ark_survival", re.compile(r"(?<![a-z])ase(?![a-z])", re.I), re.compile(r"\bark\b|survival", re.I)),
    ("homonym:threat_intel_cif", re.compile(r"cif", re.I), re.compile(
        r"threat|csirt|indicators?\b|intelligence framework", re.I)),
    ("homonym:torrent_combustion", re.compile(r"combustion", re.I), re.compile(r"transmission|torrent", re.I)),
)

# These are checked first: the borrowed word itself ("molecule", "ab initio") looks like chemistry.
_BORROWED_NAMES: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
    ("homonym:ansible_molecule", re.compile(r"molecule", re.I), re.compile(r"\bansible\b", re.I)),
    ("homonym:ab_initio_etl", re.compile(r"\bab[- ]?initio", re.I), re.compile(r"\betl\b|pyspark|databricks|data[- ]migration", re.I)),
)

# Organisations in data/sources_config.json that publish chemistry *and* unrelated software. Being in
# the org is not enough for these: the repository has to say something about science itself.
_MIXED_OWNERS = {
    "osu-nlp-group", "mims-harvard", "future-house", "rohankishore", "emdgroup", "danwbr", "guidepup",
    "csirtgadgets", "vueuse", "cloudalchemy", "felixjiashengfu", "edinburgh-genome-foundry",
}
_SCIENCE_RE = re.compile(
    r"chem|molec|spectr|\bnmr|crystal|materials?\b|\bmofs?\b|mass.spec|protein|\bdrugs?\b|ligand|peptide|thermo|catal|"
    r"reaction|metabol|diffract|therapeu|medicin|biolog|bio(?:med|bank|lab|proc)|atom|orbital|quantum|\bdft\b|vasp|"
    r"dwsim|flowsheet|scien|periodic|baybe|bayesian|proteom|genom|physic|lattice|polymer|electro|battery|parametriz|dispersion|dmrg", re.I,
)

# Fake installers of commercial lab software: brand-new repositories, bought stars, no forks and topics
# stuffed with "-demo", "-pc", "-portable". Linking to them from a catalog would be harmful.
_BAIT_TOPIC_RE = re.compile(r"^portable$|-(?:demo|pc|desktop|installer|portable|download|free|cad|fea|full|crack|20\d\d)$", re.I)


def is_download_bait(rec: dict[str, Any]) -> bool:
    if (rec.get("platform") or "github") != "github":
        return False
    topics = [str(t) for t in (rec.get("topics") or [])]
    return (
        int(rec.get("stars") or 0) >= 30
        and int(rec.get("forks") or 0) <= 1
        and sum(bool(_BAIT_TOPIC_RE.search(t)) for t in topics) >= 2
        and str(rec.get("created_date") or "") >= "2025"
    )


def _full_text(rec: dict[str, Any]) -> str:
    return f"{rec.get('full_name') or ''} {rec.get('desc') or ''} {' '.join(rec.get('topics') or [])}"


def noise_reason(rec: dict[str, Any]) -> str:
    """Reason to drop a record that is not a chemistry tool, model or dataset at all ('' = keep)."""
    name = str(rec.get("full_name") or "")
    desc = str(rec.get("desc") or "")
    if _has_source(rec, "seed"):
        return ""
    if is_download_bait(rec):
        return "download_bait"
    platform = rec.get("platform") or "github"
    if platform in ("github", "gitlab", "conda-pypi", "sourceforge"):
        # Conda/PyPI topics are the crawler's search labels, so they cannot vouch for chemistry.
        text = _full_text({**rec, "topics": []}) if platform == "conda-pypi" else _full_text(rec)
        for reason, keyword, other in _BORROWED_NAMES:
            if keyword.search(text) and other.search(text):
                return reason
        if not _CHEM_CONTEXT_RE.search(text):
            for reason, keyword, other in _HOMONYMS:
                if keyword.search(text) and other.search(text):
                    return reason
            if platform == "conda-pypi" and re.fullmatch(r"(?:[a-z-]+:)?(?:plotly-|r-)?orca(?:_test)?", name, re.I):
                return "homonym:orca_software"
    if platform == "github":
        owner, _, repo = name.partition("/")
        if owner.lower() == "api-evangelist":
            return "api_company_profile"
        if repo.lower() == ".github" or repo.lower().endswith("-feedstock"):
            return "org_plumbing"
        if owner.lower() in _MIXED_OWNERS and not _SCIENCE_RE.search(f"{repo} {desc} {' '.join(rec.get('topics') or [])}"):
            return "off_topic_in_mixed_org"
    if rec.get("platform") == "huggingface":
        path = name.split("/", 1)[1] if name.lower().startswith("hf:") and "/" in name else name
        owner, _, repo = path.rpartition("/")
        if owner.lower() in _REQUANTISERS and _QUANT_RE.search(repo):
            return "hf_quantised_reupload"
        m = _HF_KEYWORD_RE.search(desc)
        if m:
            kw = m.group(1).strip().lower()
            kw_re = re.compile(rf"(?<![a-z]){re.escape(kw).replace('-', '[-_ ]?')}s?(?![a-z])", re.I)
            in_repo = bool(kw_re.search(re.sub(r"([a-z])([A-Z])", r"\1 \2", repo))) or kw in repo.lower() and len(kw) >= 7
            in_tags = bool(kw_re.search(m.group(2)))
            in_owner = kw in owner.lower() and not kw_re.search(owner)
            if in_owner and not in_repo and not in_tags and owner.lower() not in _TOPICAL_ACCOUNTS:
                return "hf_account_name_match"
            if kw == "raman" and re.search(r"raman[vaj]|ramanujan", path, re.I) and not in_tags and not kw_re.search(repo):
                return "hf_account_name_match"
    if (rec.get("platform") or "github") == "github":
        owner, _, repo = name.partition("/")
        stars = int(rec.get("stars") or 0)
        is_profile = owner.lower() == repo.lower()
        if is_profile and stars < 25 and (_PROFILE_RE.search(desc) or (_TITLE_RE.search(desc) and not _has_source(rec, "org"))):
            return "profile_page"
        if repo.lower() == f"{owner.lower()}.github.io" and stars < 10 and _PROFILE_RE.search(desc):
            return "profile_page"
    return ""


def _family_stem(repo: str) -> str:
    s = re.sub(r"[-_.]?(?:step|epoch|ckpt|checkpoint|best|v|bs|lr|seed|fold|shard)[-_]?\d*", " ", repo.lower())
    s = re.sub(r"\d+(?:\.\d+)?(?:[kmb]|bit)?", " ", s)
    s = re.sub(r"[0-9a-f]{8,}", " ", s)
    return " ".join(re.findall(r"[a-z]+", s)[:3])


def collapse_model_families(records: list[dict[str, Any]], min_size: int = 4) -> tuple[list[dict[str, Any]], int]:
    """One owner publishing >= min_size near-identical checkpoints or subsets -> keep the best-known one."""
    fam: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        if r.get("platform") != "huggingface" or _has_source(r, "seed"):
            continue
        name = str(r.get("full_name") or "")
        kind, _, path = name.partition("/")
        owner, _, repo = path.partition("/")
        stem = _family_stem(repo)
        if stem:
            fam[(kind, owner.lower(), stem)].append(r)
    removed: set[int] = set()
    for group in fam.values():
        if len(group) < min_size:
            continue
        group.sort(key=lambda r: (-int(r.get("stars") or 0), -float(r.get("quality") or 0), len(r["full_name"]), r["full_name"].lower()))
        keep = group[0]
        keep["desc"] = f"{re.sub(r' [(]\+\d+ related uploads by the same author[)]$', '', keep.get('desc') or '')[:190]} (+{len(group) - 1} related uploads by the same author)"
        removed.update(id(r) for r in group[1:])
    return [r for r in records if id(r) not in removed], len(removed)


_NPM_CMD_RE = re.compile(r"^npm install (@[a-z0-9._-]+/)?([a-z0-9._-]+)$", re.I)


def _name_tokens(text: str) -> set[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower()
    return {t for t in re.split(r"[^a-z0-9]+", text) if len(t) >= 3}


def npm_claim_is_unrelated(full_name: str, install_cmd: str) -> bool:
    """An npm package may name any repository in its metadata; 'npm install debugdebug' was RDKit's
    install command. Trust a claim only when the package is published under the owner's scope or its
    name shares something with the repository."""
    m = _NPM_CMD_RE.match(install_cmd or "")
    if not m or "/" not in full_name:
        return False
    scope, pkg = (m.group(1) or "").strip("@/").lower(), m.group(2).lower()
    owner, _, repo = full_name.partition("/")
    o, r, p = _norm_text(owner), _norm_text(repo), _norm_text(pkg)
    if scope and (_norm_text(scope) in (o, r) or o in _norm_text(scope)):
        return False
    if p and (p in r or r in p or (len(p) >= 5 and len(r) >= 5 and p[:5] == r[:5]) or (len(o) >= 4 and o in p)):
        return False
    return not (_name_tokens(pkg) & (_name_tokens(repo) | _name_tokens(owner)))


def drop_unrelated_npm_claims(records: list[dict[str, Any]]) -> list[str]:
    dropped = []
    for r in records:
        if (r.get("platform") or "github") == "github" and npm_claim_is_unrelated(str(r.get("full_name") or ""), str(r.get("install_cmd") or "")):
            dropped.append(f"{r['full_name']}: {r['install_cmd']}")
            r["install_cmd"] = ""
    return dropped


def consolidate_catalog(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    reasons: dict[str, int] = {}
    kept = []
    for r in records:
        why = noise_reason(r)
        if why:
            reasons[why] = reasons.get(why, 0) + 1
        else:
            kept.append(r)
    kept, copies = drop_unofficial_copies(kept)
    kept, families = collapse_model_families(kept)
    kept, maven = collapse_maven_modules(kept)
    kept, aliased = fold_aliases(kept, load_aliases())
    kept, folded = fold_packages(kept)
    bad_installs = drop_unrelated_npm_claims(kept)
    return kept, {
        "unrelated_npm_installs": len(bad_installs), "unrelated_npm_samples": bad_installs[:12],
        "noise": reasons, "unofficial_copies": len(copies), "copy_samples": copies[:12],
        "model_family_members": families, "packages_folded": folded + aliased, "maven_modules": maven,
    }
