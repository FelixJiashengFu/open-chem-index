"""
OpenChemIndex v2.0 Multi-Platform Merger & Catalog Builder.

Preserves all verified GitHub repositories from public/data/repos.json (and any
snapshotted non-GitHub records on weekly runs), merges external platform crawls:
  - .cache/ext_forges_pkgs.json   (GitLab, Bitbucket, SourceForge, Codeberg, Conda, CRAN, Bioc, Maven)
  - .cache/ext_ecosystems.json    (PyPI, Julia, MATLAB, DebiChem, Spack)
  - .cache/ext_science_ai.json    (Zenodo, Figshare, Hugging Face, bio.tools, RSD, AiiDA, ms-utils, NMRbox, Galaxy, OpenAlex)
  - .cache/ext_pkg_installs.json  (Optional GitHub slug -> crates/npm install command map)
  - data/non_github_seeds.json    (Curated landmark non-GitHub chemistry software)

Performs smart cross-platform deduplication:
  1. External records linking to an existing github.com/owner/repo enrich that GitHub
     record (srcMask, homepage, installCmd, peer-reviewed flag, topics) instead of duplicating.
  2. Standalone non-GitHub records deduplicate by normalized canonical URL / (platform, id) /
     DOI / unique homepage, pass scripts/taxonomy.py multi-platform relevance + classification +
     0..100 quality scoring, and are emitted as first-class records in v2 public/data/*.json.

Usage:
  python -u scripts/merge_all_platforms.py --mode full
  python -u scripts/merge_all_platforms.py --mode weekly --reclassify
"""

from __future__ import annotations

import argparse
import json
import math
import re
import socket
import sys
import urllib.parse
from datetime import datetime, timedelta, timezone
from itertools import islice
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
STATE_DIR = DATA_DIR / "state"
PUBLIC_DATA_DIR = ROOT_DIR / "public" / "data"
CACHE_DIR = ROOT_DIR / ".cache"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_consolidate import add_package, consolidate_catalog  # noqa: E402
from http_utils import write_json_atomic  # noqa: E402
from journal_consolidate import consolidate_journal_records  # noqa: E402
from normalizers import (  # noqa: E402
    extract_doi,
    extract_github_slug,
    normalize_homepage,
    normalize_language,
    normalize_license,
    normalize_url,
    sanitize_install_cmd,
)
from taxonomy import (  # noqa: E402
    DOMAINS,
    DOMAIN_INDEX,
    PLATFORMS,
    PLATFORM_INDEX,
    SOURCES,
    SOURCE_BIT,
    SUBCATEGORY_INDEX,
    SUBCATEGORY_LIST,
    classify_repo,
    compute_quality_and_flags,
    days_since,
    normalize_platform,
    normalize_source,
    score_chemistry_relevance,
)

_BAD_SAFE_URL_RE = re.compile(r"[\s\"'`{}\[\]\\\x00-\x1f\x7f]")
_SAFE_URL_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
_SAFE_URL_TRAILING_RE = re.compile(r"[),.;]+$")


def _is_safe_http_url(raw: str | None) -> bool:
    """Mirror src/data/safeUrl.ts safeHttpUrl() so validHomepagePct matches hydrated repos."""
    if not raw:
        return False
    trimmed = raw.strip()
    if not trimmed or trimmed.startswith("//") or _BAD_SAFE_URL_RE.search(trimmed):
        return False
    trimmed = _SAFE_URL_TRAILING_RE.sub("", trimmed)
    candidate = trimmed if _SAFE_URL_SCHEME_RE.match(trimmed) else "https://" + trimmed.lstrip("/")
    try:
        u = urllib.parse.urlsplit(candidate)
        if u.scheme.lower() not in ("http", "https"):
            return False
        if u.username or u.password:
            return False
        host = (u.hostname or "").lower()
        if not host or "<" in host or ">" in host or ("." not in host and host != "localhost"):
            return False
        host.encode("idna")
        # WHATWG URL: a host whose last non-empty label is numeric is parsed as IPv4 (including shorthand).
        labels = [lbl for lbl in host.split(".") if lbl]
        if labels and (labels[-1].isdigit() or labels[-1].startswith("0x")):
            socket.inet_aton(host)
        return True
    except Exception:
        return False


