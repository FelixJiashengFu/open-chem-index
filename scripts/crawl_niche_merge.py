"""
Crawl niche strict chemistry topics via GitHub REST Search API (separate 30 req/min
rate limit from GraphQL) and merge them with the main crawler output (task-151's
.cache/crawl_checkpoint.json + public/data/repos.json) through scripts/taxonomy.py.

Usage:
  python -u scripts/crawl_niche_merge.py --crawl-only
  python -u scripts/crawl_niche_merge.py --merge-only
  python -u scripts/crawl_niche_merge.py --wait-and-merge --log-path <task-151.log>
"""

from __future__ import annotations

import argparse
import json
import sys
import time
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
EXTRA_CACHE_PATH = CACHE_DIR / "niche_topics_extra.json"
CHECKPOINT_PATH = CACHE_DIR / "crawl_checkpoint.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_utils import (  # noqa: E402
    ResponseTooLargeError,
    UnsafeURLError,
    read_response_bytes,
    safe_urlopen,
)
from crawl_github_chem import (  # noqa: E402
    HIGH_VOLUME_TOPICS,
    SOURCES,
    CrawlerState,
    HttpClient,
    build_outputs,
    enrich_sparse_readmes,
    get_github_token,
    hydrate_slugs_graphql,
    normalize_rest_repo,
)

# Extra niche/priority topics to guarantee inclusion alongside all non-high-volume strict_topics
PRIORITY_NICHE_TOPICS = [
    "chemistry-plotter",
    "nmr-spectroscopy",
    "analytical-chemistry",
    "organic-chemistry",
    "physical-chemistry",
    "inorganic-chemistry",
    "spectroscopy",
    "raman",
    "xrd",
    "xps",
    "chromatography",
    "catalysis",
    "retrosynthesis",
    "calphad",
    "mof",
    "pyscf",
    "psi4",
    "cp2k",
    "xtb",
    "openmm",
    "gromacs",
    "lammps",
    "mdanalysis",
    "pymatgen",
    "pybamm",
    "cantera",
    "coolprop",
    "opentrons",
    "chemdraw",
    "stoichiometry",
    "ai4chemistry",
    "llm4chem",
]


def get_target_niche_topics(cfg: dict[str, Any]) -> list[str]:
    strict_topics = cfg.get("strict_topics", [])
    niche = [t for t in strict_topics if t not in HIGH_VOLUME_TOPICS]
    seen = set(niche)
    for t in PRIORITY_NICHE_TOPICS:
        if t not in seen:
            niche.append(t)
            seen.add(t)
    return niche


