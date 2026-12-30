#!/usr/bin/env python3
"""
Merge curated bilingual Chinese description shards from data/zh_shards/*.json
into public/data/desc_zh.json deterministically.

Guarantees:
  - All keys are strictly lowercased and stripped.
  - All existing curated entries in public/data/desc_zh.json are preserved unless overridden by shards.
  - Optional --check-seeds verifies 100% coverage of data/seeds.json and data/non_github_seeds.json.
  - Atomic output write via http_utils.write_json_atomic.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
SHARDS_DIR = DATA_DIR / "zh_shards"
PUBLIC_DATA_DIR = ROOT_DIR / "public" / "data"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_utils import write_json_atomic  # noqa: E402


def merge_shards(check_seeds: bool = False) -> int:
    desc_path = PUBLIC_DATA_DIR / "desc_zh.json"
    merged: dict[str, str] = {}

    if desc_path.exists():
        raw_existing = json.loads(desc_path.read_text(encoding="utf-8"))
        if isinstance(raw_existing, dict):
            for k, v in raw_existing.items():
                ks = str(k).strip().lower()
                vs = str(v).strip()
                if ks and len(vs) >= 8:
                    merged[ks] = vs

    shard_files = sorted(p for p in SHARDS_DIR.glob("*.json") if not p.name.startswith("._")) if SHARDS_DIR.exists() else []
    for spath in shard_files:
        data = json.loads(spath.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Shard {spath} must be a JSON object")
        for k, v in data.items():
            ks = str(k).strip().lower()
            vs = " ".join(str(v).split()).strip()
            if not ks:
                continue
            if len(vs) < 8:
                raise ValueError(f"Entry {ks!r} in {spath.name} has too short Chinese description: {vs!r}")
            merged[ks] = vs

    ordered = {k: merged[k] for k in sorted(merged.keys())}
    write_json_atomic(desc_path, ordered, indent=2)
    # Keep a translation-only refresh consistent with the checked-in preview.
    preview_path = PUBLIC_DATA_DIR / "repos_top.json"
    if preview_path.exists():
        preview = json.loads(preview_path.read_text(encoding="utf-8"))
        names = [str(row[0]).lower() for row in preview["rows"]]
        preview["descZhMap"] = {key: ordered[key] for key in names if key in ordered}
        write_json_atomic(preview_path, preview, compact=True)
    print(f"[merge_zh_shards] Merged {len(shard_files)} shard(s) -> {len(ordered)} curated entries in {desc_path}")

    if check_seeds:
        gh_seeds = json.loads((DATA_DIR / "seeds.json").read_text(encoding="utf-8"))
        ng_seeds = json.loads((DATA_DIR / "non_github_seeds.json").read_text(encoding="utf-8"))
        missing_gh = [s["repo"] for s in gh_seeds if str(s.get("repo") or "").strip().lower() not in ordered]
        missing_ng = [s["full_name"] for s in ng_seeds if str(s.get("full_name") or "").strip().lower() not in ordered]
        if missing_gh or missing_ng:
            print(
                f"FAIL: Missing Chinese descriptions for {len(missing_gh)} GH seeds {missing_gh[:10]} "
                f"and {len(missing_ng)} non-GH seeds {missing_ng[:10]}",
                file=sys.stderr,
            )
            return 1
        print(f"OK: 100% seed coverage verified ({len(gh_seeds)} GH seeds, {len(ng_seeds)} non-GH seeds)")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Merge curated Chinese descriptions from data/zh_shards/*.json")
    parser.add_argument("--check-seeds", action="store_true", help="Exit 1 if any seed lacks a Chinese description")
    args = parser.parse_args()
    return merge_shards(check_seeds=args.check_seeds)


if __name__ == "__main__":
    raise SystemExit(main())