def compute_insights_analytics(verified_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Precompute the 15 static InsightsView metrics from verified catalog records."""
    n = len(verified_records)
    gh_stars: list[int] = []
    bins = [0] * 10
    qualities: list[float] = []
    q_sum = 0.0

    licensed_count = 0
    identified_lang_count = 0
    valid_homepage_count = 0
    multi_channel_count = 0
    beyond_github_count = 0
    active365_count = 0

    for r in verified_records:
        is_non_github = bool((int(r.get("flags", 0)) & 32) or int(r.get("platform_idx", 0)) != 0)
        if not is_non_github:
            gh_stars.append(int(r.get("stars", 0)))
        else:
            beyond_github_count += 1

        q = round(float(r.get("quality", 0.0)), 1)
        qualities.append(q)
        q_sum += q
        b = min(9, max(0, math.floor(q / 10.0)))
        bins[b] += 1

        lic = str(r.get("license") or "")
        if lic and lic != "Unspecified":
            licensed_count += 1
        lang = str(r.get("language") or "Other")
        if lang and lang != "Other":
            identified_lang_count += 1
        if _is_safe_http_url(str(r.get("homepage") or "")):
            valid_homepage_count += 1
        m = int(r.get("src_mask", 0))
        if m != 0 and (m & (m - 1)) != 0:
            multi_channel_count += 1
        if int(r.get("pushed_days", 9999)) <= 365:
            active365_count += 1

    gh_stars.sort()
    n_gh = len(gh_stars)
    total_stars = sum(gh_stars)
    weighted_sum = 0
    niche_count = 0
    for i, s in enumerate(gh_stars):
        weighted_sum += (2 * (i + 1) - n_gh - 1) * s
        if s < 60:
            niche_count += 1

    gini = weighted_sum / (n_gh * total_stars) if (n_gh > 0 and total_stars > 0) else 0.0
    top1_count = max(1, math.floor(n_gh * 0.01))
    top1_stars = sum(gh_stars[max(0, n_gh - top1_count) :])
    top1_share = (top1_stars / total_stars) * 100.0 if total_stars > 0 else 0.0
    niche_pct = (niche_count / n_gh) * 100.0 if n_gh > 0 else 0.0

    lorenz_pts: list[list[float]] = [[0, 0]]
    if n_gh > 0 and total_stars > 0:
        running = 0
        samples = 25
        next_step = 1
        for i, s in enumerate(gh_stars):
            running += s
            frac_x = (i + 1) / n_gh
            if frac_x >= next_step / samples or i == n_gh - 1:
                lorenz_pts.append([frac_x, running / total_stars])
                next_step += 1
    else:
        lorenz_pts.append([1, 1])

    qualities.sort()
    mean_q = q_sum / n if n > 0 else 0.0
    median_q = qualities[n // 2] if n > 0 else 0.0
    max_bin = max(1, *bins)
    denom = max(1, n)

    return {
        "gini": gini,
        "top1Share": top1_share,
        "nichePct": niche_pct,
        "lorenzPts": lorenz_pts,
        "bins": bins,
        "maxBin": max_bin,
        "meanQ": mean_q,
        "medianQ": median_q,
        "licensedPct": (licensed_count / denom) * 100.0,
        "identifiedLangPct": (identified_lang_count / denom) * 100.0,
        "validHomepagePct": (valid_homepage_count / denom) * 100.0,
        "multiChannelPct": (multi_channel_count / denom) * 100.0,
        "beyondGithubPct": (beyond_github_count / denom) * 100.0,
        "active365Pct": (active365_count / denom) * 100.0,
    }


V2_FIELDS = [
    "fullName", "desc", "stars", "forks", "langIdx", "licIdx",
    "pushedDays", "createdDate", "flags", "primaryDomIdx", "domMask",
    "subIdxs", "srcMask", "topics", "homepage", "releaseTag",
    "starsDelta", "quality", "platformIdx", "url", "installCmd",
]

TOP_SHARD_LIMIT = 200


def decode_row_topics(
    raw_topics: Any,
    topics_vocab: list[str] | None = None,
) -> list[str]:
    """Decode column 13 (`topics`) from either topicsVocab integer indices or raw string lists."""
    if not isinstance(raw_topics, list) or not raw_topics:
        return []
    if isinstance(topics_vocab, list):
        vocab_len = len(topics_vocab)
        out: list[str] = []
        for item in raw_topics:
            if isinstance(item, int) and not isinstance(item, bool):
                if 0 <= item < vocab_len and isinstance(topics_vocab[item], str):
                    out.append(topics_vocab[item])
            elif isinstance(item, str):
                out.append(item)
        return out
    return [str(t) for t in raw_topics if t is not None]


def build_topics_vocab(rows: list[list[Any]], topics_col: int = 13) -> tuple[list[str], dict[str, int]]:
    """Build a frequency-sorted topicsVocab list (descending frequency, lexicographic tie-break)."""
    counts: dict[str, int] = {}
    for row in rows:
        if len(row) > topics_col and isinstance(row[topics_col], list):
            for term in row[topics_col]:
                s = str(term)
                counts[s] = counts.get(s, 0) + 1
    vocab = [term for term, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    vocab_idx = {term: idx for idx, term in enumerate(vocab)}
    return vocab, vocab_idx


def encode_topics_for_repos_json(
    rows: list[list[Any]],
    topics_col: int = 13,
) -> tuple[list[str], list[list[Any]]]:
    """Return (topics_vocab, indexed_rows) without mutating the caller's raw-topic rows."""
    vocab, vocab_idx = build_topics_vocab(rows, topics_col=topics_col)
    indexed_rows: list[list[Any]] = []
    for row in rows:
        encoded = list(row)
        if len(encoded) > topics_col and isinstance(encoded[topics_col], list):
            encoded[topics_col] = [vocab_idx[str(t)] for t in encoded[topics_col]]
        indexed_rows.append(encoded)
    return vocab, indexed_rows


def build_top_rows_shard(
    rows: list[list[Any]],
    fields: list[str] = V2_FIELDS,
    limit: int = TOP_SHARD_LIMIT,
    *,
    generated_at: str = "",
    translations: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Return the first `limit` non-archived v2 rows in the exact pre-sorted catalog order."""
    top_rows = list(islice((row for row in rows if (int(row[8]) & 1) == 0), limit))
    names = [str(row[0]).lower() for row in top_rows]
    translations = translations or {}
    return {
        "v": 2,
        "generated_at": generated_at,
        "descZhMap": {key: translations[key] for key in names if key in translations},
        "fields": list(fields),
        "rows": top_rows,
    }

_GENERIC_HOMEPAGE_HOSTS = {
    "github.com", "gitlab.com", "bitbucket.org", "codeberg.org",
    "cran.r-project.org", "bioconductor.org", "pypi.org", "anaconda.org",
    "zenodo.org", "figshare.com", "huggingface.co", "sourceforge.net",
    "bio.tools", "doi.org", "dx.doi.org", "central.sonatype.com",
    "search.maven.org", "juliahub.com", "www.mathworks.com", "mathworks.com",
    "crates.io", "npmjs.com", "salsa.debian.org", "packages.spack.io",
    "arxiv.org", "sciencedirect.com", "springer.com", "nature.com",
    "onlinelibrary.wiley.com", "pubs.acs.org", "pubs.rsc.org",
    "joss.theoj.org", "readthedocs.io", "github.io",
}


def _homepage_dedup_key(raw_homepage: str | None) -> str:
    hp = normalize_homepage(raw_homepage)
    if not hp:
        return ""
    norm = normalize_url(hp)
    try:
        host = urllib.parse.urlparse(norm).netloc.lower()
    except Exception:
        return ""
    if not host or host in _GENERIC_HOMEPAGE_HOSTS or host.endswith(".github.io") or host.endswith(".readthedocs.io"):
        return ""
    return norm


def prefer_install_cmd(existing: str, incoming: str) -> str:
    existing = sanitize_install_cmd(existing)
    incoming = sanitize_install_cmd(incoming)
    if not incoming:
        return existing
    if not existing:
        return incoming
    # Prefer executable package manager commands over plain DOI strings
    if existing.startswith("DOI:") and not incoming.startswith("DOI:"):
        return incoming
    if existing.startswith("git clone") and (
        incoming.startswith(("conda ", "pip ", "install.packages", "BiocManager::", "julia ", "cargo ", "npm "))
    ):
        return incoming
    return existing


def infer_install_cmd(rec: dict[str, Any], platform: str, url: str) -> str:
    cmd = sanitize_install_cmd(rec.get("install_cmd"))
    if cmd:
        return cmd
    if platform == "gitlab" and url.startswith("https://") and "/projects/" not in url:
        clean = url.rstrip("/")
        if not clean.endswith(".git"):
            clean += ".git"
        return sanitize_install_cmd(f"git clone {clean}")
    return ""


def _load_existing_catalog(
    meta_path: Path,
    repos_path: Path,
    changelog_path: Path | None,
    only_github: bool = False,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """
    Load already-verified records from a public/data/{meta,repos}.json pair.
    Returns (github_records_by_slug_lower, non_github_records_by_norm_url_or_key).
    """
    github_records: dict[str, dict[str, Any]] = {}
    non_github_records: dict[str, dict[str, Any]] = {}

    if not (meta_path.exists() and repos_path.exists()):
        return github_records, non_github_records

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    raw = json.loads(repos_path.read_text(encoding="utf-8"))
    rows = raw.get("rows") or []
    topics_vocab = raw.get("topicsVocab") if isinstance(raw.get("topicsVocab"), list) else None

    langs = [entry["name"] for entry in (meta.get("languages") or [])]
    lics = [entry["name"] for entry in (meta.get("licenses") or [])]
    old_sources = meta.get("sources") or SOURCES[:8]
    old_platforms = [p["id"] for p in (meta.get("platforms") or PLATFORMS)]

    release_dates: dict[str, str] = {}
    if changelog_path and changelog_path.exists():
        try:
            cl = json.loads(changelog_path.read_text(encoding="utf-8"))
            for section in ("recent_releases", "new_repos", "rising_repos", "niche_highlights"):
                for item in cl.get(section) or []:
                    fn = (item.get("full_name") or "").lower()
                    rd = (item.get("release_date") or "").strip()
                    if fn and rd:
                        release_dates[fn] = rd[:10]
        except Exception:
            pass

    for row in rows:
        if not isinstance(row, list) or len(row) < 18:
            continue
        full_name = str(row[0])
        key = full_name.lower()
        plat_idx = int(row[18]) if len(row) > 18 else 0
        plat_id = old_platforms[plat_idx] if 0 <= plat_idx < len(old_platforms) else "github"
        plat_id = normalize_platform(plat_id)

        if only_github and plat_id != "github":
            continue

        lang_idx = int(row[4])
        lic_idx = int(row[5])
        lang = langs[lang_idx] if 0 <= lang_idx < len(langs) else "Other"
        lic = lics[lic_idx] if 0 <= lic_idx < len(lics) else ""
        if lic == "Unspecified":
            lic = ""

        # Remap source bitmask into canonical v2 27-source bitmask
        old_mask = int(row[12])
        new_src_mask = 0
        for idx, s_name in enumerate(old_sources):
            if old_mask & (1 << idx):
                ns = normalize_source(s_name)
                if ns and ns in SOURCE_BIT:
                    new_src_mask |= SOURCE_BIT[ns]

        url = str(row[19]) if len(row) > 19 and row[19] else ""
        install_cmd = sanitize_install_cmd(str(row[20])) if len(row) > 20 and row[20] else ""
        topics = decode_row_topics(row[13], topics_vocab)[:10]
        homepage = normalize_homepage(str(row[14] or ""))

        rec = {
            "full_name": full_name,
            "desc": str(row[1] or "")[:240],
            "stars": int(row[2] or 0),
            "forks": int(row[3] or 0),
            "language": normalize_language(
                lang,
                platform=plat_id,
                url=f"https://github.com/{full_name}" if plat_id == "github" else url,
                topics=topics,
                install_cmd=install_cmd,
            ),
            "license": normalize_license(lic),
            "pushed_days": int(row[6]),
            "created_date": str(row[7] or "")[:10],
            "flags": int(row[8]),
            "primary_dom_idx": int(row[9]),
            "dom_mask": int(row[10]),
            "sub_idxs": [int(x) for x in (row[11] or [])],
            "src_mask": new_src_mask,
            "topics": topics,
            "homepage": homepage,
            "release_tag": str(row[15] or ""),
            "release_date": release_dates.get(key, ""),
            "stars_delta": int(row[16] or 0),
            "quality": float(row[17] or 1.0),
            "platform": plat_id,
            "platform_idx": PLATFORM_INDEX[plat_id],
            "url": "" if plat_id == "github" else url,
            "install_cmd": install_cmd,
        }

        if plat_id == "github":
            # Ensure non-github flag bit is cleared for GitHub
            rec["flags"] &= ~32
            github_records[key] = rec
        else:
            rec["flags"] |= 32
            dedup_key = normalize_url(url) or f"{plat_id}:{key}"
            non_github_records[dedup_key] = rec

    return github_records, non_github_records


def _load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        print(f"  [Info] Optional input not found: {path}")
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for k in ("records", "items", "repos"):
                if isinstance(data.get(k), list):
                    return [x for x in data[k] if isinstance(x, dict)]
    except Exception as e:
        print(f"  [Warn] Failed reading {path}: {e}")
    return []


def _merge_external_raw(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    """Combine two external raw records that refer to the same canonical non-GitHub tool."""
    merged = dict(existing)

    # Keep seed classification hints if either is a seed
    for k in ("domains", "subcategories", "note"):
        if incoming.get(k) and not merged.get(k):
            merged[k] = incoming[k]

    if incoming.get("_is_seed"):
        merged["_is_seed"] = True

    # Prefer richer numeric metrics & non-empty fields
    merged["stars"] = max(int(merged.get("stars") or 0), int(incoming.get("stars") or 0))
    merged["forks"] = max(int(merged.get("forks") or 0), int(incoming.get("forks") or 0))
    merged["downloads"] = max(int(merged.get("downloads") or 0), int(incoming.get("downloads") or 0))
    merged["is_peer_reviewed"] = bool(merged.get("is_peer_reviewed")) or bool(incoming.get("is_peer_reviewed"))

    if len(str(incoming.get("description") or "")) > len(str(merged.get("description") or "")):
        merged["description"] = incoming["description"]

    for field in ("language", "license", "homepage", "release_tag", "created_at", "pushed_at", "github_url"):
        if incoming.get(field) and not merged.get(field):
            merged[field] = incoming[field]

    # Prefer a cleaner curated display name from seed if incoming is a seed
    if incoming.get("_is_seed") and incoming.get("full_name"):
        merged["full_name"] = incoming["full_name"]

    merged["install_cmd"] = prefer_install_cmd(merged.get("install_cmd", ""), incoming.get("install_cmd", ""))

    # Union topics
    seen_t = {str(t).lower() for t in (merged.get("topics") or [])}
    topics = list(merged.get("topics") or [])
    for t in incoming.get("topics") or []:
        ts = str(t).strip()
        if ts and ts.lower() not in seen_t:
            topics.append(ts)
            seen_t.add(ts.lower())
    merged["topics"] = topics[:12]

    # Union signals
    sigs = set(merged.get("_signals") or [])
    sigs.update(incoming.get("_signals") or [])
    merged["_signals"] = sigs

    # Prefer more specific platform over generic academic-web
    if merged.get("platform") == "academic-web" and incoming.get("platform") not in (None, "", "academic-web"):
        merged["platform"] = incoming["platform"]

    return merged


def _signals_from_mask(mask: int) -> set[str]:
    return {SOURCES[i] for i in range(len(SOURCES)) if int(mask) & (1 << i)}


def _reclassify_existing_record(
    rec: dict[str, Any],
    *,
    is_github: bool,
    now: datetime,
    chem_orgs: set[str],
    seed_entry: dict[str, Any] | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """
    Re-audit, re-normalize, and re-classify a loaded GitHub or carried-over non-GitHub record
    using the latest taxonomy, normalizers, and trap filters.
    """
    full_name = str(rec.get("full_name") or "").strip()
    plat = "github" if is_github else normalize_platform(rec.get("platform") or "academic-web")
    sigs = _signals_from_mask(int(rec.get("src_mask") or 0))
    if seed_entry is not None:
        sigs.add("seed")
    if not sigs:
        sigs.add(normalize_source(plat) or ("topic" if is_github else "academic"))

    repo_url = f"https://github.com/{full_name}" if is_github else str(rec.get("url") or "")
    hp = normalize_homepage(rec.get("homepage"))
    if normalize_url(hp) == normalize_url(repo_url):
        hp = ""
    lang = normalize_language(
        rec.get("language"),
        platform=plat,
        url=repo_url,
        topics=rec.get("topics"),
        install_cmd=rec.get("install_cmd"),
    )
    lic = normalize_license(rec.get("license"))
    old_flags = int(rec.get("flags") or 0)
    is_archived = bool(old_flags & 1)
    is_peer_reviewed = bool(old_flags & 8) or ("joss" in sigs) or ("openalex" in sigs)

    norm_rec = {
        "full_name": full_name,
        "platform": plat,
        "description": str(rec.get("desc") or "").strip(),
        "stars": int(rec.get("stars") or 0),
        "forks": int(rec.get("forks") or 0),
        "downloads": 0,
        "language": lang,
        "license": lic,
        "is_archived": is_archived,
        "is_fork": False,
        "is_peer_reviewed": is_peer_reviewed,
        "homepage": hp,
        "topics": list(rec.get("topics") or []),
        "release_tag": str(rec.get("release_tag") or "").strip(),
    }

    accepted, rel_score, reason = score_chemistry_relevance(
        norm_rec,
        sigs,
        seed_entry=seed_entry,
        chem_orgs=chem_orgs,
    )
    if not accepted:
        return False, reason, rec

    primary_dom, doms, subs, is_awesome = classify_repo(norm_rec, sigs, seed_entry=seed_entry)
    p_days = int(rec.get("pushed_days") or 0)
    c_date = str(rec.get("created_date") or "")
    c_days = days_since(c_date, now) if c_date else p_days

    if old_flags & 2:
        norm_rec["newly_discovered"] = True
    quality, new_flags = compute_quality_and_flags(
        norm_rec,
        relevance_score=rel_score,
        pushed_days_ago=p_days,
        created_days_ago=c_days,
        signals=sigs,
        is_awesome=is_awesome,
    )
    if old_flags & 8:
        new_flags |= 8
    if is_github:
        new_flags &= ~32
    else:
        new_flags |= 32

    dom_mask = 0
    for d_id in doms:
        if d_id in DOMAIN_INDEX:
            dom_mask |= 1 << DOMAIN_INDEX[d_id]
    if dom_mask == 0:
        dom_mask = 1 << DOMAIN_INDEX[primary_dom]

    src_mask = int(rec.get("src_mask") or 0)
    for s_name in sigs:
        ns = normalize_source(s_name)
        if ns and ns in SOURCE_BIT:
            src_mask |= SOURCE_BIT[ns]

    sub_idxs = [SUBCATEGORY_INDEX[s] for s in subs if s in SUBCATEGORY_INDEX]

    updated = dict(rec)
    updated.update(
        {
            "language": lang,
            "license": lic,
            "homepage": hp,
            "flags": new_flags,
            "primary_dom_idx": DOMAIN_INDEX[primary_dom],
            "dom_mask": dom_mask,
            "sub_idxs": sub_idxs,
            "src_mask": src_mask,
            "quality": quality,
        }
    )
    return True, "accepted", updated


def fill_missing_subfields(records: list[dict[str, Any]]) -> int:
    """Classify records that carry no subfield with the current vocabulary; never touch the others."""
    filled = 0
    for r in records:
        if r.get("sub_idxs"):
            continue
        primary, doms, subs, _ = classify_repo(
            {"full_name": r["full_name"], "description": r.get("desc") or "", "topics": r.get("topics") or []}, set()
        )
        if not subs and primary == "cheminformatics":
            continue  # nothing better known: keep the crawler's domain, it may have seen the README
        r["primary_dom_idx"] = DOMAIN_INDEX[primary]
        r["dom_mask"] = sum(1 << DOMAIN_INDEX[d] for d in dict.fromkeys(doms))
        r["sub_idxs"] = [SUBCATEGORY_INDEX[s] for s in subs]
        filled += bool(subs)
    return filled


def load_packages(records: list[dict[str, Any]], path: Path) -> None:
    """Re-attach known registry listings, so one failed connector does not empty a tool's install options."""
    if not path.exists():
        return
    known = json.loads(path.read_text(encoding="utf-8")).get("packages") or {}
    for r in records:
        for entry in known.get(r["full_name"].lower(), []):
            add_package(r, [str(x) for x in entry])


def add_tool_stats(before: dict[str, Any], now: dict[str, Any]) -> dict[str, Any]:
    """Sum two consolidation reports, so repeated rebuilds of one snapshot still tell the whole story."""
    total = dict(now)
    for key, value in before.items():
        if isinstance(value, int):
            total[key] = value + int(now.get(key) or 0)
        elif isinstance(value, dict):
            merged = dict(value)
            for reason, n in (now.get(key) or {}).items():
                merged[reason] = merged.get(reason, 0) + n
            total[key] = dict(sorted(merged.items(), key=lambda kv: (-kv[1], kv[0])))
        else:
            total[key] = value or now.get(key)
    return total


def merge_all_platforms(mode: str = "full", reclassify: bool | None = None, rebuild: bool = False) -> None:
    """`rebuild` re-applies the merge rules to the published snapshot without claiming a new crawl."""
    if reclassify is None:
        reclassify = mode == "full"
    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    today_str = now.strftime("%Y-%m-%d")

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Load trusted pure-chemistry organizations (excluding mega non-chem orgs inside taxonomy.py)
    chem_orgs: set[str] = set()
    sources_cfg_path = DATA_DIR / "sources_config.json"
    if sources_cfg_path.exists():
        try:
            cfg = json.loads(sources_cfg_path.read_text(encoding="utf-8"))
            chem_orgs = {str(o).strip().lower() for o in (cfg.get("chem_orgs") or []) if o}
        except Exception as e:
            print(f"  [Warn] Failed reading {sources_cfg_path}: {e}")

    if rebuild and (CACHE_DIR / "prev_public_repos.json").exists():
        raise SystemExit("--rebuild works on the published snapshot; remove .cache/prev_public_*.json first")

    # 1. Load existing GitHub catalog from public/data/ (and previous snapshot on weekly runs)
    gh_records, existing_non_gh = _load_existing_catalog(
        PUBLIC_DATA_DIR / "meta.json",
        PUBLIC_DATA_DIR / "repos.json",
        PUBLIC_DATA_DIR / "weekly_changelog.json",
        only_github=False,
    )
    print(f"[Load] Existing public/data: github={len(gh_records)}, non_github={len(existing_non_gh)}")

    # On weekly mode, crawl_github_chem.py --mode weekly may have overwritten public/data/repos.json
    # with GitHub-only rows. Recover previous non-GitHub rows from .cache/prev_public_* snapshot if present.
    prev_meta_snap = CACHE_DIR / "prev_public_meta.json"
    prev_repos_snap = CACHE_DIR / "prev_public_repos.json"
    if prev_meta_snap.exists() and prev_repos_snap.exists():
        snap_gh, snap_non_gh = _load_existing_catalog(prev_meta_snap, prev_repos_snap, None, only_github=False)
        recovered_non_gh = 0
        for dk, rec in snap_non_gh.items():
            if dk not in existing_non_gh:
                existing_non_gh[dk] = rec
                recovered_non_gh += 1
        recovered_gh = 0
        for gk, rec in snap_gh.items():
            if gk not in gh_records:
                gh_records[gk] = rec
                recovered_gh += 1
        print(
            f"[Load] Snapshot recovery: +{recovered_gh} github, +{recovered_non_gh} non_github "
            f"(totals: github={len(gh_records)}, prev_non_github={len(existing_non_gh)})"
        )

    # Optional incremental GitHub refresh overlay (produced by scripts/sync_refresh.py)
    gh_refresh_path = CACHE_DIR / "github_refresh.json"
    if gh_refresh_path.exists():
        try:
            refreshed = json.loads(gh_refresh_path.read_text(encoding="utf-8"))
            if isinstance(refreshed, list):
                refreshed_keys: set[str] = set()
                for rec in refreshed:
                    if isinstance(rec, dict) and rec.get("full_name"):
                        key = str(rec["full_name"]).lower()
                        gh_records[key] = rec
                        refreshed_keys.add(key)
                # Reset stale weekly deltas/new-flags on unrefreshed carry-overs so weekly changelog stays accurate
                for k, old_rec in gh_records.items():
                    if k not in refreshed_keys and not rebuild:
                        old_rec["stars_delta"] = 0
                        c_date = str(old_rec.get("created_date") or "")
                        if c_date:
                            if days_since(c_date, now) > 14:
                                old_rec["flags"] = int(old_rec.get("flags") or 0) & ~2
                print(f"[Load] Applied {len(refreshed_keys)} refreshed/new GitHub entries from {gh_refresh_path.name}")
        except Exception as e:
            print(f"  [Warn] Failed reading {gh_refresh_path}: {e}")

    # Load GitHub & non-GitHub seeds maps (for seed signal verification and classification guarantees)
    gh_seeds_list = _load_json_list(DATA_DIR / "seeds.json")
    gh_seeds_map = {str(s.get("repo") or "").lower(): s for s in gh_seeds_list if s.get("repo")}
    for sk in gh_seeds_map:
        if sk in gh_records:
            gh_records[sk]["src_mask"] |= SOURCE_BIT["seed"]

    # Optional external package install command map (from crawl_github_chem crates/npm passes)
    ext_pkg_path = CACHE_DIR / "ext_pkg_installs.json"
    if ext_pkg_path.exists():
        try:
            ext_pkgs = json.loads(ext_pkg_path.read_text(encoding="utf-8"))
            if isinstance(ext_pkgs, dict):
                applied_cmds = 0
                for slug, cmd in ext_pkgs.items():
                    sk = str(slug).lower()
                    if sk in gh_records and cmd:
                        gh_records[sk]["install_cmd"] = prefer_install_cmd(
                            gh_records[sk].get("install_cmd", ""), str(cmd)
                        )
                        applied_cmds += 1
                if applied_cmds:
                    print(f"[Load] Applied {applied_cmds} package install commands from {ext_pkg_path.name}")
        except Exception as e:
            print(f"  [Warn] Failed reading {ext_pkg_path}: {e}")

    # Re-audit & re-classify all existing GitHub records when --reclassify (or --mode full) is enabled
    gh_before_reclass = len(gh_records)
    dropped_gh_samples: list[tuple[int, str, str]] = []
    reject_reasons: dict[str, int] = {}
    filtered_out = 0

    if reclassify and gh_records:
        kept_gh: dict[str, dict[str, Any]] = {}
        for k, rec in gh_records.items():
            accepted, reason, updated = _reclassify_existing_record(
                rec,
                is_github=True,
                now=now,
                chem_orgs=chem_orgs,
                seed_entry=gh_seeds_map.get(k),
            )
            if accepted:
                kept_gh[k] = updated
            else:
                filtered_out += 1
                reject_reasons[reason] = reject_reasons.get(reason, 0) + 1
                dropped_gh_samples.append((int(rec.get("stars") or 0), rec["full_name"], reason))
        gh_records = kept_gh
        dropped_gh_samples.sort(key=lambda x: (-x[0], x[1].lower()))
        print(
            f"[Reclassify] GitHub audit: kept={len(gh_records)}/{gh_before_reclass} "
            f"(purged {gh_before_reclass - len(gh_records)} false positives)"
        )

    # 2. Load external platform crawls + curated non-GitHub seeds
    raw_forges = _load_json_list(CACHE_DIR / "ext_forges_pkgs.json")
    raw_eco = _load_json_list(CACHE_DIR / "ext_ecosystems.json")
    raw_science = _load_json_list(CACHE_DIR / "ext_science_ai.json")
    raw_seeds = _load_json_list(DATA_DIR / "non_github_seeds.json")
    if rebuild:  # the snapshot already holds these records with fresher numbers
        raw_forges, raw_eco, raw_science = [], [], []
        raw_seeds_to_merge: list[dict[str, Any]] = []
    else:
        raw_seeds_to_merge = raw_seeds

    ng_seeds_by_name: dict[str, dict[str, Any]] = {}
    ng_seeds_by_url: dict[str, dict[str, Any]] = {}
    for seed in raw_seeds:
        if seed.get("full_name"):
            ng_seeds_by_name[str(seed["full_name"]).strip().lower()] = seed
        if seed.get("url"):
            ng_seeds_by_url[normalize_url(seed["url"])] = seed

    print(
        f"[Load] External inputs: ext_forges_pkgs={len(raw_forges)}, "
        f"ext_ecosystems={len(raw_eco)}, ext_science_ai={len(raw_science)}, "
        f"non_github_seeds={len(raw_seeds)}"
    )

    # Normalize incoming external records into unified format
    all_ext: list[dict[str, Any]] = []
    for item in raw_forges + raw_eco + raw_science:
        rec = dict(item)
        src = normalize_source(rec.get("source")) or normalize_source(rec.get("platform")) or "academic"
        rec["_signals"] = {src}
        rec["_is_seed"] = False
        all_ext.append(rec)

    for seed in raw_seeds_to_merge:
        rec = dict(seed)
        if not rec.get("full_name"):
            rec["full_name"] = rec.get("name") or rec.get("id") or ""
        if not rec.get("description") and rec.get("note"):
            rec["description"] = rec["note"]
        src = normalize_source(rec.get("source")) or normalize_source(rec.get("platform")) or "academic"
        rec["_signals"] = {"seed", src}
        rec["_is_seed"] = True
        all_ext.append(rec)

    # 3. Smart Cross-Platform Deduplication:
    #    - Match against existing GitHub repos via github_url (or url/homepage if pointing to github.com)
    #    - Otherwise deduplicate standalone non-GitHub records by normalized URL / (platform, id) / DOI / unique homepage
    enriched_github_count = 0
    standalone_by_key: dict[str, dict[str, Any]] = {}
    url_to_key: dict[str, str] = {}
    id_to_key: dict[str, str] = {}
    doi_to_key: dict[str, str] = {}
    homepage_to_key: dict[str, str] = {}

    for rec in all_ext:
        plat = normalize_platform(rec.get("platform") or rec.get("source") or "academic-web")
        rec["platform"] = plat
        url = (rec.get("url") or "").strip()
        homepage = normalize_homepage(rec.get("homepage"))
        gh_url = (rec.get("github_url") or "").strip()

        # Detect GitHub link for cross-platform enrichment (skip if record is an explicit non-GitHub forge seed
        # whose canonical URL is non-GitHub and has no explicit github_url)
        gh_slug = extract_github_slug(gh_url)
        if not gh_slug and plat not in ("gitlab", "sourceforge", "huggingface", "academic-web"):
            gh_slug = extract_github_slug(url) or extract_github_slug(homepage)

        if gh_slug and gh_slug in gh_records and not rec.get("_is_seed"):
            target = gh_records[gh_slug]
            for s in rec.get("_signals") or set():
                ns = normalize_source(s)
                if ns and ns in SOURCE_BIT:
                    target["src_mask"] |= SOURCE_BIT[ns]
            if rec.get("is_peer_reviewed") or ("openalex" in (rec.get("_signals") or set())):
                target["flags"] |= 8
            inc_cmd = infer_install_cmd(rec, plat, url)
            if inc_cmd:
                target["install_cmd"] = prefer_install_cmd(target.get("install_cmd", ""), inc_cmd)
            if homepage and not extract_github_slug(homepage) and not target.get("homepage"):
                target["homepage"] = homepage
            elif url and not extract_github_slug(url) and not target.get("homepage") and plat in (
                "cran-bioc", "biotools-rsd", "spectro-dir", "journals"
            ):
                safe_hp = normalize_homepage(url)
                if safe_hp:
                    target["homepage"] = safe_hp
            # Merge missing topics (up to 10)
            if rec.get("topics") and len(target["topics"]) < 10:
                seen_t = {t.lower() for t in target["topics"]}
                for t in rec["topics"]:
                    ts = str(t).strip()
                    if ts and ts.lower() not in seen_t and len(target["topics"]) < 10:
                        target["topics"].append(ts)
                        seen_t.add(ts.lower())
            enriched_github_count += 1
            continue

        # Standalone non-GitHub record (or uncrawled GitHub link surfaced via non-GitHub directory)
        if plat == "github":
            # Keep non-GitHub-discovered items under their actual source platform if platform was mistakenly "github"
            src_list = [s for s in (rec.get("_signals") or set()) if s != "seed"]
            plat = normalize_platform(src_list[0] if src_list else "academic-web")
            if plat == "github":
                plat = "academic-web"
            rec["platform"] = plat

        if not url:
            url = homepage
        if not url:
            continue
        rec["url"] = url
        rec["homepage"] = homepage

        norm_u = normalize_url(url)
        rec_id = str(rec.get("id") or rec.get("full_name") or "").strip().lower()
        pid_key = f"{plat}:{rec_id}" if rec_id else norm_u
        doi = extract_doi(url) or extract_doi(rec.get("description"))
        hp_dedup = _homepage_dedup_key(homepage)

        existing_key = url_to_key.get(norm_u) or id_to_key.get(pid_key)
        if existing_key is None and doi and not rec.get("_is_seed"):
            cand_doi_key = doi_to_key.get(doi)
            if cand_doi_key and not (standalone_by_key.get(cand_doi_key, {}).get("_is_seed")):
                existing_key = cand_doi_key
        if existing_key is None and hp_dedup and not rec.get("_is_seed"):
            cand_hp_key = homepage_to_key.get(hp_dedup)
            if cand_hp_key and not (standalone_by_key.get(cand_hp_key, {}).get("_is_seed")):
                existing_key = cand_hp_key
        if existing_key is None and gh_slug:
            # Avoid duplicating the exact same uncrawled GitHub project across multiple registries
            gh_dedup = f"ext_gh:{gh_slug}"
            cand_gh_key = id_to_key.get(gh_dedup)
            if cand_gh_key and not (rec.get("_is_seed") and standalone_by_key.get(cand_gh_key, {}).get("_is_seed")):
                existing_key = cand_gh_key
            elif gh_dedup not in id_to_key:
                id_to_key[gh_dedup] = norm_u or pid_key

        if existing_key is not None and existing_key in standalone_by_key:
            standalone_by_key[existing_key] = _merge_external_raw(standalone_by_key[existing_key], rec)
        else:
            canonical_key = norm_u or pid_key
            standalone_by_key[canonical_key] = rec
            if norm_u:
                url_to_key[norm_u] = canonical_key
            if pid_key:
                id_to_key[pid_key] = canonical_key
            if doi and doi not in doi_to_key:
                doi_to_key[doi] = canonical_key
            if hp_dedup and hp_dedup not in homepage_to_key:
                homepage_to_key[hp_dedup] = canonical_key

    print(
        f"[Dedup] Enriched {enriched_github_count} existing GitHub repos | "
        f"Standalone non-GitHub candidates={len(standalone_by_key)}"
    )

    # 4. Prepare repo_history.json (preserve multi-day history; clean bootstrap if all entries are from today)
    history_path = STATE_DIR / "repo_history.json"
    if history_path.exists():
        try:
            history: dict[str, dict[str, Any]] = json.loads(history_path.read_text(encoding="utf-8"))
        except Exception:
            history = {}
    else:
        history = {}

    distinct_dates = {v.get("f") for v in history.values() if isinstance(v, dict) and v.get("f")}
    is_bootstrap = (len(history) == 0) or (mode == "full" and distinct_dates <= {today_str})
    if is_bootstrap and history:
        print(
            f"[History] Same-day v2 bootstrap detected ({len(history)} entries dated {today_str}); "
            "skipping false newly_discovered flags on initial non-GitHub import."
        )

    # 5. Score, classify, and verify standalone non-GitHub candidates via scripts/taxonomy.py
    verified_records: list[dict[str, Any]] = list(gh_records.values())
    used_names: set[str] = {r["full_name"].lower() for r in verified_records}
    covered_non_gh_urls: set[str] = set()
    covered_non_gh_dois: set[str] = set()

    for canonical_key, raw_rec in standalone_by_key.items():
        plat = normalize_platform(raw_rec.get("platform") or "academic-web")
        plat_idx = PLATFORM_INDEX[plat]
        sigs: set[str] = set(raw_rec.get("_signals") or set())
        is_seed = bool(raw_rec.get("_is_seed"))
        seed_entry = raw_rec if is_seed else None

        full_name = str(raw_rec.get("full_name") or raw_rec.get("name") or raw_rec.get("id") or "").strip()
        if not full_name:
            filtered_out += 1
            continue

        # Normalize repo dict for taxonomy.py
        desc_clean = re.sub(r"\s+", " ", str(raw_rec.get("description") or "")).strip()
        topics_clean = [str(t).strip() for t in (raw_rec.get("topics") or []) if str(t).strip()][:10]
        url = str(raw_rec.get("url") or "").strip()
        install_cmd = infer_install_cmd(raw_rec, plat, url)
        homepage = normalize_homepage(raw_rec.get("homepage"))
        if normalize_url(homepage) == normalize_url(url):
            homepage = ""

        norm_rec = {
            "full_name": full_name,
            "platform": plat,
            "description": desc_clean,
            "stars": int(raw_rec.get("stars") or 0),
            "forks": int(raw_rec.get("forks") or 0),
            "downloads": int(raw_rec.get("downloads") or 0),
            "language": normalize_language(
                raw_rec.get("language"),
                platform=plat,
                url=url,
                topics=topics_clean,
                install_cmd=install_cmd,
            ),
            "license": normalize_license(raw_rec.get("license")),
            "is_archived": bool(raw_rec.get("is_archived")),
            "is_fork": bool(raw_rec.get("is_fork")),
            "created_at": str(raw_rec.get("created_at") or ""),
            "pushed_at": str(raw_rec.get("pushed_at") or raw_rec.get("created_at") or ""),
            "homepage": homepage,
            "topics": topics_clean,
            "release_tag": str(raw_rec.get("release_tag") or "").strip()[:32],
            "release_date": str(raw_rec.get("pushed_at") or raw_rec.get("created_at") or "")[:10],
            "is_peer_reviewed": bool(raw_rec.get("is_peer_reviewed")),
        }

        accepted, rel_score, reason = score_chemistry_relevance(
            norm_rec, sigs, seed_entry=seed_entry, chem_orgs=chem_orgs
        )
        if not accepted:
            filtered_out += 1
            reject_reasons[reason] = reject_reasons.get(reason, 0) + 1
            continue

        primary_dom, doms, subs, is_awesome = classify_repo(norm_rec, sigs, seed_entry=seed_entry)
        p_days = days_since(norm_rec.get("pushed_at"), now)
        c_days = days_since(norm_rec.get("created_at"), now)

        # Ensure globally unique display full_name (disambiguate with platform prefix if colliding)
        display_name = full_name
        if display_name.lower() in used_names:
            display_name = f"{plat}:{full_name}"
        if display_name.lower() in used_names:
            suffix = str(raw_rec.get("id") or "")[-8:].strip()
            display_name = f"{plat}:{full_name}#{suffix}" if suffix else f"{plat}:{full_name}-{len(used_names)}"
        used_names.add(display_name.lower())

        hkey = display_name.lower()
        prev = history.get(hkey)
        if prev is None:
            first_seen = today_str
            stars_delta = 0
            if not is_bootstrap:
                norm_rec["newly_discovered"] = True
        else:
            first_seen = prev.get("f", today_str)
            stars_delta = max(0, norm_rec["stars"] - int(prev.get("s") or 0))

        quality, flags = compute_quality_and_flags(
            norm_rec,
            relevance_score=rel_score,
            pushed_days_ago=p_days,
            created_days_ago=c_days,
            signals=sigs,
            is_awesome=is_awesome,
        )
        flags |= 32  # Always set isNonGithub (bit 5)

        dom_mask = 0
        for d_id in doms:
            if d_id in DOMAIN_INDEX:
                dom_mask |= 1 << DOMAIN_INDEX[d_id]
        if dom_mask == 0:
            dom_mask = 1 << DOMAIN_INDEX[primary_dom]

        src_mask = 0
        for s_name in sigs:
            ns = normalize_source(s_name)
            if ns and ns in SOURCE_BIT:
                src_mask |= SOURCE_BIT[ns]
        if src_mask == 0:
            fallback_src = normalize_source(plat) or "academic"
            src_mask |= SOURCE_BIT[fallback_src]

        sub_idxs = [SUBCATEGORY_INDEX[s] for s in subs if s in SUBCATEGORY_INDEX]

        verified_records.append(
            {
                "full_name": display_name,
                "desc": desc_clean[:240],
                "stars": norm_rec["stars"],
                "forks": norm_rec["forks"],
                "language": norm_rec["language"],
                "license": norm_rec["license"],
                "pushed_days": p_days,
                "created_date": norm_rec["created_at"][:10],
                "flags": flags,
                "primary_dom_idx": DOMAIN_INDEX[primary_dom],
                "dom_mask": dom_mask,
                "sub_idxs": sub_idxs,
                "src_mask": src_mask,
                "topics": topics_clean,
                "homepage": homepage,
                "release_tag": norm_rec["release_tag"],
                "release_date": norm_rec["release_date"],
                "stars_delta": stars_delta,
                "quality": quality,
                "platform": plat,
                "platform_idx": plat_idx,
                "url": url,
                "install_cmd": install_cmd,
                "first_seen": first_seen,
            }
        )
        covered_non_gh_urls.add(normalize_url(url))
        rec_doi = extract_doi(url) or extract_doi(desc_clean)
        if rec_doi:
            covered_non_gh_dois.add(rec_doi)

    # 6. Fault-tolerant weekly carry-over: preserve previously verified non-GitHub records if a connector
    #    failed or was incremental during weekly sync
    carried_over = 0
    carried_purged = 0
    if mode == "weekly" and existing_non_gh:
        for dk, prev_rec in existing_non_gh.items():
            prev_url = prev_rec.get("url")
            norm_u = normalize_url(prev_url)
            if norm_u and norm_u in covered_non_gh_urls:
                continue
            prev_doi = extract_doi(prev_url) or extract_doi(prev_rec.get("desc"))
            if prev_doi and prev_doi in covered_non_gh_dois:
                continue
            prev_name_l = prev_rec["full_name"].lower()
            if prev_name_l in used_names:
                continue
            seed_entry = ng_seeds_by_name.get(prev_name_l) or (ng_seeds_by_url.get(norm_u) if norm_u else None)
            prev_plat = prev_rec.get("platform") or "academic-web"
            if not seed_entry and prev_plat not in ("gitlab", "sourceforge", "huggingface", "academic-web"):
                gh_slug = extract_github_slug(prev_url)
                if gh_slug and gh_slug in gh_records:
                    continue

            record_out = prev_rec
            if reclassify:
                ok_prev, reason_prev, updated_prev = _reclassify_existing_record(
                    prev_rec,
                    is_github=False,
                    now=now,
                    chem_orgs=chem_orgs,
                    seed_entry=seed_entry,
                )
                if not ok_prev:
                    carried_purged += 1
                    filtered_out += 1
                    reject_reasons[reason_prev] = reject_reasons.get(reason_prev, 0) + 1
                    continue
                record_out = updated_prev

            used_names.add(record_out["full_name"].lower())
            verified_records.append(record_out)
            carried_over += 1
        if carried_over or carried_purged:
            print(
                f"[Weekly Carry-Over] Preserved {carried_over} previously verified non-GitHub records "
                f"(purged={carried_purged})."
            )

    # 6b. Fold peer-reviewed papers into the tools they describe, collapse duplicate papers about one
    #     tool, drop reviews/benchmarks that are not software, and clean PDF title artefacts.
    verified_records, journal_stats = consolidate_journal_records(verified_records)
    print(
        "[Journals] titles_cleaned={titles_cleaned} folded_into_tool={folded_into_tool} "
        "collapsed_duplicates={collapsed_duplicates} dropped_non_software={dropped_non_software}".format(**journal_stats)
    )
    filtered_out += journal_stats["dropped_non_software"]
    if journal_stats["dropped_non_software"]:
        reject_reasons["journal_not_software"] = (
            reject_reasons.get("journal_not_software", 0) + journal_stats["dropped_non_software"]
        )

    # 6c. One card per tool: drop homonyms, fake installers and unofficial copies; fold registry listings
    #     into `packages`; then give the remaining unclassified records a subfield.
    load_packages(verified_records, PUBLIC_DATA_DIR / "packages.json")
    verified_records, tool_stats = consolidate_catalog(verified_records)
    filled_subfields = fill_missing_subfields(verified_records)
    dropped_noise = sum(tool_stats["noise"].values())
    filtered_out += dropped_noise + tool_stats["unofficial_copies"]
    for why, n in tool_stats["noise"].items():
        reject_reasons[why] = reject_reasons.get(why, 0) + n
    print(
        f"[Tools] noise={dropped_noise} unofficial_copies={tool_stats['unofficial_copies']} "
        f"model_family_members={tool_stats['model_family_members']} packages_folded={tool_stats['packages_folded']} "
        f"maven_modules={tool_stats['maven_modules']} subfields_filled={filled_subfields}"
    )

    # Update repo_history for every verified record
    for r in verified_records:
        hkey = r["full_name"].lower()
        prev = history.get(hkey)
        first_seen = r.get("first_seen") or (prev.get("f", today_str) if prev else today_str)
        history[hkey] = {"s": int(r["stars"]), "f": first_seen}

    # Sort deterministically by quality desc, stars desc, full_name asc
    verified_records.sort(key=lambda r: (-float(r["quality"]), -int(r["stars"]), r["full_name"].lower()))

    # 7. Build lookup tables & aggregate counts
    lang_counts: dict[str, int] = {}
    lic_counts: dict[str, int] = {}
    dom_counts = [0] * len(DOMAINS)
    sub_counts = [0] * len(SUBCATEGORY_LIST)
    plat_counts = [0] * len(PLATFORMS)
    channel_stats = {s: 0 for s in SOURCES}

    # Fold case variants of one language (e.g. "Cython" / "cython", "FORTRAN" / "Fortran") onto a
    # single spelling: the canonical alias if one exists, else the most frequent variant.
    _variant_counts: dict[str, dict[str, int]] = {}
    for r in verified_records:
        v = r["language"] or "Other"
        bucket = _variant_counts.setdefault(v.lower(), {})
        bucket[v] = bucket.get(v, 0) + 1
    _lang_canon: dict[str, str] = {}
    for low, variants in _variant_counts.items():
        alias = normalize_language(low)
        if alias and alias.lower() == low and alias != low:
            _lang_canon[low] = alias
        else:
            _lang_canon[low] = sorted(variants.items(), key=lambda kv: (-kv[1], not kv[0][:1].isupper(), kv[0]))[0][0]

    for r in verified_records:
        lang = _lang_canon.get((r["language"] or "Other").lower(), r["language"] or "Other")
        r["language"] = lang
        lang_counts[lang] = lang_counts.get(lang, 0) + 1
        lic = r["license"] or ""
        lic_counts[lic] = lic_counts.get(lic, 0) + 1
        for di in range(len(DOMAINS)):
            if r["dom_mask"] & (1 << di):
                dom_counts[di] += 1
        for si in r["sub_idxs"]:
            if 0 <= si < len(sub_counts):
                sub_counts[si] += 1
        pidx = int(r["platform_idx"])
        if 0 <= pidx < len(plat_counts):
            plat_counts[pidx] += 1
        for si_idx, s_name in enumerate(SOURCES):
            if r["src_mask"] & (1 << si_idx):
                channel_stats[s_name] += 1

    lang_list = [k for k, _ in sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    lang_idx_map = {k: i for i, k in enumerate(lang_list)}

    non_empty_lics = [k for k, _ in sorted(lic_counts.items(), key=lambda kv: (-kv[1], kv[0])) if k]
    lic_list = [""] + non_empty_lics
    lic_idx_map = {k: i for i, k in enumerate(lic_list)}

    rows = []
    for r in verified_records:
        pidx = int(r["platform_idx"])
        rows.append(
            [
                r["full_name"],
                r["desc"],
                int(r["stars"]),
                int(r["forks"]),
                lang_idx_map[r["language"]],
                lic_idx_map.get(r["license"], 0),
                int(r["pushed_days"]),
                r["created_date"],
                int(r["flags"]),
                int(r["primary_dom_idx"]),
                int(r["dom_mask"]),
                r["sub_idxs"],
                int(r["src_mask"]),
                r["topics"],
                r["homepage"],
                r["release_tag"],
                int(r["stars_delta"]),
                round(float(r["quality"]), 1),
                pidx,
                "" if pidx == 0 else r["url"],
                sanitize_install_cmd(r["install_cmd"]),
            ]
        )

    # Next Monday 03:00 UTC
    days_ahead = (7 - now.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    next_mon = (now + timedelta(days=days_ahead)).replace(hour=3, minute=0, second=0, microsecond=0)

    domains_meta = []
    for di, d in enumerate(DOMAINS):
        subs_meta = []
        for s in d["subcategories"]:
            s_idx = SUBCATEGORY_INDEX[s["id"]]
            subs_meta.append({**s, "count": sub_counts[s_idx]})
        domains_meta.append(
            {
                "id": d["id"],
                "name_zh": d["name_zh"],
                "name_en": d["name_en"],
                "desc_zh": d["desc_zh"],
                "desc_en": d["desc_en"],
                "icon": d["icon"],
                "count": dom_counts[di],
                "subcategories": subs_meta,
            }
        )

    platforms_meta = [
        {
            "id": p["id"],
            "name_zh": p["name_zh"],
            "name_en": p["name_en"],
            "count": plat_counts[pi],
        }
        for pi, p in enumerate(PLATFORMS)
    ]

    weekly_new = [r for r in verified_records if r["flags"] & 2]
    niche_gems = [r for r in verified_records if r["flags"] & 4]
    non_github_count = sum(1 for r in verified_records if r["platform_idx"] != 0)
    rising_repos = sorted(
        [r for r in verified_records if r["stars_delta"] > 0],
        key=lambda x: (-x["stars_delta"], -x["stars"]),
    )
    if not rising_repos:
        rising_repos = sorted(
            [r for r in verified_records if r["pushed_days"] <= 14],
            key=lambda x: (-x["quality"], -x["stars"]),
        )
    recent_releases = sorted(
        [r for r in verified_records if r["release_tag"] and r.get("release_date")],
        key=lambda x: (x["release_date"], x["stars"]),
        reverse=True,
    )

    meta_out = {
        "v": 2,
        "generated_at": now_iso,
        "next_scheduled_sync": next_mon.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_mode": mode,
        "total_repos": len(verified_records),
        "non_github_count": non_github_count,
        "total_candidates_scanned": len(gh_records) + len(standalone_by_key) + enriched_github_count,
        "filtered_out_count": filtered_out,
        "weekly_new_count": len(weekly_new),
        "weekly_rising_count": len(rising_repos),
        "niche_gems_count": len(niche_gems),
        "platforms": platforms_meta,
        "domains": domains_meta,
        "languages": [{"name": l, "count": lang_counts[l]} for l in lang_list],
        "licenses": [{"name": l or "Unspecified", "count": lic_counts.get(l, 0)} for l in lic_list],
        "sources": SOURCES,
        "channel_stats": channel_stats,
        "insights": compute_insights_analytics(verified_records),
    }

    topics_vocab, indexed_rows = encode_topics_for_repos_json(rows)
    repos_out = {
        "v": 2,
        "fields": V2_FIELDS,
        "topicsVocab": topics_vocab,
        "rows": indexed_rows,
    }

    changelog_path = PUBLIC_DATA_DIR / "weekly_changelog.json"
    prev_history_log: list[dict[str, Any]] = []
    if changelog_path.exists():
        try:
            prev_history_log = json.loads(changelog_path.read_text(encoding="utf-8")).get("sync_history") or []
        except Exception:
            prev_history_log = []

    sync_entry = {
        "date": today_str,
        "mode": mode,
        "total_repos": len(verified_records),
        "non_github_count": non_github_count,
        "new_count": len(weekly_new),
        "rising_count": len(rising_repos),
    }
    sync_history = ([sync_entry] + [h for h in prev_history_log if h.get("date") != today_str])[:24]
    if rebuild and prev_history_log:
        # Same crawl, new rules: keep the crawl date and correct the totals of its log entry.
        prev_meta = json.loads((PUBLIC_DATA_DIR / "meta.json").read_text(encoding="utf-8"))
        for field in ("generated_at", "next_scheduled_sync", "run_mode", "total_candidates_scanned"):
            meta_out[field] = prev_meta.get(field, meta_out[field])
        # What the rebuild removes comes on top of what the crawl itself had rejected.
        filtered_out += int(prev_meta.get("filtered_out_count") or 0)
        meta_out["filtered_out_count"] = filtered_out
        report_path = STATE_DIR / "quality_report.json"
        prev_report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
        tool_stats = add_tool_stats(prev_report.get("tool_consolidation") or {}, tool_stats)
        now_iso, mode = meta_out["generated_at"], meta_out["run_mode"]
        sync_entry = {**sync_entry, "date": prev_history_log[0]["date"], "mode": prev_history_log[0]["mode"]}
        sync_history = [sync_entry] + prev_history_log[1:]

    # Build repos_top.json after rebuild restores now_iso so generated_at matches meta.json.
    translations_path = PUBLIC_DATA_DIR / "desc_zh.json"
    translations = json.loads(translations_path.read_text(encoding="utf-8")) if translations_path.exists() else {}
    repos_top_out = build_top_rows_shard(rows, V2_FIELDS, generated_at=now_iso, translations=translations)

    def compact_digest(r: dict[str, Any]) -> dict[str, Any]:
        return {
            "full_name": r["full_name"],
            "desc": r["desc"],
            "stars": r["stars"],
            "stars_delta": r["stars_delta"],
            "language": r["language"],
            "domain": DOMAINS[r["primary_dom_idx"]]["id"],
            "platform": PLATFORMS[r["platform_idx"]]["id"],
            "url": f"https://github.com/{r['full_name']}" if r["platform_idx"] == 0 else r["url"],
            "release_tag": r["release_tag"],
            "release_date": r.get("release_date", ""),
            "pushed_days": r["pushed_days"],
            "created_date": r["created_date"],
            "flags": r["flags"],
        }

    changelog_out = {
        "generated_at": now_iso,
        "run_mode": mode,
        "summary": sync_entry,
        "new_repos": [compact_digest(r) for r in sorted(weekly_new, key=lambda x: (-x["stars"], x["pushed_days"]))[:100]],
        "rising_repos": [compact_digest(r) for r in rising_repos[:100]],
        "recent_releases": [compact_digest(r) for r in recent_releases[:100]],
        "niche_highlights": [compact_digest(r) for r in sorted(niche_gems, key=lambda x: (x["pushed_days"], -x["quality"]))[:60]],
        "sync_history": sync_history,
    }

    write_json_atomic(PUBLIC_DATA_DIR / "meta.json", meta_out, compact=True)
    write_json_atomic(PUBLIC_DATA_DIR / "repos.json", repos_out, compact=True)
    write_json_atomic(PUBLIC_DATA_DIR / "repos_top.json", repos_top_out, compact=True)
    packages_out = {r["full_name"].lower(): r["packages"] for r in verified_records if r.get("packages")}
    write_json_atomic(
        PUBLIC_DATA_DIR / "packages.json",
        {"v": 1, "fields": ["registry", "name", "url", "installCmd"], "packages": dict(sorted(packages_out.items()))},
        compact=True,
    )
    write_json_atomic(changelog_path, changelog_out, indent=2)
    write_json_atomic(history_path, history, compact=True)

    # Emit comprehensive data/state/quality_report.json
    unspec_lic = lic_counts.get("", 0)
    other_lang = lang_counts.get("Other", 0)
    malformed_hp = sum(
        1
        for r in verified_records
        if r.get("homepage") and not normalize_homepage(r.get("homepage"))
    )
    lic_lower_dups = len(lic_list) - len({k.lower() for k in lic_list})
    lang_lower_dups = len(lang_list) - len({k.lower() for k in lang_list})
    thinnest_subs = sorted(
        (SUBCATEGORY_LIST[i]["id"], sub_counts[i]) for i in range(len(SUBCATEGORY_LIST))
    )
    thinnest_subs.sort(key=lambda kv: (kv[1], kv[0]))

    quality_report = {
        "generated_at": now_iso,
        "mode": mode,
        "reclassified": bool(reclassify),
        "total_repos": len(verified_records),
        "github_count": plat_counts[0],
        "non_github_count": non_github_count,
        "github_before_reclassify": gh_before_reclass,
        "github_purged_count": len(dropped_gh_samples),
        "carried_over_non_github": carried_over,
        "carried_over_purged": carried_purged,
        "filtered_out_count": filtered_out,
        "top_reject_reasons": dict(sorted(reject_reasons.items(), key=lambda kv: (-kv[1], kv[0]))[:25]),
        "top_dropped_github_samples": [
            {"full_name": fn, "stars": st, "reason": rs} for st, fn, rs in dropped_gh_samples[:30]
        ],
        "hygiene": {
            "unspecified_license_count": unspec_lic,
            "unspecified_license_pct": round(100.0 * unspec_lic / max(1, len(verified_records)), 2),
            "other_language_count": other_lang,
            "other_language_pct": round(100.0 * other_lang / max(1, len(verified_records)), 2),
            "malformed_homepage_count": malformed_hp,
            "case_duplicate_licenses": lic_lower_dups,
            "case_duplicate_languages": lang_lower_dups,
            "unique_full_names": len({r["full_name"].lower() for r in verified_records}),
            "no_subfield_count": sum(1 for r in verified_records if not r["sub_idxs"]),
        },
        "tool_consolidation": tool_stats,
        "platforms": {p["id"]: p["count"] for p in platforms_meta},
        "domains": {d["id"]: d["count"] for d in domains_meta},
        "thinnest_subcategories": [{"id": sid, "count": cnt} for sid, cnt in thinnest_subs[:10]],
        "repos_json_bytes": (PUBLIC_DATA_DIR / "repos.json").stat().st_size,
    }
    write_json_atomic(STATE_DIR / "quality_report.json", quality_report, indent=2)

    size_mb = (PUBLIC_DATA_DIR / "repos.json").stat().st_size / (1024 * 1024)
    active_plats = sum(1 for p in platforms_meta if p["count"] > 0)
    print(
        f"MERGE v2 DONE! Total={len(verified_records)} (GitHub={plat_counts[0]}, Non-GitHub={non_github_count}) | "
        f"Platforms={active_plats}/13 | NicheGems={len(niche_gems)} | FilteredOut={filtered_out} | "
        f"repos.json={size_mb:.2f} MB"
    )
    for p in platforms_meta:
        print(f"  Platform {p['id']:<16} -> {p['count']:>6}")
    if reject_reasons:
        top_rej = sorted(reject_reasons.items(), key=lambda kv: -kv[1])[:8]
        print(f"  Top reject reasons: {top_rej}")


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenChemIndex v2.0 Multi-Platform Merger")
    parser.add_argument("--mode", choices=["full", "weekly"], default="full")
    parser.add_argument(
        "--reclassify",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Re-run taxonomy relevance, classification, and normalizers across existing & carried-over rows",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Re-apply the merge rules to the published snapshot (no new crawl; keeps its sync date)",
    )
    args = parser.parse_args()
    merge_all_platforms(
        mode="weekly" if args.rebuild else args.mode,
        reclassify=False if args.rebuild and args.reclassify is None else args.reclassify,
        rebuild=args.rebuild,
    )


if __name__ == "__main__":
    main()
