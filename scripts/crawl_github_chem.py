"""
OpenChemIndex 7-Channel Exhaustive GitHub Chemistry Crawler.

Channels:
  1. Curated seeds (data/seeds.json)
  2. Curated + dynamically discovered Awesome Lists (REST README fetch)
  3. Chemistry Organizations & Research Groups (REST /users/{org}/repos + auto-org expansion)
  4. External Scientific & Package Registries (JOSS, crates.io, npm)
  5. Exhaustive GitHub GraphQL Sharded Topic Search (110+ strict + ambiguous topics)
  6. Deep README & Name/Description Precision Search (catches zero-topic gems like nmrtist/plotium)
  7. Batch GraphQL Hydration (40 repos/query) + Weekly Incremental Diffing

Supports:
  --mode full    Full exhaustive crawl (recommended locally with gh auth token)
  --mode weekly  Fast weekly sync for GitHub Actions (incremental search + batched re-hydration)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
STATE_DIR = DATA_DIR / "state"
PUBLIC_DATA_DIR = ROOT_DIR / "public" / "data"
CACHE_DIR = ROOT_DIR / ".cache"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taxonomy import (  # noqa: E402
    DOMAINS,
    DOMAIN_INDEX,
    MEGA_NON_CHEM_ORGS as TAXONOMY_MEGA_NON_CHEM_ORGS,
    SUBCATEGORY_INDEX,
    SUBCATEGORY_LIST,
    classify_repo,
    compute_quality_and_flags,
    days_since,
    score_chemistry_relevance,
)
from http_utils import (  # noqa: E402
    ResponseTooLargeError,
    UnsafeURLError,
    read_response_bytes,
    safe_urlopen,
    write_json_atomic,
)
from normalizers import (  # noqa: E402
    normalize_homepage as canon_homepage,
    normalize_language as canon_language,
    normalize_license as canon_license,
)

VALID_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

GITHUB_URL_RE = re.compile(
    r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",
    re.IGNORECASE,
)

NON_REPO_SEGMENTS = {
    "topics", "orgs", "users", "marketplace", "sponsors", "features", "enterprise",
    "pricing", "about", "login", "signup", "settings", "explore", "trending",
    "collections", "events", "security", "solutions", "apps", "search",
}

MEGA_NON_CHEM_ORGS = set(TAXONOMY_MEGA_NON_CHEM_ORGS) | {
    "scipy", "numpy", "pandas-dev", "matplotlib", "jupyter", "conda-forge",
    "bioconda", "github", "docker", "kubernetes", "rust-lang", "golang", "nodejs",
    "vercel", "netlify", "cloudflare", "oracle", "redhat", "canonical", "mozilla",
}

GRAPHQL_SEARCH_QUERY = """
query($q: String!, $cursor: String) {
  rateLimit { remaining resetAt }
  search(query: $q, type: REPOSITORY, first: 100, after: $cursor) {
    repositoryCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on Repository {
        nameWithOwner
        description
        stargazerCount
        forkCount
        isArchived
        isFork
        createdAt
        pushedAt
        homepageUrl
        primaryLanguage { name }
        licenseInfo { spdxId }
        repositoryTopics(first: 15) { nodes { topic { name } } }
        latestRelease { tagName publishedAt }
      }
    }
  }
}
"""

SOURCES = ["topic", "readme", "org", "awesome", "joss", "crates", "npm", "seed"]
SOURCE_BIT = {s: (1 << i) for i, s in enumerate(SOURCES)}

SEARCH_WORKERS = max(1, int(os.environ.get("CRAWLER_SEARCH_WORKERS", "4")))
SEARCH_INTERVAL = float(os.environ.get("CRAWLER_SEARCH_INTERVAL", "0.7"))
HYDRATE_WORKERS = max(1, int(os.environ.get("CRAWLER_HYDRATE_WORKERS", "4")))
HYDRATE_BATCH_SIZE = max(1, min(100, int(os.environ.get("CRAWLER_HYDRATE_BATCH_SIZE", "80"))))
DISCOVERY_WORKERS = max(1, int(os.environ.get("CRAWLER_DISCOVERY_WORKERS", "4")))

_DISCOVERY_DEADLINE: float | None = None
_DEADLINE_NOTED = [False]
_DEADLINE_LOCK = threading.Lock()


def set_discovery_budget(minutes: float) -> None:
    global _DISCOVERY_DEADLINE
    with _DEADLINE_LOCK:
        _DISCOVERY_DEADLINE = time.monotonic() + minutes * 60 if minutes > 0 else None
        _DEADLINE_NOTED[0] = False


def past_deadline() -> bool:
    if _DISCOVERY_DEADLINE is None or time.monotonic() < _DISCOVERY_DEADLINE:
        return False
    with _DEADLINE_LOCK:
        if not _DEADLINE_NOTED[0]:
            _DEADLINE_NOTED[0] = True
            print("::warning::Discovery budget spent; skipping remaining search channels and moving to hydration.", flush=True)
    return True


def get_github_token() -> str:
    for env_key in ("CRAWLER_TOKEN", "GH_PAT", "GITHUB_TOKEN"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    try:
        tok = subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL).strip()
        if tok:
            return tok
    except Exception:
        pass
    raise RuntimeError("No GitHub token found in CRAWLER_TOKEN / GH_PAT / GITHUB_TOKEN or `gh auth token`.")


class HttpClient:
    def __init__(self, token: str):
        self.token = token
        self.gql_remaining = 5000
        self.gql_reset_at = ""
        self.search_calls = 0
        self._next_search_ts = 0.0
        self._pace_lock = threading.Lock()
        self._gql_lock = threading.Lock()
        self._gql_backoff_until = 0.0
        self._next_gql_ts = 0.0

    def search_pace(self, min_interval: float = SEARCH_INTERVAL) -> None:
        with self._pace_lock:
            now = time.monotonic()
            start = max(now, self._next_search_ts)
            self._next_search_ts = start + min_interval
            self.search_calls += 1
        if start > now:
            time.sleep(start - now)

    def _adaptive_gql_interval(self, remaining: int) -> float:
        if remaining >= 500:
            return 0.0
        if remaining >= 200:
            return 0.15
        if remaining >= 60:
            return 0.5
        return 1.0

    def wait_for_gql_budget(self) -> None:
        with self._gql_lock:
            now = time.monotonic()
            start = max(now, self._gql_backoff_until, self._next_gql_ts)
            interval = self._adaptive_gql_interval(self.gql_remaining)
            self._next_gql_ts = start + interval
        if start > now:
            time.sleep(start - now)

    def record_gql_backoff(self, wait_seconds: float, reason: str = "") -> float:
        wait_seconds = max(0.0, float(wait_seconds))
        log_msg = ""
        with self._gql_lock:
            now = time.monotonic()
            target = now + wait_seconds
            if target > self._gql_backoff_until:
                self._gql_backoff_until = target
                if reason:
                    log_msg = f"  [GraphQL] {reason}; pausing workers for {int(wait_seconds)}s..."
            effective_wait = max(0.0, self._gql_backoff_until - now)
        if log_msg:
            print(log_msg, flush=True)
        return effective_wait

    def update_gql_rate_limit(self, rl: dict[str, Any]) -> None:
        sleep_for = 0.0
        with self._gql_lock:
            if rl.get("remaining") is not None:
                self.gql_remaining = int(rl["remaining"])
            if rl.get("resetAt"):
                self.gql_reset_at = str(rl["resetAt"])
            remaining = self.gql_remaining
            reset_at = rl.get("resetAt")
        if remaining < 60 and reset_at:
            try:
                reset = datetime.strptime(str(reset_at), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                wait = min(3700, max(5, int((reset - datetime.now(timezone.utc)).total_seconds()) + 5))
                sleep_for = self.record_gql_backoff(wait, f"point budget low ({remaining})")
            except ValueError:
                pass
        if sleep_for > 0:
            time.sleep(sleep_for)

    def request_json(
        self,
        url: str,
        method: str = "GET",
        body: dict[str, Any] | None = None,
        github_auth: bool = False,
        retries: int = 4,
    ) -> Any:
        headers = {
            "User-Agent": "OpenChemIndex-Crawler/1.0 (+https://github.com/FelixJiashengFu/open-chem-index)",
            "Accept": "application/json",
        }
        if github_auth:
            headers["Authorization"] = f"Bearer {self.token}"
            headers["Accept"] = "application/vnd.github+json"
            headers["X-GitHub-Api-Version"] = "2022-11-28"
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        for attempt in range(retries):
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with safe_urlopen(req, timeout=30) as resp:
                    raw = read_response_bytes(resp).decode("utf-8", errors="replace")
                    return json.loads(raw)
            except (UnsafeURLError, ResponseTooLargeError):
                return None
            except urllib.error.HTTPError as e:
                status = e.code
                if status in (404, 410, 451):
                    return None
                if status in (403, 429, 500, 502, 503, 504):
                    wait = min(20, 2 ** (attempt + 1))
                    if status in (403, 429):
                        retry_after = e.headers.get("Retry-After") if e.headers else None
                        reset = e.headers.get("X-RateLimit-Reset") if e.headers else None
                        remaining = e.headers.get("X-RateLimit-Remaining") if e.headers else None
                        if retry_after and retry_after.isdigit():
                            wait = min(90, int(retry_after) + 1)
                        elif remaining == "0" and reset and reset.isdigit():
                            wait = max(5, min(900, int(reset) - int(time.time()) + 2))
                        else:
                            wait = 30
                    if github_auth and status in (403, 429) and url == "https://api.github.com/graphql":
                        wait = self.record_gql_backoff(wait, f"HTTP {status} rate limit")
                    print(f"  [HTTP {status}] waiting {int(wait)}s before retry ({attempt + 1}/{retries})...", flush=True)
                    time.sleep(wait)
                    continue
                return None
            except Exception:
                if attempt == retries - 1:
                    return None
                time.sleep(2 ** attempt)
        return None

    def graphql(self, query: str, variables: dict[str, Any] | None = None, is_search: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {"query": query}
        if variables:
            payload["variables"] = variables
        for attempt in range(3):
            self.wait_for_gql_budget()
            if is_search:
                self.search_pace()
            res = self.request_json("https://api.github.com/graphql", method="POST", body=payload, github_auth=True)
            if not isinstance(res, dict):
                return {}
            errs = res.get("errors") or []
            if errs and not res.get("data") and any(
                "rate limit" in str(e.get("message", "")).lower() or "abuse" in str(e.get("message", "")).lower()
                for e in errs
            ):
                wait = self.record_gql_backoff(60.0, "secondary rate limit")
                if wait > 0:
                    time.sleep(wait)
                continue
            rl = (res.get("data") or {}).get("rateLimit")
            if rl and isinstance(rl, dict):
                self.update_gql_rate_limit(rl)
            return res
        return {}


def normalize_repo_node(node: dict[str, Any]) -> dict[str, Any] | None:
    if not node or not isinstance(node, dict):
        return None
    full_name = node.get("nameWithOwner")
    if not full_name or "/" not in full_name:
        return None
    topics = []
    rt = node.get("repositoryTopics") or {}
    for tnode in rt.get("nodes") or []:
        tname = ((tnode or {}).get("topic") or {}).get("name")
        if tname:
            topics.append(tname)
    rel = node.get("latestRelease") or {}
    lic = node.get("licenseInfo") or {}
    lang = node.get("primaryLanguage") or {}
    spdx = lic.get("spdxId") or ""
    if spdx == "NOASSERTION":
        spdx = ""
    return {
        "full_name": full_name,
        "description": (node.get("description") or "").strip(),
        "stars": int(node.get("stargazerCount") or 0),
        "forks": int(node.get("forkCount") or 0),
        "language": canon_language(lang.get("name") or ""),
        "license": canon_license(spdx),
        "is_archived": bool(node.get("isArchived")),
        "is_fork": bool(node.get("isFork")),
        "created_at": node.get("createdAt") or "",
        "pushed_at": node.get("pushedAt") or "",
        "homepage": canon_homepage(node.get("homepageUrl") or ""),
        "topics": topics,
        "release_tag": (rel.get("tagName") or "").strip(),
        "release_date": (rel.get("publishedAt") or "").strip(),
    }


def normalize_rest_repo(item: dict[str, Any]) -> dict[str, Any] | None:
    if not item or not isinstance(item, dict):
        return None
    full_name = item.get("full_name")
    if not full_name or "/" not in full_name:
        return None
    lic = item.get("license") or {}
    spdx = lic.get("spdx_id") or ""
    if spdx == "NOASSERTION":
        spdx = ""
    return {
        "full_name": full_name,
        "description": (item.get("description") or "").strip(),
        "stars": int(item.get("stargazers_count") or 0),
        "forks": int(item.get("forks_count") or 0),
        "language": canon_language(item.get("language") or ""),
        "license": canon_license(spdx),
        "is_archived": bool(item.get("archived")),
        "is_fork": bool(item.get("fork")),
        "created_at": item.get("created_at") or "",
        "pushed_at": item.get("pushed_at") or "",
        "homepage": canon_homepage(item.get("homepage") or ""),
        "topics": list(item.get("topics") or []),
        "release_tag": "",
        "release_date": "",
    }


def clean_repo_slug(owner: str, repo: str) -> str | None:
    owner = owner.strip()
    repo = repo.strip().rstrip(".,);:]\"'")
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not owner or not repo:
        return None
    if owner.lower() in NON_REPO_SEGMENTS:
        return None
    if not re.match(r"^[A-Za-z0-9_.-]+$", owner) or not re.match(r"^[A-Za-z0-9_.-]+$", repo):
        return None
    if repo.lower() in {"issues", "pulls", "wiki", "releases", "actions", "blob", "tree"}:
        return None
    return f"{owner}/{repo}"


class CrawlerState:
    def __init__(self) -> None:
        self.repos: dict[str, dict[str, Any]] = {}
        self.signals: dict[str, set[str]] = {}
        self.pending_slugs: dict[str, set[str]] = {}
        self.channel_counts: dict[str, int] = {s: 0 for s in SOURCES}
        self.aliases: dict[str, str] = {}
        self.unresolved: set[str] = set()
        self.lock = threading.RLock()

    def add_repo(self, repo: dict[str, Any], signal: str) -> None:
        with self.lock:
            self._add_repo(repo, signal)

    def _add_repo(self, repo: dict[str, Any], signal: str) -> None:
        slug = repo["full_name"]
        key = slug.lower()
        existing = self.repos.get(key)
        if existing is None:
            self.repos[key] = repo
        else:
            # Prefer richer node (with release_tag or higher stars)
            if (repo.get("release_tag") and not existing.get("release_tag")) or (
                repo.get("stars", 0) > existing.get("stars", 0)
            ):
                if existing.get("readme_snippet") and not repo.get("readme_snippet"):
                    repo["readme_snippet"] = existing["readme_snippet"]
                self.repos[key] = repo
        self.signals.setdefault(key, set()).add(signal)

    def queue_slug(self, slug: str, signal: str) -> None:
        key = slug.lower()
        with self.lock:
            canonical = self.aliases.get(key)
            if canonical:
                self.signals.setdefault(canonical, set()).add(signal)
                if canonical in self.repos:
                    return
            self.signals.setdefault(key, set()).add(signal)
            if key not in self.repos and key not in self.unresolved:
                self.pending_slugs.setdefault(key, set()).add(slug)

    def mark_unresolved(self, slug: str) -> None:
        with self.lock:
            self.unresolved.add(slug.lower())

    def record_hydrated_repo(self, requested_slug: str, norm: dict[str, Any], default_signal: str | None = None) -> None:
        with self.lock:
            old_key = requested_slug.lower()
            sigs = set(self.signals.get(old_key, set()))
            new_key = norm["full_name"].lower()
            if new_key != old_key:
                self.aliases[old_key] = new_key
                self.signals.setdefault(new_key, set()).update(sigs)
            for sig in (sigs or {default_signal or "seed"}):
                self._add_repo(norm, sig)


# ---------------------------------------------------------------------------
# Discovery Channels
# ---------------------------------------------------------------------------

HIGH_VOLUME_TOPICS = {
    "chemistry", "cheminformatics", "chemoinformatics", "computational-chemistry",
    "quantum-chemistry", "molecular-dynamics", "mass-spectrometry", "materials-science",
    "drug-discovery", "rdkit", "proteomics", "metabolomics", "crystallography",
    "chemical-engineering", "periodic-table", "nmr", "electrochemistry",
    "molecular-docking", "molecular-modeling", "materials-informatics",
    "lab-automation", "smiles",
}


def run_graphql_search_all(
    client: HttpClient,
    query: str,
    max_pages: int = 10,
    start_cursor: str | None = None,
) -> tuple[int, list[dict[str, Any]], str | None]:
    items: list[dict[str, Any]] = []
    cursor = start_cursor
    total_count = 0
    last_next_cursor: str | None = None
    for _ in range(max_pages):
        res = client.graphql(GRAPHQL_SEARCH_QUERY, {"q": query, "cursor": cursor}, is_search=True)
        search = (res.get("data") or {}).get("search")
        if not search:
            break
        total_count = int(search.get("repositoryCount") or 0)
        for node in search.get("nodes") or []:
            norm = normalize_repo_node(node)
            if norm:
                items.append(norm)
        page_info = search.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            last_next_cursor = None
            break
        last_next_cursor = page_info.get("endCursor")
        cursor = last_next_cursor
    return total_count, items, last_next_cursor


def sharded_graphql_search(
    client: HttpClient,
    base_query: str,
    state: CrawlerState,
    signal: str,
    min_stars: int = 0,
    max_pages_per_bucket: int = 4,
) -> int:
    """
    Execute a GitHub GraphQL repository search, continuing from page 1 cursor without
    re-fetching page 1, and sharding by 4 star buckets whenever repositoryCount > 900.
    """
    q0 = f"{base_query} fork:false" + (f" stars:>={min_stars}" if min_stars > 0 else "")
    total, items, next_cursor = run_graphql_search_all(client, q0, max_pages=1)
    if total == 0:
        return 0
    if total <= 900:
        for it in items:
            state.add_repo(it, signal)
        if next_cursor:
            _, rest, _ = run_graphql_search_all(client, q0, max_pages=9, start_cursor=next_cursor)
            for it in rest:
                state.add_repo(it, signal)
            return len(items) + len(rest)
        return len(items)

    buckets = ["stars:>=200", "stars:40..199", "stars:10..39", "stars:2..9"]
    collected = 0
    for b in buckets:
        qb = f"{base_query} fork:false {b}"
        _, bitems, _ = run_graphql_search_all(client, qb, max_pages=max_pages_per_bucket)
        for it in bitems:
            state.add_repo(it, signal)
        collected += len(bitems)
    return collected


def channel_seeds(seeds: list[dict[str, Any]], state: CrawlerState) -> None:
    print(f"[Channel 1] Queuing {len(seeds)} curated seeds...")
    for s in seeds:
        state.queue_slug(s["repo"], "seed")


def channel_awesome_lists(client: HttpClient, awesome_repos: list[str], state: CrawlerState) -> None:
    _, found, _ = run_graphql_search_all(client, "awesome chemistry in:name,description stars:>=15 fork:false", max_pages=1)
    dynamic_lists = [r["full_name"] for r in found]
    all_lists = list(dict.fromkeys(awesome_repos + dynamic_lists))
    print(f"[Channel 2] Parsing {len(all_lists)} Awesome Lists...")
    extracted = 0
    for slug in all_lists:
        state.queue_slug(slug, "awesome")
        data = client.request_json(f"https://api.github.com/repos/{slug}/readme", github_auth=True)
        if not data or "content" not in data:
            continue
        try:
            md = base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        except Exception:
            continue
        for owner, repo in GITHUB_URL_RE.findall(md):
            cleaned = clean_repo_slug(owner, repo)
            if cleaned and cleaned.lower() != slug.lower():
                state.queue_slug(cleaned, "awesome")
                extracted += 1
        time.sleep(0.1)
    print(f"  -> Extracted {extracted} repo links from Awesome Lists")


def channel_chem_orgs(client: HttpClient, orgs: list[str], state: CrawlerState) -> None:
    print(f"[Channel 3] Crawling {len(orgs)} chemistry organizations & research groups...")
    count = 0
    for org in orgs:
        page = 1
        while page <= 5:
            url = f"https://api.github.com/users/{urllib.parse.quote(org)}/repos?per_page=100&type=owner&page={page}"
            items = client.request_json(url, github_auth=True)
            if not isinstance(items, list) or not items:
                break
            for it in items:
                norm = normalize_rest_repo(it)
                if norm and not norm["is_fork"]:
                    state.add_repo(norm, "org")
                    count += 1
            if len(items) < 100:
                break
            page += 1
        time.sleep(0.08)
    print(f"  -> Discovered {count} repos from chemistry orgs")


def channel_external_registries(client: HttpClient, cfg: dict[str, Any], state: CrawlerState) -> None:
    print("[Channel 4] Querying JOSS, crates.io, and npm registries...")
    joss_count = 0
    for tag in cfg.get("joss_tags", []):
        for page in range(1, 15):
            url = f"https://joss.theoj.org/papers/tagged/{urllib.parse.quote(tag)}.json?page={page}"
            arr = client.request_json(url)
            if not isinstance(arr, list) or not arr:
                break
            for paper in arr:
                repo_url = paper.get("software_repository") or ""
                m = GITHUB_URL_RE.search(repo_url)
                if m:
                    cleaned = clean_repo_slug(m.group(1), m.group(2))
                    if cleaned:
                        state.queue_slug(cleaned, "joss")
                        joss_count += 1
            if len(arr) < 10:
                break
            time.sleep(0.12)

    crates_count = 0
    pkg_installs: dict[str, str] = {}
    for q in cfg.get("crates_queries", []):
        for page in range(1, 4):
            url = f"https://crates.io/api/v1/crates?q={urllib.parse.quote(q)}&per_page=100&page={page}"
            d = client.request_json(url)
            crates = (d or {}).get("crates") or []
            if not crates:
                break
            for c in crates:
                repo_url = c.get("repository") or ""
                crate_id = (c.get("id") or c.get("name") or "").strip()
                m = GITHUB_URL_RE.search(repo_url)
                if m:
                    cleaned = clean_repo_slug(m.group(1), m.group(2))
                    if cleaned:
                        state.queue_slug(cleaned, "crates")
                        if crate_id:
                            pkg_installs.setdefault(cleaned.lower(), f"cargo add {crate_id}")
                        crates_count += 1
            if len(crates) < 100:
                break
            time.sleep(0.25)

    npm_count = 0
    for q in cfg.get("npm_queries", []):
        url = f"https://registry.npmjs.org/-/v1/search?text={urllib.parse.quote(q)}&size=250"
        d = client.request_json(url)
        objs = (d or {}).get("objects") or []
        for obj in objs:
            pkg_obj = (obj or {}).get("package") or {}
            links = pkg_obj.get("links") or {}
            pkg_name = (pkg_obj.get("name") or "").strip()
            repo_url = links.get("repository") or ""
            m = GITHUB_URL_RE.search(repo_url)
            if m:
                cleaned = clean_repo_slug(m.group(1), m.group(2))
                if cleaned:
                    state.queue_slug(cleaned, "npm")
                    if pkg_name:
                        pkg_installs.setdefault(cleaned.lower(), f"npm install {pkg_name}")
                    npm_count += 1
        time.sleep(0.15)

    if pkg_installs:
        write_json_atomic(CACHE_DIR / "ext_pkg_installs.json", pkg_installs, compact=True)

    print(f"  -> Queued JOSS={joss_count}, crates.io={crates_count}, npm={npm_count}")


def _cap_or_qualifier(qual: str, max_terms: int = 6) -> str:
    """GitHub Search rejects queries with >5 boolean OR operators; cap qualifier terms safely."""
    terms = [part.strip() for part in qual.split(" OR ") if part.strip()]
    return " OR ".join(terms[:max_terms])


def channel_topics(client: HttpClient, cfg: dict[str, Any], state: CrawlerState, mode: str) -> None:
    strict_topics = cfg.get("strict_topics", [])
    ambig_topics = cfg.get("ambiguous_topics", [])
    since_date = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%d")

    if mode == "weekly":
        print(
            f"[Channel 5 - Weekly] Incremental individual topic scan across {len(strict_topics)} topics "
            f"(pushed:>={since_date}, {SEARCH_WORKERS} workers)...",
            flush=True,
        )
        done = [0]

        def one_weekly_topic(t: str) -> None:
            if past_deadline():
                return
            q = f"topic:{t} pushed:>={since_date} fork:false"
            max_pages = 4 if t in HIGH_VOLUME_TOPICS else 2
            _, items, _ = run_graphql_search_all(client, q, max_pages=max_pages)
            for it in items:
                state.add_repo(it, "topic")
            with state.lock:
                done[0] += 1
                k = done[0]
                unique = len(state.repos)
            if k % 20 == 0 or k == len(strict_topics):
                print(
                    f"  [WeeklyTopic {k}/{len(strict_topics)}] unique={unique} gql_rem={getattr(client, 'gql_remaining', 5000)}",
                    flush=True,
                )

        with ThreadPoolExecutor(max_workers=SEARCH_WORKERS) as pool:
            list(pool.map(one_weekly_topic, strict_topics))
        return

    high_vol = [t for t in strict_topics if t in HIGH_VOLUME_TOPICS]
    niche_topics = [t for t in strict_topics if t not in HIGH_VOLUME_TOPICS]

    print(
        f"[Channel 5 - Full] High-volume topics ({len(high_vol)}) + individual niche topics ({len(niche_topics)}) "
        f"+ qualified ({len(ambig_topics)}) ({SEARCH_WORKERS} workers)...",
        flush=True,
    )
    hv_done = [0]
    niche_done = [0]

    def one_high_vol(t: str) -> None:
        if past_deadline():
            return
        cnt = sharded_graphql_search(client, f"topic:{t}", state, "topic", min_stars=0, max_pages_per_bucket=4)
        with state.lock:
            hv_done[0] += 1
            k = hv_done[0]
            unique = len(state.repos)
        print(
            f"  [HighVol {k}/{len(high_vol)}] {t}: +{cnt} (unique={unique}) gql_rem={getattr(client, 'gql_remaining', 5000)}",
            flush=True,
        )

    def one_niche(t: str) -> None:
        if past_deadline():
            return
        q = f"topic:{t} fork:false"
        total, items, next_cur = run_graphql_search_all(client, q, max_pages=1)
        if total <= 900:
            for it in items:
                state.add_repo(it, "topic")
            if next_cur:
                _, rest, _ = run_graphql_search_all(client, q, max_pages=4, start_cursor=next_cur)
                for it in rest:
                    state.add_repo(it, "topic")
        else:
            sharded_graphql_search(client, f"topic:{t}", state, "topic", min_stars=0, max_pages_per_bucket=3)
        with state.lock:
            niche_done[0] += 1
            k = niche_done[0]
            unique = len(state.repos)
        if k % 10 == 0 or k == len(niche_topics):
            print(
                f"  [NicheTopic {k}/{len(niche_topics)}] {t} (total={total}): unique={unique} gql_rem={getattr(client, 'gql_remaining', 5000)}",
                flush=True,
            )

    def one_qualified(item: dict[str, str]) -> None:
        if past_deadline():
            return
        t = item["topic"]
        qual = _cap_or_qualifier(item["qualifier"], max_terms=6)
        cnt = sharded_graphql_search(client, f"topic:{t} ({qual})", state, "topic", min_stars=2, max_pages_per_bucket=3)
        print(f"  [Qualified topic:{t}] +{cnt} (unique={len(state.repos)})", flush=True)

    with ThreadPoolExecutor(max_workers=SEARCH_WORKERS) as pool:
        list(pool.map(one_high_vol, high_vol))
        list(pool.map(one_niche, niche_topics))
        list(pool.map(one_qualified, ambig_topics))


def channel_readme_deep_scan(client: HttpClient, queries: list[str], state: CrawlerState, mode: str) -> None:
    if mode == "weekly":
        since_date = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%d")
        weekly_queries = queries[:20]
        print(
            f"[Channel 6 - Weekly] Running {len(weekly_queries)} precision README queries "
            f"(pushed:>={since_date}, {SEARCH_WORKERS} workers)...",
            flush=True,
        )

        def one_weekly_query(q: str) -> None:
            if past_deadline():
                return
            _, items, _ = run_graphql_search_all(client, f"{q} pushed:>={since_date} fork:false", max_pages=2)
            for it in items:
                state.add_repo(it, "readme")

        with ThreadPoolExecutor(max_workers=SEARCH_WORKERS) as pool:
            list(pool.map(one_weekly_query, weekly_queries))
        return

    print(f"[Channel 6 - Full] Running {len(queries)} precision README queries (top 200 each, {SEARCH_WORKERS} workers)...", flush=True)

    def one_query(q: str) -> None:
        if past_deadline():
            return
        _, items, _ = run_graphql_search_all(client, f"{q} fork:false", max_pages=2)
        for it in items:
            state.add_repo(it, "readme")

    with ThreadPoolExecutor(max_workers=SEARCH_WORKERS) as pool:
        for idx, _ in enumerate(pool.map(one_query, queries), 1):
            if idx % 10 == 0 or idx == len(queries):
                print(
                    f"  [README {idx}/{len(queries)}] unique_candidates={len(state.repos)} gql_rem={getattr(client, 'gql_remaining', 5000)}",
                    flush=True,
                )


def _build_hydrate_query(chunk: list[str]) -> str:
    parts = ["rateLimit { remaining resetAt }"]
    for idx, slug in enumerate(chunk):
        owner, name = slug.split("/", 1)
        parts.append(
            f'r{idx}: repository(owner: "{owner}", name: "{name}") {{ '
            "nameWithOwner description stargazerCount forkCount isArchived isFork "
            "createdAt pushedAt homepageUrl primaryLanguage { name } "
            "licenseInfo { spdxId } "
            "repositoryTopics(first: 15) { nodes { topic { name } } } "
            "latestRelease { tagName publishedAt } "
            "}"
        )
    return "query {\n" + "\n".join(parts) + "\n}"


def hydrate_slugs_graphql(
    client: HttpClient,
    slugs: list[str],
    state: CrawlerState,
    default_signal: str | None = None,
    batch_size: int | None = None,
    max_workers: int | None = None,
) -> None:
    """
    Hydrate repo metadata in configurable batches via GraphQL aliases using a bounded worker pool.
    Handles partial errors gracefully (deleted/renamed repos return null in data) and automatically
    splits batches into smaller chunks on complexity, timeout, or partial response failures.
    """
    valid_slugs = [s.strip() for s in slugs if VALID_SLUG_RE.match(str(s or "").strip())]
    if not valid_slugs:
        return
    bsize = max(1, min(100, int(batch_size if batch_size is not None else HYDRATE_BATCH_SIZE)))
    workers = max(1, int(max_workers if max_workers is not None else HYDRATE_WORKERS))
    chunks = [valid_slugs[i : i + bsize] for i in range(0, len(valid_slugs), bsize)]
    print(
        f"[Channel 7] Hydrating {len(valid_slugs)} repos in {len(chunks)} batches "
        f"(batch_size={bsize}, workers={min(workers, len(chunks))}) via GraphQL...",
        flush=True,
    )

    progress = [0, 0]

    def process_chunk(chunk: list[str]) -> None:
        res = client.graphql(_build_hydrate_query(chunk))
        data = res.get("data") if isinstance(res, dict) else None
        if not isinstance(data, dict) or not data:
            if len(chunk) > 1:
                mid = len(chunk) // 2
                process_chunk(chunk[:mid])
                process_chunk(chunk[mid:])
            return

        missing: list[str] = []
        for idx, slug in enumerate(chunk):
            alias = f"r{idx}"
            if alias not in data:
                missing.append(slug)
                continue
            node = data.get(alias)
            if node is None:
                state.mark_unresolved(slug)
            else:
                norm = normalize_repo_node(node)
                if norm:
                    state.record_hydrated_repo(slug, norm, default_signal=default_signal)

        if missing:
            if len(missing) < len(chunk):
                process_chunk(missing)
            elif len(chunk) > 1:
                mid = len(chunk) // 2
                process_chunk(chunk[:mid])
                process_chunk(chunk[mid:])

    def run_top_batch(chunk: list[str]) -> None:
        process_chunk(chunk)
        with state.lock:
            progress[0] += 1
            progress[1] += len(chunk)
            done_batches, done_slugs = progress[0], progress[1]
            total_repos = len(state.repos)
        if done_batches % 25 == 0 or done_batches == len(chunks):
            print(
                f"  [Hydrate {done_slugs}/{len(valid_slugs)}] batches={done_batches}/{len(chunks)} "
                f"total_repos={total_repos} gql_rem={getattr(client, 'gql_remaining', 5000)}",
                flush=True,
            )

    if workers <= 1 or len(chunks) <= 1:
        for chunk in chunks:
            run_top_batch(chunk)
    else:
        with ThreadPoolExecutor(max_workers=min(workers, len(chunks))) as pool:
            list(pool.map(run_top_batch, chunks))


def enrich_sparse_readmes(client: HttpClient, slugs: list[str], state: CrawlerState) -> None:
    """
    For repos with empty topics and short/generic descriptions (like nmrtist/plotium),
    fetch first 1500 chars of README.md in batches of 30 so taxonomy classification is accurate.
    """
    valid_slugs = [s.strip() for s in slugs if VALID_SLUG_RE.match(str(s or "").strip())]
    if not valid_slugs:
        return
    print(f"Enriching README snippets for {len(valid_slugs)} sparse-metadata repos...")
    for i in range(0, len(valid_slugs), 30):
        chunk = valid_slugs[i : i + 30]
        parts = []
        for idx, slug in enumerate(chunk):
            owner, name = slug.split("/", 1)
            parts.append(
                f'r{idx}: repository(owner: "{owner}", name: "{name}") {{ '
                'readme: object(expression: "HEAD:README.md") { ... on Blob { text } } '
                "}"
            )
        res = client.graphql("query {\n" + "\n".join(parts) + "\n}")
        data = res.get("data") or {}
        for idx, slug in enumerate(chunk):
            node = data.get(f"r{idx}") or {}
            blob = node.get("readme") or {}
            txt = blob.get("text")
            if txt and slug.lower() in state.repos:
                state.repos[slug.lower()]["readme_snippet"] = txt[:1500]
        time.sleep(0.18)


def auto_expand_orgs(client: HttpClient, existing_orgs: set[str], state: CrawlerState, limit: int = 40) -> None:
    owner_counts: dict[str, int] = {}
    for key, repo in state.repos.items():
        if repo.get("stars", 0) < 3:
            continue
        owner = repo["full_name"].split("/")[0]
        ol = owner.lower()
        if ol in existing_orgs or ol in MEGA_NON_CHEM_ORGS:
            continue
        topics = {t.lower() for t in repo.get("topics", [])}
        if topics or "readme" in state.signals.get(key, set()):
            owner_counts[owner] = owner_counts.get(owner, 0) + 1

    top_owners = [o for o, c in sorted(owner_counts.items(), key=lambda kv: -kv[1]) if c >= 3][:limit]
    if top_owners:
        print(f"[Auto-Org Expansion] Crawling {len(top_owners)} newly discovered chemistry owners...")
        channel_chem_orgs(client, top_owners, state)


# ---------------------------------------------------------------------------
# Serialization & Weekly Changelog
# ---------------------------------------------------------------------------

def build_outputs(
    state: CrawlerState,
    seeds_map: dict[str, dict[str, Any]],
    chem_orgs: set[str],
    mode: str,
) -> None:
    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    today_str = now.strftime("%Y-%m-%d")

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)

    history_path = STATE_DIR / "repo_history.json"
    if history_path.exists():
        history: dict[str, dict[str, Any]] = json.loads(history_path.read_text(encoding="utf-8"))
    else:
        history = {}

    is_bootstrap = len(history) == 0

    verified_records: list[dict[str, Any]] = []
    filtered_out = 0

    for key, repo in state.repos.items():
        sigs = state.signals.get(key, set())
        seed_entry = seeds_map.get(key)
        accepted, rel_score, _ = score_chemistry_relevance(repo, sigs, seed_entry=seed_entry, chem_orgs=chem_orgs)
        if not accepted:
            filtered_out += 1
            continue

        primary_dom, doms, subs, is_awesome = classify_repo(repo, sigs, seed_entry=seed_entry)
        p_days = days_since(repo.get("pushed_at"), now)
        c_days = days_since(repo.get("created_at"), now)

        prev = history.get(key)
        if prev is None:
            first_seen = today_str
            stars_delta = 0
            if not is_bootstrap:
                repo["newly_discovered"] = True
        else:
            first_seen = prev.get("f", today_str)
            stars_delta = max(0, int(repo.get("stars") or 0) - int(prev.get("s") or 0))

        quality, flags = compute_quality_and_flags(
            repo,
            relevance_score=rel_score,
            pushed_days_ago=p_days,
            created_days_ago=c_days,
            signals=sigs,
            is_awesome=is_awesome,
        )

        # Update history
        history[key] = {"s": int(repo.get("stars") or 0), "f": first_seen}

        dom_mask = 0
        for d_id in doms:
            if d_id in DOMAIN_INDEX:
                dom_mask |= 1 << DOMAIN_INDEX[d_id]
        src_mask = 0
        for s_name in sigs:
            base_s = s_name.split(":")[0]
            if base_s in SOURCE_BIT:
                src_mask |= SOURCE_BIT[base_s]
        sub_idxs = [SUBCATEGORY_INDEX[s] for s in subs if s in SUBCATEGORY_INDEX]

        verified_records.append(
            {
                "full_name": repo["full_name"],
                "desc": (repo.get("description") or "")[:240],
                "stars": int(repo.get("stars") or 0),
                "forks": int(repo.get("forks") or 0),
                "language": repo.get("language") or "Other",
                "license": repo.get("license") or "",
                "pushed_days": p_days,
                "created_date": (repo.get("created_at") or "")[:10],
                "flags": flags,
                "primary_dom_idx": DOMAIN_INDEX[primary_dom],
                "dom_mask": dom_mask,
                "sub_idxs": sub_idxs,
                "src_mask": src_mask,
                "topics": [t for t in (repo.get("topics") or [])[:10]],
                "homepage": repo.get("homepage") or "",
                "release_tag": repo.get("release_tag") or "",
                "release_date": (repo.get("release_date") or "")[:10],
                "stars_delta": stars_delta,
                "quality": quality,
                "first_seen": first_seen,
            }
        )

    # Sort deterministically by quality_score desc, stars desc
    verified_records.sort(key=lambda r: (-r["quality"], -r["stars"], r["full_name"].lower()))

    # Build lookup tables & counts
    lang_counts: dict[str, int] = {}
    lic_counts: dict[str, int] = {}
    dom_counts = [0] * len(DOMAINS)
    sub_counts = [0] * len(SUBCATEGORY_LIST)
    channel_stats = {s: 0 for s in SOURCES}

    for r in verified_records:
        lang_counts[r["language"]] = lang_counts.get(r["language"], 0) + 1
        lic_counts[r["license"]] = lic_counts.get(r["license"], 0) + 1
        for di in range(len(DOMAINS)):
            if r["dom_mask"] & (1 << di):
                dom_counts[di] += 1
        for si in r["sub_idxs"]:
            sub_counts[si] += 1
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
        rows.append(
            [
                r["full_name"],
                r["desc"],
                r["stars"],
                r["forks"],
                lang_idx_map[r["language"]],
                lic_idx_map.get(r["license"], 0),
                r["pushed_days"],
                r["created_date"],
                r["flags"],
                r["primary_dom_idx"],
                r["dom_mask"],
                r["sub_idxs"],
                r["src_mask"],
                r["topics"],
                r["homepage"],
                r["release_tag"],
                r["stars_delta"],
                r["quality"],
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

    weekly_new = [r for r in verified_records if r["flags"] & 2]
    niche_gems = [r for r in verified_records if r["flags"] & 4]
    rising_repos = sorted([r for r in verified_records if r["stars_delta"] > 0], key=lambda x: (-x["stars_delta"], -x["stars"]))
    if not rising_repos:
        # On bootstrap, showcase active fast-moving repos pushed in last 14 days
        rising_repos = sorted([r for r in verified_records if r["pushed_days"] <= 14], key=lambda x: (-x["quality"], -x["stars"]))

    recent_releases = sorted(
        [r for r in verified_records if r["release_tag"] and r["release_date"]],
        key=lambda x: (x["release_date"], x["stars"]),
        reverse=True,
    )

    meta_out = {
        "v": 1,
        "generated_at": now_iso,
        "next_scheduled_sync": next_mon.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_mode": mode,
        "total_repos": len(verified_records),
        "total_candidates_scanned": len(state.repos),
        "filtered_out_count": filtered_out,
        "weekly_new_count": len(weekly_new),
        "weekly_rising_count": len(rising_repos),
        "niche_gems_count": len(niche_gems),
        "domains": domains_meta,
        "languages": [{"name": l, "count": lang_counts[l]} for l in lang_list],
        "licenses": [{"name": l or "Unspecified", "count": lic_counts.get(l, 0)} for l in lic_list],
        "sources": SOURCES,
        "channel_stats": channel_stats,
    }

    repos_out = {
        "v": 1,
        "fields": [
            "fullName", "desc", "stars", "forks", "langIdx", "licIdx",
            "pushedDays", "createdDate", "flags", "primaryDomIdx", "domMask",
            "subIdxs", "srcMask", "topics", "homepage", "releaseTag",
            "starsDelta", "quality",
        ],
        "rows": rows,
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
        "new_count": len(weekly_new),
        "rising_count": len(rising_repos),
    }
    sync_history = ([sync_entry] + [h for h in prev_history_log if h.get("date") != today_str])[:24]

    def compact_digest(r: dict[str, Any]) -> dict[str, Any]:
        return {
            "full_name": r["full_name"],
            "desc": r["desc"],
            "stars": r["stars"],
            "stars_delta": r["stars_delta"],
            "language": r["language"],
            "domain": DOMAINS[r["primary_dom_idx"]]["id"],
            "release_tag": r["release_tag"],
            "release_date": r["release_date"],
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
    write_json_atomic(changelog_path, changelog_out, indent=2)
    write_json_atomic(history_path, history, compact=True)

    print(
        f"DONE! Verified={len(verified_records)} | FilteredOut={filtered_out} | "
        f"NicheGems={len(niche_gems)} | repos.json={((PUBLIC_DATA_DIR / 'repos.json').stat().st_size / (1024*1024)):.2f} MB"
    )


def save_checkpoint(state: CrawlerState, phase: str) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cp = {
        "phase": phase,
        "repos": state.repos,
        "signals": {k: list(v) for k, v in state.signals.items()},
        "pending_slugs": {k: list(v) for k, v in state.pending_slugs.items()},
    }
    (CACHE_DIR / "crawl_checkpoint.json").write_text(json.dumps(cp, ensure_ascii=False), encoding="utf-8")


def run_discovery_channels(
    tasks: list[tuple[str, Callable[[], None]]],
    max_workers: int | None = None,
) -> None:
    """Execute independent discovery channels concurrently with a bounded worker pool."""
    if not tasks:
        return
    workers = max(1, int(max_workers if max_workers is not None else DISCOVERY_WORKERS))
    if workers <= 1 or len(tasks) <= 1:
        for _, fn in tasks:
            fn()
        return
    with ThreadPoolExecutor(max_workers=min(workers, len(tasks))) as pool:
        futures = [pool.submit(fn) for _, fn in tasks]
        for fut in futures:
            fut.result()


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenChemIndex 7-Channel GitHub Chemistry Crawler")
    parser.add_argument("--mode", choices=["full", "weekly"], default="full")
    args = parser.parse_args()

    token = get_github_token()
    client = HttpClient(token)

    seeds_list: list[dict[str, Any]] = json.loads((DATA_DIR / "seeds.json").read_text(encoding="utf-8"))
    seeds_map = {s["repo"].lower(): s for s in seeds_list}
    cfg: dict[str, Any] = json.loads((DATA_DIR / "sources_config.json").read_text(encoding="utf-8"))
    chem_orgs = set(cfg.get("chem_orgs", []))

    set_discovery_budget(float(os.environ.get("CRAWLER_DISCOVERY_BUDGET_MIN", "60" if args.mode == "weekly" else "170")))
    state = CrawlerState()

    # In weekly mode, pre-load existing catalog slugs so we refresh & preserve all existing verified repos
    existing_repos_file = PUBLIC_DATA_DIR / "repos.json"
    if args.mode == "weekly" and existing_repos_file.exists():
        try:
            existing_data = json.loads(existing_repos_file.read_text(encoding="utf-8"))
            for row in existing_data.get("rows", []):
                # Skip non-GitHub rows in v2 catalogs (platformIdx != 0)
                if len(row) > 18 and int(row[18]) != 0:
                    continue
                slug = row[0]
                src_mask = int(row[12])
                for si_idx, s_name in enumerate(SOURCES):
                    if src_mask & (1 << si_idx):
                        state.queue_slug(slug, s_name)
                if slug.lower() not in state.pending_slugs:
                    state.queue_slug(slug, "topic")
            print(f"[Weekly Preload] Queued {len(state.pending_slugs)} existing repos for batched re-hydration.")
        except Exception as e:
            print(f"[Weekly Preload] Warning: could not read existing repos.json ({e})")

    # Run discovery channels
    channel_seeds(seeds_list, state)

    def _github_discovery() -> None:
        channel_awesome_lists(client, cfg.get("awesome_lists", []), state)
        channel_chem_orgs(client, cfg.get("chem_orgs", []), state)

    run_discovery_channels([
        ("github_discovery", _github_discovery),
        ("external_registries", lambda: channel_external_registries(client, cfg, state)),
    ])
    if args.mode == "full":
        save_checkpoint(state, "channels_1_4")

    channel_topics(client, cfg, state, args.mode)
    if args.mode == "full":
        save_checkpoint(state, "channel_5")

    channel_readme_deep_scan(client, cfg.get("readme_queries", []), state, args.mode)
    if args.mode == "full":
        save_checkpoint(state, "channel_6")
        auto_expand_orgs(client, {o.lower() for o in chem_orgs}, state, limit=35)

    # Hydrate all queued slugs (from seeds, awesome, external registries, and weekly preload)
    to_hydrate = [
        next(iter(slug_set))
        for key, slug_set in state.pending_slugs.items()
        if key not in state.repos
    ]
    hydrate_slugs_graphql(client, to_hydrate, state)

    # Enrich sparse-metadata repos (no topics + short desc) that came from seeds/orgs/awesome/joss
    sparse_slugs = [
        r["full_name"]
        for key, r in state.repos.items()
        if not r.get("topics")
        and len(r.get("description") or "") < 65
        and not r.get("readme_snippet")
        and (state.signals.get(key, set()) & {"seed", "org", "joss", "awesome"})
    ][:300]
    enrich_sparse_readmes(client, sparse_slugs, state)

    build_outputs(state, seeds_map, chem_orgs, args.mode)


if __name__ == "__main__":
    main()
