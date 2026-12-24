#!/usr/bin/env python3
"""
Render the bilingual README and methodology monographs from templates with live catalog statistics.

The weekly sync bot rewrites public/data/*.json every Monday. Hand-typed numbers in the docs used to go
stale the same day, so every catalog-derived number now lives in a placeholder inside docs/templates/*.tpl
and is recomputed here from public/data/{meta,repos,desc_zh}.json, data/*.json and package.json.

Template syntax:
  {{key}}                                   -> value from compute_doc_stats() (unknown keys are an error)
  <!-- oci:sort-rows col=N --> ... <!-- /oci:sort-rows -->
                                            -> sort the Markdown table rows inside the block by the
                                               numeric value of column N (1-based, descending) and
                                               renumber the first column from its template minimum

Usage:
  python scripts/render_docs.py               # rewrite README*.md and docs/METHODOLOGY*.md
  python scripts/render_docs.py --check       # exit 1 when a rendered file is stale (used by CI)
  python scripts/render_docs.py --print-stats # dump the computed placeholder values
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DATA = ROOT / "public" / "data"
DATA_DIR = ROOT / "data"
TEMPLATE_DIR = ROOT / "docs" / "templates"

TARGETS: dict[str, Path] = {
    "README.md.tpl": ROOT / "README.md",
    "README.zh-CN.md.tpl": ROOT / "README.zh-CN.md",
    "METHODOLOGY_AND_ARCHITECTURE.md.tpl": ROOT / "docs" / "METHODOLOGY_AND_ARCHITECTURE.md",
    "METHODOLOGY_AND_ARCHITECTURE.zh-CN.md.tpl": ROOT / "docs" / "METHODOLOGY_AND_ARCHITECTURE.zh-CN.md",
}

PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
SORT_BEGIN_RE = re.compile(r"^<!--\s*oci:sort-rows\s+col=(\d+)\s*-->\s*$")
SORT_END_RE = re.compile(r"^<!--\s*/oci:sort-rows\s*-->\s*$")
GENERATED_NOTE = (
    "<!-- GENERATED FILE: edit docs/templates/{tpl} and run `python scripts/render_docs.py`. "
    "Numbers are recomputed from public/data on every weekly sync. -->"
)


def fmt_int(n: int) -> str:
    return f"{n:,}"


def tex_int(n: int) -> str:
    return f"{n:,}".replace(",", "{,}")


def url_int(n: int) -> str:
    return f"{n:,}".replace(",", "%2C")


def key_id(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")


def compute_doc_stats() -> dict[str, str]:
    """Return every placeholder value as a ready-to-print string."""
    meta = json.loads((PUBLIC_DATA / "meta.json").read_text(encoding="utf-8"))
    repos_path = PUBLIC_DATA / "repos.json"
    repos_bytes = repos_path.read_bytes()
    raw = json.loads(repos_bytes.decode("utf-8"))
    desc_zh = json.loads((PUBLIC_DATA / "desc_zh.json").read_text(encoding="utf-8"))
    seeds = json.loads((DATA_DIR / "seeds.json").read_text(encoding="utf-8"))
    ng_seeds = json.loads((DATA_DIR / "non_github_seeds.json").read_text(encoding="utf-8"))
    sources_cfg = json.loads((DATA_DIR / "sources_config.json").read_text(encoding="utf-8"))
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    guides_path = DATA_DIR / "guides.json"
    guides = json.loads(guides_path.read_text(encoding="utf-8"))["guides"] if guides_path.exists() else []
    packages_path = PUBLIC_DATA / "packages.json"
    packages = json.loads(packages_path.read_text(encoding="utf-8")).get("packages", {}) if packages_path.exists() else {}
    aliases_path = DATA_DIR / "tool_aliases.json"
    aliases = json.loads(aliases_path.read_text(encoding="utf-8")).get("aliases", {}) if aliases_path.exists() else {}

    rows: list[list[Any]] = raw["rows"]
    total = len(rows)
    if total == 0:
        raise SystemExit("render_docs: public/data/repos.json has no rows")
    non_gh = sum(1 for r in rows if r[18] != 0)
    gh = total - non_gh

    s: dict[str, str] = {
        "version": str(pkg.get("version", "0.0.0")),
        "sync_date": str(meta.get("generated_at", ""))[:10],
        "total": fmt_int(total),
        "total_tex": tex_int(total),
        "total_url": url_int(total),
        "gh": fmt_int(gh),
        "gh_tex": tex_int(gh),
        "gh_pct": f"{100.0 * gh / total:.1f}",
        "non_gh": fmt_int(non_gh),
        "non_gh_pct": f"{100.0 * non_gh / total:.1f}",
        "platforms_n": str(sum(1 for p in meta["platforms"] if p["count"] > 0)),
        "domains_n": str(len(meta["domains"])),
        "subs_n": str(sum(len(d["subcategories"]) for d in meta["domains"])),
        "sources_n": str(len(meta["sources"])),
        "langs_n": str(len(meta["languages"])),
        "licenses_n": str(len(meta["licenses"])),
        "desc_zh_n": fmt_int(len(desc_zh)),
        "seeds_gh_n": str(len(seeds)),
        "seeds_ngh_n": str(len(ng_seeds)),
        "topics_n": str(len(sources_cfg.get("strict_topics", []))),
        "orgs_n": str(len(sources_cfg.get("chem_orgs", []))),
        "awesome_n": str(len(sources_cfg.get("awesome_lists", []))),
        "readme_n": str(len(sources_cfg.get("readme_queries", []))),
        "weekly_new": fmt_int(int(meta.get("weekly_new_count", 0))),
        "weekly_rising": fmt_int(int(meta.get("weekly_rising_count", 0))),
        "guides_n": str(len(guides)),
        "guide_tools_n": str(len({s["tool"].lower() for g in guides for s in g["steps"]})),
        "folded_cards_n": fmt_int(len(packages)),
        "folded_listings_n": fmt_int(sum(len(v) for v in packages.values())),
        "aliases_n": str(len(aliases)),
        "methodology_checks_n": "21",
    }

    # Platform partition
    for p in meta["platforms"]:
        k = key_id(p["id"])
        s[f"plat_{k}"] = fmt_int(p["count"])
        s[f"plat_{k}_pct"] = f"{100.0 * p['count'] / total:.1f}"

    # Domains, multi-label density & Shannon entropy (same definitions as verify_methodology.py #17)
    dom_counts = [d["count"] for d in meta["domains"]]
    dom_tot = sum(dom_counts)
    for d in meta["domains"]:
        k = key_id(d["id"])
        s[f"dom_{k}"] = fmt_int(d["count"])
        s[f"dom_{k}_subs"] = str(len(d["subcategories"]))
    probs = [c / dom_tot for c in dom_counts if c > 0]
    entropy = -sum(p * math.log2(p) for p in probs)
    s["dom_assign"] = fmt_int(dom_tot)
    s["dom_assign_tex"] = tex_int(dom_tot)
    s["avg_doms"] = f"{dom_tot / total:.3f}"
    s["entropy"] = f"{entropy:.3f}"
    s["entropy_pct"] = f"{100.0 * entropy / math.log2(max(2, len(dom_counts))):.1f}"

    # GitHub star concentration (verify_methodology.py #11)
    gh_stars = sorted(int(r[2]) for r in rows if r[18] == 0)
    n_gh = len(gh_stars)
    tot_stars = sum(gh_stars)
    weighted = sum((2 * (i + 1) - n_gh - 1) * v for i, v in enumerate(gh_stars))
    gini = weighted / (n_gh * tot_stars) if (n_gh and tot_stars) else 0.0
    top1_n = max(1, n_gh // 100)
    s["gini"] = f"{gini:.4f}"
    s["gini3"] = f"{gini:.3f}"
    s["top1_pct"] = f"{100.0 * sum(gh_stars[-top1_n:]) / max(1, tot_stars):.1f}"
    s["lt60_pct"] = f"{100.0 * sum(1 for v in gh_stars if v < 60) / max(1, n_gh):.1f}"

    # Niche gems (flags & 4)
    niche = sum(1 for r in rows if int(r[8]) & 4)
    s["niche"] = fmt_int(niche)
    s["niche_pct"] = f"{100.0 * niche / total:.1f}"

    # Capture-recapture channel multiplicity (verify_methodology.py #18)
    hist = Counter(int(r[12]).bit_count() for r in rows)
    multi = sum(v for k, v in hist.items() if k >= 2)
    s["ch1"] = fmt_int(hist.get(1, 0))
    s["ch1_pct"] = f"{100.0 * hist.get(1, 0) / total:.1f}"
    s["ch_multi"] = fmt_int(multi)
    s["ch_multi_pct"] = f"{100.0 * multi / total:.1f}"
    s["ch2"] = fmt_int(hist.get(2, 0))
    s["ch3"] = fmt_int(hist.get(3, 0))
    s["ch4p"] = fmt_int(sum(v for k, v in hist.items() if k >= 4))
    s["ch_max"] = str(max(hist) if hist else 1)

    # Quality distribution (verify_methodology.py #3)
    qualities = sorted(float(r[17]) for r in rows)
    s["q_min"] = f"{qualities[0]:.1f}"
    s["q_max"] = f"{qualities[-1]:.1f}"
    s["q_median"] = f"{qualities[total // 2]:.1f}"
    s["q_mean"] = f"{sum(qualities) / total:.2f}"

    # Licenses
    lic = {l["name"]: l["count"] for l in meta["licenses"]}
    s["lic_unspecified"] = fmt_int(lic.get("Unspecified", 0))

    # Columnar payload (verify_methodology.py #19)
    fields = raw["fields"]
    keyed_bytes = len(json.dumps([dict(zip(fields, r)) for r in rows], ensure_ascii=False, separators=(",", ":")))
    col_bytes = len(json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
    mb = 1024 * 1024
    s["fields_n"] = str(len(fields))
    s["repos_mb"] = f"{len(repos_bytes) / mb:.2f}"
    s["keyed_mb"] = f"{keyed_bytes / mb:.1f}"
    s["compression"] = f"{keyed_bytes / max(1, col_bytes):.2f}"
    s["savings_pct"] = f"{100.0 * (1.0 - col_bytes / max(1, keyed_bytes)):.1f}"
    # Whole megabytes: zlib and zlib-ng (newer Python builds) compress to slightly different sizes,
    # and a tenth of a megabyte was enough to make a local render disagree with CI.
    s["repos_gz_mb"] = str(round(len(gzip.compress(repos_bytes, compresslevel=6, mtime=0)) / mb))
    return s


def _split_cells(row: str) -> list[str]:
    return [c.strip() for c in row.strip().strip("|").split("|")]


def _numeric(cell: str) -> float:
    digits = re.sub(r"[^0-9.]", "", cell)
    try:
        return float(digits) if digits else 0.0
    except ValueError:
        return 0.0


def _sort_rows(block: list[str], col: int, where: str) -> list[str]:
    table_idx = [k for k, line in enumerate(block) if line.lstrip().startswith("|")]
    if len(table_idx) < 3:
        raise ValueError(f"{where}: oci:sort-rows block needs a header, a separator and at least one row")
    row_idx = table_idx[2:]
    rows = [_split_cells(block[k]) for k in row_idx]
    for cells in rows:
        if len(cells) < col:
            raise ValueError(f"{where}: row has {len(cells)} cells, sort column is {col}: {cells}")
    first_nums = [int(c[0]) for c in rows if c[0].isdigit()]
    start = min(first_nums) if len(first_nums) == len(rows) else None
    ordered = sorted(rows, key=lambda c: -_numeric(c[col - 1]))
    out = list(block)
    for n, (k, cells) in enumerate(zip(row_idx, ordered)):
        if start is not None:
            cells = [str(start + n)] + cells[1:]
        out[k] = "| " + " | ".join(cells) + " |"
    return out


def apply_sort_blocks(text: str, where: str) -> str:
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = SORT_BEGIN_RE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        j = i + 1
        while j < len(lines) and not SORT_END_RE.match(lines[j]):
            j += 1
        if j >= len(lines):
            raise ValueError(f"{where}: unterminated oci:sort-rows block at line {i + 1}")
        out.append(lines[i])
        out.extend(_sort_rows(lines[i + 1 : j], int(m.group(1)), where))
        out.append(lines[j])
        i = j + 1
    return "\n".join(out)


def render_template(text: str, stats: dict[str, str], where: str) -> str:
    missing: list[str] = []

    def sub(m: re.Match[str]) -> str:
        key = m.group(1)
        if key not in stats:
            missing.append(key)
            return m.group(0)
        return stats[key]

    rendered = PLACEHOLDER_RE.sub(sub, text)
    if missing:
        raise KeyError(f"{where}: unknown placeholder(s): {', '.join(sorted(set(missing)))}")
    return apply_sort_blocks(rendered, where)


def render_all(stats: dict[str, str]) -> dict[Path, str]:
    out: dict[Path, str] = {}
    for tpl_name, target in TARGETS.items():
        tpl_path = TEMPLATE_DIR / tpl_name
        body = render_template(tpl_path.read_text(encoding="utf-8"), stats, tpl_name)
        out[target] = GENERATED_NOTE.format(tpl=tpl_name) + "\n\n" + body
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="fail if any rendered doc differs from the committed file")
    ap.add_argument("--print-stats", action="store_true", help="print the placeholder values and exit")
    args = ap.parse_args()

    stats = compute_doc_stats()
    if args.print_stats:
        for k in sorted(stats):
            print(f"{k:24s} {stats[k]}")
        return 0

    rendered = render_all(stats)
    stale: list[str] = []
    for target, content in rendered.items():
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if current == content:
            continue
        rel = target.relative_to(ROOT).as_posix()
        if args.check:
            stale.append(rel)
        else:
            target.write_text(content, encoding="utf-8")
            print(f"render_docs: updated {rel}")

    if args.check:
        if stale:
            print(
                "render_docs: stale generated docs: "
                + ", ".join(stale)
                + "\nEdit docs/templates/*.tpl (not the generated files), then run `python scripts/render_docs.py`.",
                file=sys.stderr,
            )
            return 1
        print(f"render_docs: {len(rendered)} generated docs are up to date (total={stats['total']}, synced {stats['sync_date']}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
