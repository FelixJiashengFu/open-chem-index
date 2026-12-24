#!/usr/bin/env python3
"""
20 Automated Mathematical, Statistical, Conservation & Coverage Checks for OpenChemIndex.

Verifies exact algebraic properties of the scoring & taxonomy engine (scripts/taxonomy.py),
conservation laws across public/data/{meta,repos,desc_zh}.json, empirical concentration metrics
(Gini, Shannon entropy, Zipf tail, multi-channel overlap), deduplication invariants, and benchmark recall.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
PUBLIC_DATA = ROOT / "public" / "data"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import merge_all_platforms as map_mod  # noqa: E402
from taxonomy import (  # noqa: E402
    DOMAINS,
    PLATFORMS,
    SOURCES,
    compute_quality_and_flags,
    score_chemistry_relevance,
)

BENCHMARK_TOOLS = [
    # Flagship & Niche Gems
    "nmrtist/plotium",
    "rohankishore/Plotium",
    # AI4Chem, Co-folding & MLIPs
    "google-deepmind/alphafold3",
    "jwohlwend/boltz",
    "bytedance/Protenix",
    "chaidiscovery/chai-lab",
    "microsoft/mattergen",
    "microsoft/mattersim",
    "ACEsuit/mace",
    "deepmodeling/deepmd-kit",
    "chemprop/chemprop",
    "deepchem/deepchem",
    # Quantum, MD & Cheminformatics
    "rdkit/rdkit",
    "openbabel/openbabel",
    "pyscf/pyscf",
    "pyscf/gpu4pyscf",
    "psi4/psi4",
    "grimme-lab/xtb",
    "lammps/lammps",
    "openmm/openmm",
    "MDAnalysis/mdanalysis",
    "materialsproject/pymatgen",
    # Spectroscopy, Electrochemistry & Thermo
    "OpenMS/OpenMS",
    "matchms/matchms",
    "spectrochempy/spectrochempy",
    "ECSHackWeek/impedance.py",
    "pybamm-team/PyBaMM",
    "Cantera/cantera",
    "CalebBell/thermo",
    "Opentrons/opentrons",
    # Sister Rust / Scientific Computing Projects
    "FelixJiashengFu/chem-rs",
    "FelixJiashengFu/thermokin-rs",
    "FelixJiashengFu/NMR-READ",
    "FelixJiashengFu/bio-rs",
    # Non-GitHub Landmarks
    "gitlab:ase/ase",
    "academic:Multiwfn",
    "academic:ORCA",
    "sf:jmol",
    "Julia:Clapeyron.jl",
]


def popcount(x: int) -> int:
    return x.bit_count()


def compute_gini(sorted_vals: list[int]) -> float:
    n = len(sorted_vals)
    total = sum(sorted_vals)
    if n == 0 or total == 0:
        return 0.0
    weighted = sum((2 * (i + 1) - n - 1) * v for i, v in enumerate(sorted_vals))
    return weighted / (n * total)


def main() -> int:
    meta = json.loads((PUBLIC_DATA / "meta.json").read_text(encoding="utf-8"))
    raw = json.loads((PUBLIC_DATA / "repos.json").read_text(encoding="utf-8"))
    desc_zh = json.loads((PUBLIC_DATA / "desc_zh.json").read_text(encoding="utf-8"))
    seeds = json.loads((DATA_DIR / "seeds.json").read_text(encoding="utf-8"))
    ng_seeds = json.loads((DATA_DIR / "non_github_seeds.json").read_text(encoding="utf-8"))

    rows: list[list[Any]] = raw["rows"]
    total = len(rows)

    passed = 0
    failed = 0

    def check(num: int, name: str, ok: bool, detail: str) -> None:
        nonlocal passed, failed
        status = "PASS" if ok else "FAIL"
        print(f"[{num:02d}/21] {status} | {name:<44s} | {detail}")
        if ok:
            passed += 1
        else:
            failed += 1

    # 1. Impact logarithmic saturation knee s* = 10^(45/13.5) - 1
    s_star = 10.0 ** (45.0 / 13.5) - 1.0
    i_below = min(45.0, math.log10(2100 + 1) * 13.5)
    i_above = min(45.0, math.log10(2500 + 1) * 13.5)
    check(
        1,
        "Impact saturation knee (GitHub)",
        2150.0 < s_star < 2160.0 and i_below < 45.0 and i_above == 45.0,
        f"s*={s_star:.2f} stars, I(2100)={i_below:.2f}, I(2500)={i_above:.2f}",
    )

    # 2. Recency exponential decay half-life t_1/2 = 365 * ln(2)
    t_half = 365.0 * math.log(2.0)
    r_half = 22.0 * math.exp(-t_half / 365.0)
    r_year = 22.0 * math.exp(-1.0)
    check(
        2,
        "Recency decay half-life R(t_1/2)=11.0",
        abs(r_half - 11.0) < 1e-12 and abs(t_half - 252.999) < 0.01,
        f"t_1/2={t_half:.3f} d, R(t_1/2)={r_half:.6f}, R(365d)={r_year:.3f}",
    )

    # 3. Quality score bounded in [1.0, 100.0] & descending order
    qualities = [float(r[17]) for r in rows]
    in_bounds = all(1.0 <= q <= 100.0 for q in qualities)
    sorted_ok = all(rows[i][17] >= rows[i + 1][17] for i in range(total - 1))
    mean_q = sum(qualities) / max(1, total)
    median_q = sorted(qualities)[total // 2]
    check(
        3,
        "Quality bounds [1, 100] & deterministic sort",
        in_bounds and sorted_ok,
        f"min={min(qualities):.1f}, median={median_q:.1f}, mean={mean_q:.2f}, max={max(qualities):.1f}",
    )

    # 4. Archive penalty & hygiene additivity exactness
    sample = {
        "full_name": "test/pkg",
        "platform": "github",
        "description": "Density functional theory solver for molecules",
        "stars": 100,
        "license": "MIT",
        "release_tag": "v1.0.0",
        "is_archived": False,
    }
    q0, _ = compute_quality_and_flags(sample, 60, 10, 200, {"topic"}, False)
    q_arch, _ = compute_quality_and_flags({**sample, "is_archived": True}, 60, 10, 200, {"topic"}, False)
    q_norel, _ = compute_quality_and_flags({**sample, "release_tag": ""}, 60, 10, 200, {"topic"}, False)
    check(
        4,
        "Archive penalty (-18) & release bonus (+8)",
        abs((q0 - q_arch) - 18.0) < 1e-9 and abs((q0 - q_norel) - 8.0) < 1e-9,
        f"q0={q0:.1f}, q_arch={q_arch:.1f} (Δ={q0-q_arch:.1f}), q_norel={q_norel:.1f} (Δ={q0-q_norel:.1f})",
    )

    # 5. Platform count conservation
    plat_sum = sum(p["count"] for p in meta["platforms"])
    non_gh_actual = sum(1 for r in rows if r[18] != 0)
    check(
        5,
        "Platform partition sums to total_repos",
        plat_sum == total == meta["total_repos"] and non_gh_actual == meta["non_github_count"],
        f"sum(platforms)={plat_sum}, total={total}, non_github={non_gh_actual}",
    )

    # 6. Language count conservation
    lang_sum = sum(l["count"] for l in meta["languages"])
    check(
        6,
        "Language partition sums to total_repos",
        lang_sum == total,
        f"sum(languages)={lang_sum}, total={total}, unique_langs={len(meta['languages'])}",
    )

    # 7. License count conservation (including Unspecified)
    lic_sum = sum(l["count"] for l in meta["licenses"])
    unspec = next((l["count"] for l in meta["licenses"] if l["name"] == "Unspecified"), -1)
    check(
        7,
        "License partition sums to total_repos",
        lic_sum == total and unspec > 0,
        f"sum(licenses)={lic_sum}, Unspecified={unspec}, MIT={meta['licenses'][1]['count'] if len(meta['licenses'])>1 else 0}",
    )

    # 8. Non-GitHub flag bit-5 parity & canonical URL invariant
    bit5_ok = all(
        ((r[18] != 0) == bool(int(r[8]) & 32)) and (r[18] == 0 or str(r[19]).startswith("http"))
        for r in rows
    )
    check(
        8,
        "Bit-5 (isNonGithub) & non-GH URL invariant",
        bit5_ok,
        f"checked all {total} rows (non_gh={non_gh_actual})",
    )

    # 9. Domain mask & primary domain membership invariant
    dom_ok = all(
        (int(r[10]) != 0) and (0 <= int(r[9]) < len(DOMAINS)) and bool(int(r[10]) & (1 << int(r[9])))
        for r in rows
    )
    all_dom_pop = all(d["count"] > 0 for d in meta["domains"]) and len(meta["domains"]) == 14
    check(
        9,
        "14-Domain non-empty & primary_dom ∈ mask",
        dom_ok and all_dom_pop,
        f"14 domains active, min_domain={min(d['count'] for d in meta['domains'])}",
    )

    # 10. 27-Channel bitmask popcount & channel_stats parity
    src_recomputed = [0] * len(SOURCES)
    zero_src = 0
    for r in rows:
        m = int(r[12])
        if m == 0:
            zero_src += 1
        for si in range(len(SOURCES)):
            if m & (1 << si):
                src_recomputed[si] += 1
    meta_src = [meta["channel_stats"].get(s, 0) for s in SOURCES]
    check(
        10,
        "27-Channel bitmask parity with channel_stats",
        zero_src == 0 and src_recomputed == meta_src,
        f"active_channels={sum(1 for c in src_recomputed if c > 0)}/27, zero_src={zero_src}",
    )

    # 11. Empirical GitHub Star Lorenz curve & Gini coefficient
    gh_stars = sorted(int(r[2]) for r in rows if r[18] == 0)
    gini = compute_gini(gh_stars)
    tot_stars = sum(gh_stars)
    top1_n = max(1, len(gh_stars) // 100)
    top1_share = 100.0 * sum(gh_stars[-top1_n:]) / max(1, tot_stars)
    lt60_pct = 100.0 * sum(1 for s in gh_stars if s < 60) / max(1, len(gh_stars))
    check(
        11,
        "Empirical Star Lorenz Gini G ∈ (0.85, 0.99)",
        0.85 < gini < 0.99,
        f"G={gini:.4f}, top1%={top1_share:.1f}%, <60★={lt60_pct:.1f}% ({len(gh_stars)} GH repos)",
    )

    # 12. Niche-gem bit-2 predicate consistency
    niche_rows = [r for r in rows if int(r[8]) & 4]
    niche_consistent = (
        len(niche_rows) == meta["niche_gems_count"]
        and all((not (int(r[8]) & 1)) and int(r[2]) < 60 for r in niche_rows)
    )
    check(
        12,
        "Niche-Gem bit-2 count & (<60★, unarchived)",
        niche_consistent,
        f"niche_gems={len(niche_rows)} ({100*len(niche_rows)/total:.1f}% of catalog)",
    )

    # 13. Deduplication slug extraction idempotence
    test_urls = [
        ("https://github.com/pyscf/pyscf.git", "pyscf/pyscf"),
        ("https://www.github.com/RDKit/rdkit/releases/tag/2025", "rdkit/rdkit"),
        ("https://github.com/topics/chemistry", None),
        ("https://gitlab.com/ase/ase", None),
    ]
    slug_ok = all(map_mod.extract_github_slug(u) == exp for u, exp in test_urls)
    check(13, "GitHub slug extraction & trap exclusion", slug_ok, f"verified {len(test_urls)} URL patterns")

    # 14. False-positive trap guard verification
    traps = [
        {"full_name": "pallets/flask", "description": "Python micro web framework", "topics": ["flask"], "stars": 68000},
        {"full_name": "home-assistant/frontend", "description": "Webcomponents UI", "topics": ["polymer"], "stars": 4000},
        {"full_name": "x/nmr-coin", "description": "Numeraire NMR crypto wallet", "topics": ["nmr", "crypto"], "stars": 90},
        {"full_name": "x/dft-fft", "description": "Audio spectrum FFT analyzer", "topics": ["dft", "audio"], "stars": 80},
    ]
    traps_ok = all(not score_chemistry_relevance(t, {"topic"})[0] for t in traps)
    check(14, "Negative trap-rejection boundary guards", traps_ok, f"rejected {len(traps)}/4 classic trap repos")

    # 15. Zero duplicate full_name keys (case-insensitive)
    seen_names = {str(r[0]).lower() for r in rows}
    check(
        15,
        "Zero duplicate canonical full_name keys",
        len(seen_names) == total,
        f"unique_keys={len(seen_names)}, total_rows={total}",
    )

    # 16. Curated desc_zh.json coverage & lowercase key hygiene
    zh_keys_lower = all(k == k.lower() and isinstance(v, str) and len(v.strip()) >= 8 for k, v in desc_zh.items())
    seed_zh_hits = sum(1 for s in seeds if s["repo"].lower() in desc_zh)
    ng_zh_hits = sum(1 for s in ng_seeds if s["full_name"].lower() in desc_zh)
    check(
        16,
        "Curated desc_zh >= 280 & 100% seed coverage",
        zh_keys_lower and len(desc_zh) >= 280 and seed_zh_hits == len(seeds) and ng_zh_hits == len(ng_seeds),
        f"desc_zh={len(desc_zh)}, GH_seeds={seed_zh_hits}/{len(seeds)}, nonGH_seeds={ng_zh_hits}/{len(ng_seeds)}",
    )

    # 17. Domain Shannon entropy & multi-domain cross-link density
    dom_counts = [d["count"] for d in meta["domains"]]
    dom_tot = sum(dom_counts)
    probs = [c / dom_tot for c in dom_counts if c > 0]
    shannon_bits = -sum(p * math.log2(p) for p in probs)
    norm_ent = shannon_bits / math.log2(len(DOMAINS))
    avg_doms = dom_tot / total
    check(
        17,
        "Domain Shannon entropy & multi-label density",
        3.1 < shannon_bits < math.log2(14) and avg_doms > 1.2,
        f"H={shannon_bits:.3f} bits ({norm_ent*100:.1f}% of log2(14)), avg_domains={avg_doms:.3f}",
    )

    # 18. Multi-channel capture-recapture overlap & channel complementarity
    chan_hist = Counter(popcount(int(r[12])) for r in rows)
    multi_ch = sum(cnt for k, cnt in chan_hist.items() if k >= 2)
    single_ch_pct = 100.0 * chan_hist[1] / total
    check(
        18,
        "Multi-channel overlap (>=8%) & complementarity",
        0.08 <= (multi_ch / total) <= 0.40 and multi_ch >= 2500,
        f"1ch={chan_hist[1]} ({single_ch_pct:.1f}%), 2ch={chan_hist[2]}, 3ch={chan_hist[3]}, 4+ch={sum(v for k,v in chan_hist.items() if k>=4)} ({100*multi_ch/total:.1f}% >=2ch)",
    )

    # 19. Columnar schema compression efficiency vs keyed JSON (measured across full catalog)
    fields = raw["fields"]
    full_keyed_bytes = len(json.dumps([dict(zip(fields, r)) for r in rows], ensure_ascii=False, separators=(",", ":")))
    full_col_bytes = len(json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
    ratio = full_keyed_bytes / max(1, full_col_bytes)
    savings_pct = 100.0 * (1.0 - full_col_bytes / max(1, full_keyed_bytes))
    repos_mb = (PUBLIC_DATA / "repos.json").stat().st_size / (1024 * 1024)
    check(
        19,
        "Columnar encoding compression (>= 1.6x)",
        ratio >= 1.60 and repos_mb < 15.0,
        f"compression={ratio:.2f}x (-{savings_pct:.1f}% vs keyed JSON), repos.json={repos_mb:.2f} MB",
    )

    # 20. Seed recall & 39 flagship benchmark verification.
    # A seed carries the day it was curated ("added"); one that is newer than the snapshot
    # can only arrive with the next crawl, so it is reported as pending instead of missing.
    # Up to 1% may be absent, because an upstream rename or deletion must not stop the sync.
    snapshot_day = str(meta.get("generated_at") or "")[:10]
    absent = [s for s in seeds if s["repo"].lower() not in seen_names]
    pending_seeds = [s["repo"] for s in absent if str(s.get("added") or "") > snapshot_day]
    missing_seeds = [s["repo"] for s in absent if str(s.get("added") or "") <= snapshot_day]
    settled = len(seeds) - len(pending_seeds)
    # A benchmark may live on inside another card once its registry listing is folded into the
    # tool's own repository, e.g. JuliaHub's Clapeyron.jl -> ClapeyronThermo/Clapeyron.jl.
    packages = json.loads((PUBLIC_DATA / "packages.json").read_text(encoding="utf-8"))["packages"]
    folded_names = {str(entry[1]).lower() for entries in packages.values() for entry in entries}
    bench_missing = [
        b for b in BENCHMARK_TOOLS
        if b.lower() not in seen_names and b.split(":", 1)[-1].lower() not in folded_names
    ]
    check(
        20,
        "Seed recall (>= 99%) & 39 flagship benchmarks",
        len(missing_seeds) <= settled * 0.01 and len(bench_missing) == 0,
        f"seeds={settled - len(missing_seeds)}/{settled} (+{len(pending_seeds)} pending next crawl, absent={missing_seeds}), benchmarks={len(BENCHMARK_TOOLS)-len(bench_missing)}/{len(BENCHMARK_TOOLS)}, missing={bench_missing}",
    )

    # 21. Precomputed meta.insights parity with public/data/repos.json
    lang_names = [entry["name"] for entry in meta["languages"]]
    lic_names = [entry["name"] for entry in meta["licenses"]]
    reconstructed = [
        {
            "stars": int(r[2] or 0),
            "language": lang_names[int(r[4])] if 0 <= int(r[4] or 0) < len(lang_names) else "Other",
            "license": lic_names[int(r[5])] if int(r[5] or 0) > 0 and int(r[5] or 0) < len(lic_names) else "",
            "pushed_days": int(r[6]) if r[6] is not None else 9999,
            "flags": int(r[8] or 0),
            "src_mask": int(r[12] or 0),
            "homepage": str(r[14] or ""),
            "quality": float(r[17] or 0.0),
            "platform_idx": int(r[18] or 0) if len(r) > 18 else 0,
        }
        for r in rows
    ]
    expected_insights = map_mod.compute_insights_analytics(reconstructed)
    actual_insights = meta.get("insights")
    insights_ok = isinstance(actual_insights, dict)
    insights_bytes = len(json.dumps(actual_insights, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) if insights_ok else 0
    if insights_ok:
        scalar_keys = (
            "gini",
            "top1Share",
            "nichePct",
            "maxBin",
            "meanQ",
            "medianQ",
            "licensedPct",
            "identifiedLangPct",
            "validHomepagePct",
            "multiChannelPct",
            "beyondGithubPct",
            "active365Pct",
        )
        for key in scalar_keys:
            if key not in actual_insights or not isinstance(actual_insights[key], (int, float)):
                insights_ok = False
                break
            if abs(float(actual_insights[key]) - float(expected_insights[key])) > 1e-9:
                insights_ok = False
                break
        if insights_ok and actual_insights.get("bins") != expected_insights["bins"]:
            insights_ok = False
        actual_pts = actual_insights.get("lorenzPts") if insights_ok else None
        expected_pts = expected_insights["lorenzPts"]
        if (
            insights_ok
            and (
                not isinstance(actual_pts, list)
                or len(actual_pts) != len(expected_pts)
                or any(
                    not isinstance(pt, list)
                    or len(pt) != 2
                    or abs(float(pt[0]) - float(exp_pt[0])) > 1e-9
                    or abs(float(pt[1]) - float(exp_pt[1])) > 1e-9
                    for pt, exp_pt in zip(actual_pts, expected_pts)
                )
            )
        ):
            insights_ok = False
        if insights_ok and insights_bytes > 2048:
            insights_ok = False
    check(
        21,
        "Precomputed meta.insights parity & size",
        insights_ok,
        f"present={isinstance(actual_insights, dict)}, bytes={insights_bytes}, lorenz_pts={len(expected_insights['lorenzPts'])}, gini={expected_insights['gini']:.4f}",
    )

    print(f"\nSUMMARY: {passed}/21 passed, {failed} failed.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
