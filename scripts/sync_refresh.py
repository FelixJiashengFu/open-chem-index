"""
OpenChemIndex Fast Live Multi-Platform Refresh (GraphQL Batched + New Discovery).

Refreshes:
  1. 100% of curated seeds in data/seeds.json
  2. Top 600 highest-starred GitHub repositories in the existing catalog
  3. Active & newly created chemistry repositories (pushed:>YYYY-MM-DD / created:>YYYY-MM-DD)
     across core chemistry topics via GitHub GraphQL Search

Snapshots existing public/data/{meta,repos}.json into .cache/prev_public_* and emits
.cache/github_refresh.json for scripts/merge_all_platforms.py --mode weekly.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
STATE_DIR = DATA_DIR / "state"
PUBLIC_DATA_DIR = ROOT_DIR / "public" / "data"
CACHE_DIR = ROOT_DIR / ".cache"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crawl_github_chem as cgc  # noqa: E402
import merge_all_platforms as map_mod  # noqa: E402
from http_utils import write_json_atomic  # noqa: E402
from normalizers import normalize_homepage  # noqa: E402
from taxonomy import (  # noqa: E402
    DOMAIN_INDEX,
    PLATFORMS,
    PLATFORM_INDEX,
    SOURCES,
    SOURCE_BIT,
    SUBCATEGORY_INDEX,
    classify_repo,
    compute_quality_and_flags,
    days_since,
    score_chemistry_relevance,
)

CORE_ACTIVE_TOPICS = [
    "chemistry",
    "cheminformatics",
    "quantum-chemistry",
    "computational-chemistry",
    "molecular-dynamics",
    "drug-discovery",
    "spectroscopy",
    "nmr",
    "mass-spectrometry",
    "materials-science",
    "electrochemistry",
    "chemical-engineering",
    "catalysis",
    "interatomic-potentials",
    "mlip",
    "ai4chemistry",
    "llm4chem",
    "crystallography",
    "lab-automation",
    "self-driving-labs",
    "retrosynthesis",
    "polymer-chemistry",
    "raman-spectroscopy",
    "xrd",
    "battery-modeling",
    "co-folding",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenChemIndex Fast Live GraphQL Refresh")
    parser.add_argument("--top-n", type=int, default=600, help="Top starred existing GitHub repos to re-hydrate")
    parser.add_argument("--lookback-days", type=int, default=8, help="Search window in days for pushed/created repos")
    args = parser.parse_args()

    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    since_date = (now - timedelta(days=args.lookback_days)).strftime("%Y-%m-%d")

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Snapshot existing public/data/{meta,repos}.json for merge_all_platforms.py
    meta_path = PUBLIC_DATA_DIR / "meta.json"
    repos_path = PUBLIC_DATA_DIR / "repos.json"
    changelog_path = PUBLIC_DATA_DIR / "weekly_changelog.json"
    if not (meta_path.exists() and repos_path.exists()):
        print("FAIL: public/data/{meta,repos}.json not found.", file=sys.stderr)
        return 1

    (CACHE_DIR / "prev_public_meta.json").write_bytes(meta_path.read_bytes())
    (CACHE_DIR / "prev_public_repos.json").write_bytes(repos_path.read_bytes())

    existing_gh, _ = map_mod._load_existing_catalog(meta_path, repos_path, changelog_path, only_github=True)
    print(f"[Refresh] Loaded {len(existing_gh)} existing GitHub entries from public/data.")

    # 2. Load seeds, config, and history
    seeds_raw = json.loads((DATA_DIR / "seeds.json").read_text(encoding="utf-8"))
    seeds_map = {s["repo"].lower(): s for s in seeds_raw if s.get("repo")}
    cfg = json.loads((DATA_DIR / "sources_config.json").read_text(encoding="utf-8"))
    chem_orgs = {o.lower() for o in (cfg.get("chem_orgs") or [])}

    history_path = STATE_DIR / "repo_history.json"
    history: dict[str, dict[str, Any]] = {}
    if history_path.exists():
        history = json.loads(history_path.read_text(encoding="utf-8"))

    # 3. Initialize GitHub GraphQL client
    token = cgc.get_github_token()
    client = cgc.HttpClient(token)
    state = cgc.CrawlerState()

    # Queue seeds + top N highest-starred existing GitHub repos
    top_existing = sorted(existing_gh.values(), key=lambda r: (-int(r["stars"]), r["full_name"].lower()))[: args.top_n]
    slugs_to_hydrate: list[str] = []
    seen_hydrate: set[str] = set()

    for s in seeds_raw:
        slug = str(s.get("repo") or "").strip()
        if slug and slug.lower() not in seen_hydrate:
            seen_hydrate.add(slug.lower())
            slugs_to_hydrate.append(slug)
            state.signals.setdefault(slug.lower(), set()).add("seed")

    for rec in top_existing:
        slug = rec["full_name"]
        if slug.lower() not in seen_hydrate:
            seen_hydrate.add(slug.lower())
            slugs_to_hydrate.append(slug)

    print(f"[Refresh] Batch-hydrating {len(slugs_to_hydrate)} seed + top-starred GitHub repos...")
    cgc.hydrate_slugs_graphql(client, slugs_to_hydrate, state, default_signal="topic")

    # 4. Discover recently pushed / created chemistry repositories across core topics
    print(f"[Refresh] Searching newly active/created chemistry repos since {since_date}...")
    for topic in CORE_ACTIVE_TOPICS:
        q = f"topic:{topic} pushed:>={since_date} fork:false archived:false sort:updated-desc"
        total_cnt, items, _ = cgc.run_graphql_search_all(client, q, max_pages=1)
        for item in items:
            state.add_repo(item, "topic")
        print(f"  [Topic:{topic:<24}] matched={total_cnt:>4} fetched={len(items):>3} total_hydrated={len(state.repos)}")

    # Also grab brand-new chemistry repos created since since_date across broad chemistry terms
    for extra_q in (
        f'"chemistry" OR "cheminformatics" OR "molecular-dynamics" created:>={since_date} fork:false stars:>=1',
        f'"quantum-chemistry" OR "electrochemistry" OR "spectroscopy" OR "nmr" created:>={since_date} fork:false stars:>=1',
        f'user:FelixJiashengFu pushed:>={since_date} fork:false',
    ):
        total_cnt, items, _ = cgc.run_graphql_search_all(client, extra_q, max_pages=1)
        for item in items:
            state.add_repo(item, "readme")
        print(f"  [Discovery] matched={total_cnt:>4} fetched={len(items):>3} total_hydrated={len(state.repos)}")

    # 5. Enrich sparse READMEs for any newly fetched repos lacking topics or long descriptions
    sparse_slugs = [
        r["full_name"]
        for r in state.repos.values()
        if len(r.get("topics") or []) == 0 and len(r.get("description") or "") < 60
    ]
    if sparse_slugs:
        print(f"[Refresh] Enriching {len(sparse_slugs)} sparse READMEs...")
        cgc.enrich_sparse_readmes(client, sparse_slugs[:90], state)

    # 6. Score, classify, compute quality/deltas, and preserve prior channel bits
    refreshed_records: list[dict[str, Any]] = []
    rejected = 0
    newly_added = 0
    rising = 0

    for key, repo in state.repos.items():
        sigs = set(state.signals.get(key, set()))
        old_rec = existing_gh.get(key)
        if old_rec:
            old_mask = int(old_rec.get("src_mask") or 0)
            for idx, s_name in enumerate(SOURCES):
                if old_mask & (1 << idx):
                    sigs.add(s_name)

        seed_entry = seeds_map.get(key)
        if seed_entry:
            sigs.add("seed")

        accepted, rel_score, _ = score_chemistry_relevance(repo, sigs, seed_entry=seed_entry, chem_orgs=chem_orgs)
        if not accepted:
            rejected += 1
            continue

        primary_dom, doms, subs, is_awesome = classify_repo(repo, sigs, seed_entry=seed_entry)
        p_days = days_since(repo.get("pushed_at"), now)
        c_days = days_since(repo.get("created_at"), now)

        prev_hist = history.get(key)
        if prev_hist is None:
            first_seen = today_str
            stars_delta = 0
            repo["newly_discovered"] = True
            newly_added += 1
        else:
            first_seen = prev_hist.get("f", today_str)
            stars_delta = max(0, int(repo.get("stars") or 0) - int(prev_hist.get("s") or 0))
            if stars_delta > 0:
                rising += 1

        quality, flags = compute_quality_and_flags(
            repo,
            relevance_score=rel_score,
            pushed_days_ago=p_days,
            created_days_ago=c_days,
            signals=sigs,
            is_awesome=is_awesome,
        )
        flags &= ~32  # GitHub

        dom_mask = 0
        for d_id in doms:
            if d_id in DOMAIN_INDEX:
                dom_mask |= 1 << DOMAIN_INDEX[d_id]
        if dom_mask == 0:
            dom_mask = 1 << DOMAIN_INDEX[primary_dom]

        src_mask = 0
        for s_name in sigs:
            base_s = s_name.split(":")[0]
            if base_s in SOURCE_BIT:
                src_mask |= SOURCE_BIT[base_s]
        if src_mask == 0:
            src_mask |= SOURCE_BIT["topic"]

        sub_idxs = [SUBCATEGORY_INDEX[s] for s in subs if s in SUBCATEGORY_INDEX]
        lang = map_mod.normalize_language(repo.get("language"))
        lic = map_mod.normalize_license(repo.get("license"))

        refreshed_records.append(
            {
                "full_name": repo["full_name"],
                "desc": (repo.get("description") or "")[:240],
                "stars": int(repo.get("stars") or 0),
                "forks": int(repo.get("forks") or 0),
                "language": lang,
                "license": lic,
                "pushed_days": p_days,
                "created_date": (repo.get("created_at") or "")[:10],
                "flags": flags,
                "primary_dom_idx": DOMAIN_INDEX[primary_dom],
                "dom_mask": dom_mask,
                "sub_idxs": sub_idxs,
                "src_mask": src_mask,
                "topics": [t for t in (repo.get("topics") or [])[:10]],
                "homepage": normalize_homepage(repo.get("homepage") or ""),
                "release_tag": repo.get("release_tag") or "",
                "release_date": (repo.get("release_date") or "")[:10],
                "stars_delta": stars_delta,
                "quality": round(float(quality), 1),
                "platform": "github",
                "platform_idx": PLATFORM_INDEX["github"],
                "url": "",
                "install_cmd": old_rec.get("install_cmd", "") if old_rec else "",
                "first_seen": first_seen,
            }
        )

    out_path = CACHE_DIR / "github_refresh.json"
    write_json_atomic(out_path, refreshed_records, compact=True)
    print(
        f"[Refresh] Emitted {len(refreshed_records)} verified refreshed/new GitHub records "
        f"(newly_discovered={newly_added}, rising_stars={rising}, rejected={rejected}, gql_rem={client.gql_remaining})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