class RestSearchClient:
    """Dedicated GitHub REST Search API client paced at >=2.1s/call (30 req/min limit)."""

    def __init__(self, token: str, min_interval: float = 2.1):
        self.token = token
        self.min_interval = min_interval
        self._last_ts = 0.0
        self.calls = 0

    def _pace(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_ts
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_ts = time.monotonic()

    def search_repositories(self, query: str, page: int = 1, per_page: int = 100) -> dict[str, Any] | None:
        url = (
            "https://api.github.com/search/repositories?"
            + urllib.parse.urlencode(
                {
                    "q": query,
                    "sort": "stars",
                    "order": "desc",
                    "per_page": str(per_page),
                    "page": str(page),
                }
            )
        )
        headers = {
            "User-Agent": "OpenChemIndex-NicheCrawler/1.0 (+https://github.com/FelixJiashengFu/open-chem-index)",
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        for attempt in range(5):
            self._pace()
            req = urllib.request.Request(url, headers=headers, method="GET")
            try:
                self.calls += 1
                with safe_urlopen(req, timeout=25) as resp:
                    rem = resp.headers.get("X-RateLimit-Remaining")
                    reset = resp.headers.get("X-RateLimit-Reset")
                    raw = read_response_bytes(resp).decode("utf-8", errors="replace")
                    data = json.loads(raw)
                    if rem is not None and rem.isdigit() and int(rem) <= 1 and reset and reset.isdigit():
                        wait_s = max(2, int(reset) - int(time.time()) + 2)
                        wait_s = min(wait_s, 65)
                        print(f"  [RateLimit] search remaining={rem}, sleeping {wait_s}s until reset...")
                        time.sleep(wait_s)
                    return data
            except (UnsafeURLError, ResponseTooLargeError):
                return None
            except urllib.error.HTTPError as e:
                status = e.code
                if status in (404, 422):
                    body = ""
                    try:
                        body = e.read().decode("utf-8", errors="replace")[:200]
                    except Exception:
                        pass
                    print(f"  [HTTP {status}] query={query!r} page={page}: {body}")
                    return None
                if status in (403, 429, 500, 502, 503, 504):
                    retry_after = e.headers.get("Retry-After")
                    reset = e.headers.get("X-RateLimit-Reset")
                    if retry_after and retry_after.isdigit():
                        wait_s = min(65, int(retry_after) + 2)
                    elif status in (403, 429) and reset and reset.isdigit():
                        wait_s = max(5, min(65, int(reset) - int(time.time()) + 2))
                    else:
                        wait_s = min(30, 3 * (attempt + 1))
                    print(f"  [HTTP {status}] sleeping {wait_s}s before retry ({attempt + 1}/5)...")
                    time.sleep(wait_s)
                    continue
                raise
            except Exception as exc:
                wait_s = min(20, 2 ** (attempt + 1))
                print(f"  [Error] {exc}; sleeping {wait_s}s before retry ({attempt + 1}/5)...")
                time.sleep(wait_s)
        return None


def save_extra_cache(
    completed_topics: list[str],
    topic_counts: dict[str, dict[str, int]],
    repos: dict[str, dict[str, Any]],
    signals: dict[str, set[str]],
) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "completed_topics": completed_topics,
        "topic_counts": topic_counts,
        "repos": repos,
        "signals": {k: sorted(v) for k, v in signals.items()},
    }
    tmp = EXTRA_CACHE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(EXTRA_CACHE_PATH)


def crawl_niche_topics(max_pages_per_topic: int = 3, resume: bool = True) -> dict[str, Any]:
    cfg: dict[str, Any] = json.loads((DATA_DIR / "sources_config.json").read_text(encoding="utf-8"))
    topics = get_target_niche_topics(cfg)

    completed_topics: list[str] = []
    topic_counts: dict[str, dict[str, int]] = {}
    repos: dict[str, dict[str, Any]] = {}
    signals: dict[str, set[str]] = {}

    if resume and EXTRA_CACHE_PATH.exists():
        try:
            prev = json.loads(EXTRA_CACHE_PATH.read_text(encoding="utf-8"))
            completed_topics = list(prev.get("completed_topics") or [])
            topic_counts = dict(prev.get("topic_counts") or {})
            repos = dict(prev.get("repos") or {})
            signals = {k: set(v) for k, v in (prev.get("signals") or {}).items()}
            print(
                f"[Resume] Loaded {len(completed_topics)} completed topics and "
                f"{len(repos)} unique repos from {EXTRA_CACHE_PATH.name}"
            )
        except Exception as e:
            print(f"[Resume] Warning: failed to load existing cache ({e}); starting fresh.")

    done_set = set(completed_topics)
    token = get_github_token()
    client = RestSearchClient(token, min_interval=2.1)

    print(f"[Niche REST Crawl] Targeting {len(topics)} topics (max {max_pages_per_topic} pages/topic, 2.1s/call)...")
    t0 = time.monotonic()

    for idx, topic in enumerate(topics, 1):
        if topic in done_set:
            continue

        query = f"topic:{topic} fork:false"
        total_count = 0
        fetched = 0
        new_unique = 0

        for page in range(1, max_pages_per_topic + 1):
            data = client.search_repositories(query, page=page, per_page=100)
            if not isinstance(data, dict):
                break
            total_count = int(data.get("total_count") or 0)
            items = data.get("items") or []
            if not items:
                break

            for raw_item in items:
                norm = normalize_rest_repo(raw_item)
                if not norm or norm.get("is_fork"):
                    continue
                key = norm["full_name"].lower()
                if key not in repos:
                    repos[key] = norm
                    new_unique += 1
                elif norm.get("stars", 0) > repos[key].get("stars", 0):
                    repos[key] = norm
                sigs = signals.setdefault(key, set())
                sigs.add("topic")
                sigs.add(f"topic:{topic}")
                fetched += 1

            if len(items) < 100 or page * 100 >= total_count:
                break

        completed_topics.append(topic)
        done_set.add(topic)
        topic_counts[topic] = {"total_count": total_count, "fetched": fetched}

        if idx % 10 == 0 or idx == len(topics) or fetched >= 50:
            elapsed = time.monotonic() - t0
            print(
                f"  [{idx:>3}/{len(topics)}] topic:{topic:<30} total={total_count:>5} "
                f"fetched={fetched:>3} (+{new_unique:>3} new) | unique={len(repos):>5} | "
                f"calls={client.calls} ({elapsed:.0f}s)"
            )

        if len(completed_topics) % 15 == 0:
            save_extra_cache(completed_topics, topic_counts, repos, signals)

    save_extra_cache(completed_topics, topic_counts, repos, signals)
    elapsed = time.monotonic() - t0
    print(
        f"[Niche REST Crawl DONE] topics={len(completed_topics)}/{len(topics)} "
        f"unique_repos={len(repos)} api_calls={client.calls} elapsed={elapsed:.1f}s"
    )
    return {
        "completed_topics": completed_topics,
        "topic_counts": topic_counts,
        "repos": repos,
        "signals": {k: sorted(v) for k, v in signals.items()},
    }


def wait_for_main_crawl(log_path: Path | None, poll_interval: int = 20, max_wait_s: int = 3600) -> bool:
    """Wait until task-151 logs 'DONE!' and public/data/repos.json is written and stable."""
    start = time.monotonic()
    repos_path = PUBLIC_DATA_DIR / "repos.json"
    meta_path = PUBLIC_DATA_DIR / "meta.json"

    while time.monotonic() - start < max_wait_s:
        log_done = False
        if log_path and log_path.exists():
            try:
                text = log_path.read_text(encoding="utf-8", errors="replace")
                if "DONE! Verified=" in text:
                    log_done = True
            except Exception:
                pass

        if repos_path.exists() and meta_path.exists():
            if log_done or log_path is None:
                size1 = repos_path.stat().st_size
                time.sleep(3)
                size2 = repos_path.stat().st_size
                if size1 == size2 and size2 > 100_000:
                    try:
                        json.loads(meta_path.read_text(encoding="utf-8"))
                        print(f"[Wait] Main crawl outputs ready and stable ({size2 / (1024 * 1024):.2f} MB).")
                        return True
                    except Exception:
                        pass

        elapsed = int(time.monotonic() - start)
        tail = ""
        if log_path and log_path.exists():
            lines = [ln for ln in log_path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
            tail = lines[-1] if lines else ""
        print(f"[Wait {elapsed}s] Waiting for task-151... last log: {tail[:120]}")
        time.sleep(poll_interval)
    return False


def _merge_repo_into_state(state: CrawlerState, repo: dict[str, Any], sigs: set[str]) -> None:
    slug = repo.get("full_name")
    if not slug or "/" not in slug:
        return
    key = slug.lower()
    existing = state.repos.get(key)
    if existing is None:
        state.repos[key] = dict(repo)
    else:
        merged = dict(existing)
        # Prefer higher stars/forks and richer non-empty metadata
        if int(repo.get("stars") or 0) > int(merged.get("stars") or 0):
            merged["stars"] = int(repo["stars"])
        if int(repo.get("forks") or 0) > int(merged.get("forks") or 0):
            merged["forks"] = int(repo["forks"])
        if len(repo.get("description") or "") > len(merged.get("description") or ""):
            merged["description"] = repo["description"]
        if len(repo.get("topics") or []) > len(merged.get("topics") or []):
            merged["topics"] = list(repo["topics"])
        elif repo.get("topics"):
            # Union topics preserving order
            seen_t = {t.lower() for t in (merged.get("topics") or [])}
            extra_t = [t for t in repo["topics"] if t.lower() not in seen_t]
            if extra_t:
                merged["topics"] = list(merged.get("topics") or []) + extra_t
        for field in ("language", "license", "homepage", "release_tag", "release_date", "readme_snippet", "created_at", "pushed_at"):
            if repo.get(field) and not merged.get(field):
                merged[field] = repo[field]
        # Prefer full ISO timestamp over reconstructed date-only timestamp
        if repo.get("created_at") and merged.get("created_at", "").endswith("T00:00:00Z") and not repo["created_at"].endswith("T00:00:00Z"):
            merged["created_at"] = repo["created_at"]
        state.repos[key] = merged

    sig_set = state.signals.setdefault(key, set())
    sig_set.update(sigs)


def load_public_catalog_into_state(state: CrawlerState) -> int:
    """
    Reconstruct hydrated repos from task-151's public/data/{meta,repos,weekly_changelog}.json
    so repos hydrated after crawl_checkpoint.json (seeds, awesome lists, JOSS, crates, npm,
    and auto-expanded orgs) are 100% preserved.
    """
    meta_path = PUBLIC_DATA_DIR / "meta.json"
    repos_path = PUBLIC_DATA_DIR / "repos.json"
    changelog_path = PUBLIC_DATA_DIR / "weekly_changelog.json"

    if not (meta_path.exists() and repos_path.exists()):
        return 0

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    repos_data = json.loads(repos_path.read_text(encoding="utf-8"))
    rows = repos_data.get("rows") or []
    topics_vocab = repos_data.get("topicsVocab") if isinstance(repos_data.get("topicsVocab"), list) else None

    langs = [entry["name"] for entry in (meta.get("languages") or [])]
    lics = [entry["name"] for entry in (meta.get("licenses") or [])]
    sources = meta.get("sources") or SOURCES

    try:
        gen_dt = datetime.fromisoformat((meta.get("generated_at") or "").replace("Z", "+00:00"))
    except Exception:
        gen_dt = datetime.now(timezone.utc)

    release_dates: dict[str, str] = {}
    if changelog_path.exists():
        try:
            cl = json.loads(changelog_path.read_text(encoding="utf-8"))
            for section in ("recent_releases", "new_repos", "rising_repos", "niche_highlights"):
                for item in cl.get(section) or []:
                    fn = (item.get("full_name") or "").lower()
                    rd = (item.get("release_date") or "").strip()
                    if fn and rd:
                        release_dates[fn] = rd if "T" in rd else f"{rd}T00:00:00Z"
        except Exception:
            pass

    loaded = 0
    for row in rows:
        full_name = row[0]
        key = full_name.lower()
        lang_idx = int(row[4])
        lic_idx = int(row[5])
        lang_name = langs[lang_idx] if 0 <= lang_idx < len(langs) else ""
        if lang_name == "Other":
            lang_name = ""
        lic_name = lics[lic_idx] if 0 <= lic_idx < len(lics) else ""
        if lic_name == "Unspecified":
            lic_name = ""

        pushed_days = int(row[6])
        pushed_at = (
            (gen_dt - timedelta(days=pushed_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
            if pushed_days < 9999
            else ""
        )
        created_date = row[7] or ""
        created_at = f"{created_date}T00:00:00Z" if created_date else ""
        flags = int(row[8])
        src_mask = int(row[12])
        sigs = {
            s_name
            for si_idx, s_name in enumerate(sources)
            if src_mask & (1 << si_idx)
        }
        if not sigs:
            sigs = {"topic"}

        raw_topics = row[13] or []
        if topics_vocab is not None:
            decoded_topics = [
                topics_vocab[t]
                for t in raw_topics
                if isinstance(t, int) and not isinstance(t, bool) and 0 <= t < len(topics_vocab)
            ] + [t for t in raw_topics if isinstance(t, str)]
        else:
            decoded_topics = list(raw_topics)

        reconstructed = {
            "full_name": full_name,
            "description": row[1] or "",
            "stars": int(row[2] or 0),
            "forks": int(row[3] or 0),
            "language": lang_name,
            "license": lic_name,
            "is_archived": bool(flags & 1),
            "is_fork": False,
            "created_at": created_at,
            "pushed_at": pushed_at,
            "homepage": row[14] or "",
            "topics": decoded_topics,
            "release_tag": row[15] or "",
            "release_date": release_dates.get(key, ""),
        }
        _merge_repo_into_state(state, reconstructed, sigs)
        loaded += 1
    return loaded


def merge_and_build(hydrate_new_niche: bool = True) -> None:
    seeds_list: list[dict[str, Any]] = json.loads((DATA_DIR / "seeds.json").read_text(encoding="utf-8"))
    seeds_map = {s["repo"].lower(): s for s in seeds_list}
    cfg: dict[str, Any] = json.loads((DATA_DIR / "sources_config.json").read_text(encoding="utf-8"))
    chem_orgs = set(cfg.get("chem_orgs", []))

    state = CrawlerState()

    # 1. Load task-151 crawl_checkpoint.json (full raw metadata from channels 1-6 + all signals)
    cp_count = 0
    if CHECKPOINT_PATH.exists():
        cp = json.loads(CHECKPOINT_PATH.read_text(encoding="utf-8"))
        cp_signals: dict[str, list[str]] = cp.get("signals") or {}
        for key, sig_list in cp_signals.items():
            state.signals.setdefault(key.lower(), set()).update(sig_list)
        for key, repo in (cp.get("repos") or {}).items():
            _merge_repo_into_state(state, repo, state.signals.get(key.lower(), {"topic"}))
            cp_count += 1
        print(f"[Merge] Loaded {cp_count} repos from {CHECKPOINT_PATH.name} (phase={cp.get('phase')})")
    else:
        print(f"[Merge] Warning: {CHECKPOINT_PATH} not found.")

    # 2. Load task-151 final public/data/repos.json (preserves hydrated seeds, awesome, JOSS, crates, npm, auto-orgs)
    pub_count = load_public_catalog_into_state(state)
    print(f"[Merge] Merged {pub_count} verified repos from public/data/repos.json (total unique={len(state.repos)})")
    base_keys = set(state.repos.keys())

    # 3. Load niche REST crawl results (.cache/niche_topics_extra.json)
    if not EXTRA_CACHE_PATH.exists():
        raise FileNotFoundError(f"Missing {EXTRA_CACHE_PATH}. Run with --crawl-only first.")
    extra = json.loads(EXTRA_CACHE_PATH.read_text(encoding="utf-8"))
    extra_repos: dict[str, dict[str, Any]] = extra.get("repos") or {}
    extra_signals: dict[str, list[str]] = extra.get("signals") or {}

    new_niche_slugs: list[str] = []
    for key, repo in extra_repos.items():
        k = key.lower()
        sigs = set(extra_signals.get(key) or extra_signals.get(k) or ["topic"])
        if k not in base_keys:
            new_niche_slugs.append(repo["full_name"])
        _merge_repo_into_state(state, repo, sigs)

    print(
        f"[Merge] Loaded {len(extra_repos)} repos from {EXTRA_CACHE_PATH.name} "
        f"(+{len(new_niche_slugs)} brand-new unique repos -> total candidates={len(state.repos)})"
    )

    # 4. Ensure all seeds are marked with "seed" signal and hydrated if any missing
    missing_seeds: list[str] = []
    for s in seeds_list:
        slug = s["repo"]
        k = slug.lower()
        state.signals.setdefault(k, set()).add("seed")
        if k not in state.repos:
            missing_seeds.append(slug)

    token = get_github_token()
    client = HttpClient(token)

    if missing_seeds:
        print(f"[Merge] Hydrating {len(missing_seeds)} missing seed repos via GraphQL...")
        hydrate_slugs_graphql(client, missing_seeds, state, default_signal="seed")

    # 5. Hydrate newly discovered niche repos (to enrich release_tag / release_date via GraphQL)
    if hydrate_new_niche and new_niche_slugs:
        # Prioritize repos with >= 2 stars or up to 4000 repos (<=100 GraphQL calls)
        niche_to_hydrate = sorted(
            new_niche_slugs,
            key=lambda s: -int(state.repos.get(s.lower(), {}).get("stars") or 0),
        )[:4000]
        print(f"[Merge] Hydrating {len(niche_to_hydrate)} newly discovered niche repos for release metadata...")
        hydrate_slugs_graphql(client, niche_to_hydrate, state, default_signal="topic")

    # 6. Enrich sparse-metadata repos (like nmrtist/plotium) with README snippets so classification is exact
    sparse_candidates = [
        (key, r)
        for key, r in state.repos.items()
        if not r.get("topics")
        and len(r.get("description") or "") < 65
        and not r.get("readme_snippet")
        and (state.signals.get(key, set()) & {"seed", "org", "joss", "awesome"})
    ]
    sparse_candidates.sort(
        key=lambda kr: (
            0 if "seed" in state.signals.get(kr[0], set()) else (1 if "joss" in state.signals.get(kr[0], set()) else 2),
            -int(kr[1].get("stars") or 0),
        )
    )
    sparse_slugs = [r["full_name"] for _, r in sparse_candidates[:300]]
    if sparse_slugs:
        enrich_sparse_readmes(client, sparse_slugs, state)

    # 7. Preserve multi-day repo_history.json, OR reset if it was solely today's initial bootstrap
    #    so merged niche repos don't falsely trigger "newly_discovered" on day-0 bootstrap.
    history_path = STATE_DIR / "repo_history.json"
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if history_path.exists():
        try:
            hist = json.loads(history_path.read_text(encoding="utf-8"))
            distinct_dates = {v.get("f") for v in hist.values() if isinstance(v, dict) and v.get("f")}
            if distinct_dates and distinct_dates <= {today_str}:
                print(
                    f"[Merge] Detected same-day bootstrap history ({len(hist)} entries dated {today_str}); "
                    "rebuilding clean bootstrap baseline with merged niche repos."
                )
                history_path.unlink()
        except Exception as e:
            print(f"[Merge] Warning inspecting repo_history.json: {e}")

    # 8. Build final outputs through crawl_github_chem.build_outputs (which uses taxonomy.py)
    build_outputs(state, seeds_map, chem_orgs, mode="full")


def main() -> None:
    parser = argparse.ArgumentParser(description="Crawl niche chemistry topics via REST and merge catalog")
    parser.add_argument("--crawl-only", action="store_true", help="Only run REST crawl into .cache/niche_topics_extra.json")
    parser.add_argument("--merge-only", action="store_true", help="Only merge checkpoint + repos.json + niche_topics_extra.json")
    parser.add_argument("--wait-and-merge", action="store_true", help="Wait for task-151 log DONE! then merge")
    parser.add_argument("--log-path", type=str, default="", help="Path to task-151.log when waiting")
    parser.add_argument("--no-resume", action="store_true", help="Ignore existing .cache/niche_topics_extra.json")
    parser.add_argument("--no-hydrate", action="store_true", help="Skip GraphQL release hydration for new niche repos")
    parser.add_argument("--max-pages", type=int, default=3, help="Max REST search pages per niche topic (default 3)")
    args = parser.parse_args()

    if args.crawl_only:
        crawl_niche_topics(max_pages_per_topic=args.max_pages, resume=not args.no_resume)
        return

    if args.merge_only:
        merge_and_build(hydrate_new_niche=not args.no_hydrate)
        return

    if args.wait_and_merge:
        lp = Path(args.log_path) if args.log_path else None
        ok = wait_for_main_crawl(lp)
        if not ok:
            raise RuntimeError("Timed out waiting for task-151 to complete.")
        merge_and_build(hydrate_new_niche=not args.no_hydrate)
        return

    # Default: crawl then wait (if log-path provided) then merge
    crawl_niche_topics(max_pages_per_topic=args.max_pages, resume=not args.no_resume)
    if args.log_path:
        ok = wait_for_main_crawl(Path(args.log_path))
        if not ok:
            raise RuntimeError("Timed out waiting for task-151 to complete.")
    merge_and_build(hydrate_new_niche=not args.no_hydrate)


if __name__ == "__main__":
    main()
