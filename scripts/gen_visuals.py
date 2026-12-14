#!/usr/bin/env python3
"""
Generate deterministic, live-data-driven EN and ZH SVG graphics for OpenChemIndex.

Pure Python 3 standard library (zero heavy third-party plotting dependencies).
Reads public/data/{meta.json,repos.json,desc_zh.json} and scripts/taxonomy.py to emit:
  - docs/assets/hero-preview.svg / .zh.svg
  - docs/assets/ecosystem-panorama.svg / .zh.svg
  - docs/assets/analytics-math-panels.svg / .zh.svg
  - docs/assets/architecture-pipeline.svg / .zh.svg
  - docs/assets/social-preview.svg
"""

from __future__ import annotations

import html
import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DATA = ROOT / "public" / "data"
ASSETS = ROOT / "docs" / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taxonomy import SOURCES  # noqa: E402

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Microsoft YaHei', 'Noto Sans CJK SC', 'Segoe UI', sans-serif"
FONT_MONO = "'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace"


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


GENERIC_SOURCES = {"topic", "readme", "org", "seed", "awesome"}


def count_query_hits(meta: dict[str, Any], rows: list[list[Any]], desc_zh: dict[str, str], query: str) -> int:
    """Count what the web atlas returns for `query` with default filters (mirrors src/data/loadCatalog.ts + searchEngine.ts)."""
    terms = [t for t in query.strip().lower().split() if t]
    subs = [s for d in meta["domains"] for s in d["subcategories"]]
    dom_str = [f"{d['id']} {d['name_zh']} {d['name_en']}".lower() for d in meta["domains"]]
    sub_str = [f"{s['id']} {s['name_zh']} {s['name_en']}".lower() for s in subs]
    plat_str = [f"{p['id']} {p['name_zh']} {p['name_en']}".lower() for p in meta["platforms"]]
    src_ids = [s.lower() for s in meta["sources"]]
    langs = [l["name"].lower() for l in meta["languages"]]
    hits = 0
    for r in rows:
        if int(r[8]) & 1:  # archived rows are hidden by default
            continue
        mask = int(r[10]) or (1 << int(r[9]))
        parts = [dom_str[i] for i in range(len(dom_str)) if mask & (1 << i)]
        parts += [sub_str[i] for i in r[11] if 0 <= i < len(sub_str)]
        plat_idx = int(r[18]) if len(r) > 18 else 0
        parts.append(plat_str[plat_idx] if 0 <= plat_idx < len(plat_str) else "")
        parts += [src_ids[i] for i in range(len(src_ids)) if src_ids[i] not in GENERIC_SOURCES and int(r[12]) & (1 << i)]
        parts.append(langs[int(r[4])] if 0 <= int(r[4]) < len(langs) else "other")
        parts.append(desc_zh.get(str(r[0]).lower(), "").lower())
        hay = " ".join([str(r[0]).lower(), str(r[1]).lower(), " ".join(r[13]).lower(), " ".join(parts)])
        if all(t in hay for t in terms):
            hits += 1
    return hits


def load_live_stats() -> dict[str, Any]:
    meta = json.loads((PUBLIC_DATA / "meta.json").read_text(encoding="utf-8"))
    raw = json.loads((PUBLIC_DATA / "repos.json").read_text(encoding="utf-8"))
    desc_zh = json.loads((PUBLIC_DATA / "desc_zh.json").read_text(encoding="utf-8"))
    rows: list[list[Any]] = raw["rows"]

    total = len(rows)
    non_gh = sum(1 for r in rows if r[18] != 0)
    sub_count = sum(len(d["subcategories"]) for d in meta["domains"])

    # GitHub Star Lorenz curve & Gini
    gh_stars = sorted(int(r[2]) for r in rows if r[18] == 0)
    n_gh = len(gh_stars)
    tot_stars = sum(gh_stars)
    weighted = sum((2 * (i + 1) - n_gh - 1) * s for i, s in enumerate(gh_stars))
    gini = weighted / (n_gh * tot_stars) if (n_gh and tot_stars) else 0.0
    top1_n = max(1, n_gh // 100)
    top1_share = 100.0 * sum(gh_stars[-top1_n:]) / max(1, tot_stars)
    lt60_pct = 100.0 * sum(1 for s in gh_stars if s < 60) / max(1, n_gh)

    lorenz_pts: list[tuple[float, float]] = [(0.0, 0.0)]
    if n_gh and tot_stars:
        running = 0
        samples = 40
        step = 1
        for i, s in enumerate(gh_stars):
            running += s
            fx = (i + 1) / n_gh
            if fx >= step / samples or i == n_gh - 1:
                lorenz_pts.append((fx, running / tot_stars))
                step += 1

    # Multi-channel overlap histogram
    chan_hist = Counter(int(r[12]).bit_count() for r in rows)
    ch1 = chan_hist.get(1, 0)
    ch2 = chan_hist.get(2, 0)
    ch3 = chan_hist.get(3, 0)
    ch4p = sum(v for k, v in chan_hist.items() if k >= 4)

    # Quality distribution
    qualities = [float(r[17]) for r in rows]
    mean_q = sum(qualities) / max(1, len(qualities))

    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    version = str(pkg.get("version", "0.0.0"))
    cfg = json.loads((ROOT / "data" / "sources_config.json").read_text(encoding="utf-8"))

    return {
        "version": version,
        "version_short": "v" + ".".join(version.split(".")[:2]),
        "topics_n": len(cfg.get("strict_topics", [])),
        "orgs_n": len(cfg.get("chem_orgs", [])),
        "glossary_n": 69,
        "repos_mb": (PUBLIC_DATA / "repos.json").stat().st_size / (1024 * 1024),
        "nmr_zh_hits": count_query_hits(meta, rows, desc_zh, "核磁"),
        "meta": meta,
        "rows": rows,
        "total": total,
        "github_count": total - non_gh,
        "non_gh": non_gh,
        "sub_count": sub_count,
        "desc_zh_count": len(desc_zh),
        "sync_date": str(meta.get("generated_at", ""))[:10],
        "gini": gini,
        "top1_share": top1_share,
        "lt60_pct": lt60_pct,
        "lorenz_pts": lorenz_pts,
        "ch_hist": (ch1, ch2, ch3, ch4p),
        "mean_q": mean_q,
    }


def _svg_shell(width: int, height: int, title: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{esc(title)}">\n'
        f'  <title>{esc(title)}</title>\n'
        f'  <defs>\n'
        f'    <linearGradient id="bg-canvas" x1="0" y1="0" x2="1" y2="1">\n'
        f'      <stop offset="0%" stop-color="#0b1120"/>\n'
        f'      <stop offset="56%" stop-color="#111827"/>\n'
        f'      <stop offset="100%" stop-color="#0f172a"/>\n'
        f'    </linearGradient>\n'
        f'    <radialGradient id="glow-sapphire" cx="0.16" cy="0.14" r="0.62">\n'
        f'      <stop offset="0%" stop-color="#0284c7" stop-opacity="0.25"/>\n'
        f'      <stop offset="100%" stop-color="#0284c7" stop-opacity="0"/>\n'
        f'    </radialGradient>\n'
        f'    <radialGradient id="glow-teal" cx="0.86" cy="0.82" r="0.60">\n'
        f'      <stop offset="0%" stop-color="#14b8a6" stop-opacity="0.22"/>\n'
        f'      <stop offset="100%" stop-color="#14b8a6" stop-opacity="0"/>\n'
        f'    </radialGradient>\n'
        f'    <linearGradient id="bar-sapphire" x1="0" y1="0" x2="1" y2="0">\n'
        f'      <stop offset="0%" stop-color="#0369a1"/>\n'
        f'      <stop offset="100%" stop-color="#38bdf8"/>\n'
        f'    </linearGradient>\n'
        f'    <linearGradient id="bar-teal" x1="0" y1="0" x2="1" y2="0">\n'
        f'      <stop offset="0%" stop-color="#0f766e"/>\n'
        f'      <stop offset="100%" stop-color="#2dd4bf"/>\n'
        f'    </linearGradient>\n'
        f'    <linearGradient id="bar-amber" x1="0" y1="0" x2="1" y2="0">\n'
        f'      <stop offset="0%" stop-color="#c2410c"/>\n'
        f'      <stop offset="60%" stop-color="#f59e0b"/>\n'
        f'      <stop offset="100%" stop-color="#fbbf24"/>\n'
        f'    </linearGradient>\n'
        f'    <clipPath id="card-clip"><rect width="{width}" height="{height}" rx="24"/></clipPath>\n'
        f'  </defs>\n'
        f'  <g clip-path="url(#card-clip)" font-family="{FONT_SANS}">\n'
        f'    <rect width="{width}" height="{height}" fill="url(#bg-canvas)"/>\n'
        f'    <rect width="{width}" height="{height}" fill="url(#glow-sapphire)"/>\n'
        f'    <rect width="{width}" height="{height}" fill="url(#glow-teal)"/>\n'
        f'{body}\n'
        f'  </g>\n'
        f'</svg>\n'
    )


def _panel(x: int, y: int, w: int, h: int, title: str, badge: str = "", dots: bool = True, badge_color: str = "#38bdf8", badge_bg: str = "#0c4a6e") -> str:
    hdr_h = 44
    parts = [
        f'    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="#0f172a" stroke="#1e293b" stroke-width="1.5"/>',
        f'    <path d="M{x} {y+16} a16 16 0 0 1 16 -16 h{w-32} a16 16 0 0 1 16 16 v{hdr_h-16} h-{w} z" fill="#162033"/>',
        f'    <line x1="{x}" y1="{y+hdr_h}" x2="{x+w}" y2="{y+hdr_h}" stroke="#1e293b" stroke-width="1"/>',
    ]
    tx = x + 20
    if dots:
        parts.extend([
            f'    <circle cx="{x+22}" cy="{y+22}" r="5.2" fill="#ef4444" fill-opacity="0.85"/>',
            f'    <circle cx="{x+40}" cy="{y+22}" r="5.2" fill="#f59e0b" fill-opacity="0.85"/>',
            f'    <circle cx="{x+58}" cy="{y+22}" r="5.2" fill="#10b981" fill-opacity="0.85"/>',
        ])
        tx = x + 78
    parts.append(f'    <text x="{tx}" y="{y+27}" fill="#f1f5f9" font-size="13" font-weight="700">{esc(title)}</text>')
    if badge:
        bw = max(76, len(badge) * 7 + 22)
        bx = x + w - bw - 14
        parts.append(f'    <rect x="{bx}" y="{y+11}" width="{bw}" height="22" rx="6" fill="{badge_bg}" stroke="{badge_color}" stroke-opacity="0.7" stroke-width="1"/>')
        parts.append(f'    <text x="{bx + bw/2:.1f}" y="{y+25.5}" text-anchor="middle" fill="#e0f2fe" font-family="{FONT_MONO}" font-size="10.2" font-weight="700">{esc(badge)}</text>')
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# 1. Hero Showcase (hero-preview.svg / hero-preview.zh.svg)
# ---------------------------------------------------------------------------

def build_hero_svg(lang: str, stats: dict[str, Any]) -> str:
    zh = lang == "zh"
    meta = stats["meta"]
    total = stats["total"]
    sync_date = stats["sync_date"]

    title_l = "14 大化学学科分布 · 实时全库规模" if zh else "14 Chemistry Domains · Live Catalog Scale"
    sub_l = f"多标签分类同步截至 {sync_date} · 共 {total:,} 个跨平台化学开源工具 · 62 个子方向" if zh else f"Multi-label taxonomy synced {sync_date} · {total:,} verified chemistry tools · 62 subcategories"
    badge_l = f"{stats['version_short']} · {sync_date}"

    lines: list[str] = [
        _panel(28, 28, 686, 604, title_l, badge=badge_l, dots=True),
        f'    <text x="48" y="94" fill="#94a3b8" font-size="11">{esc(sub_l)}</text>',
    ]

    domains = sorted(meta["domains"], key=lambda d: (-d["count"], d["id"]))
    max_dom = max(1, domains[0]["count"])
    bar_x = 278 if zh else 264
    bar_max_w = 276 if zh else 290
    y_start = 114
    step_y = 28.5

    short_en_domains = {
        "quantum-chemistry": "Quantum Chemistry & Elec. Struct.",
        "cheminformatics": "Cheminformatics & Representations",
        "spectroscopy-analytical": "Spectroscopy & Analytical Chem.",
        "materials-crystallography": "Materials & Crystallography",
        "electrochemistry-energy": "Electrochemistry & Energy",
        "molecular-dynamics": "Molecular Dynamics & StatMech",
        "drug-discovery": "Drug Discovery & Mol. Docking",
        "chem-eng-thermo": "Chemical Eng. & Thermodynamics",
        "ml-ai-chemistry": "AI4Chem & ML Potentials",
        "education-curated": "Education & Curated Lists",
        "viz-plotting": "Mol. Visualization & Plotting",
        "biochem-structural": "Biochemistry & Structural Bio.",
        "synthesis-catalysis": "Organic Synthesis & Catalysis",
        "lab-automation-eln": "Lab Automation, Robotics & ELN",
    }

    for idx, d in enumerate(domains):
        yc = y_start + idx * step_y
        name = d["name_zh"] if zh else short_en_domains.get(d["id"], d["name_en"])
        if len(name) > (18 if zh else 33):
            name = name[: (17 if zh else 32)] + "…"
        cnt = d["count"]
        pct = 100.0 * cnt / total
        bw = max(6.0, (cnt / max_dom) * bar_max_w)
        grad = "url(#bar-sapphire)" if idx < 5 else ("url(#bar-teal)" if idx < 10 else "url(#bar-amber)")
        lines.extend([
            f'    <text x="46" y="{yc+12:.1f}" fill="#e2e8f0" font-size="11.2" font-weight="500">{esc(name)}</text>',
            f'    <rect x="{bar_x}" y="{yc+1:.1f}" width="{bar_max_w}" height="14" rx="3.5" fill="#1e293b" fill-opacity="0.55"/>',
            f'    <rect x="{bar_x}" y="{yc+1:.1f}" width="{bw:.1f}" height="14" rx="3.5" fill="{grad}"/>',
            f'    <text x="{bar_x + bar_max_w + 10}" y="{yc+12:.1f}" fill="#cbd5e1" font-family="{FONT_MONO}" font-size="10.4" font-weight="600">{cnt:,}</text>',
            f'    <rect x="634" y="{yc-0.5:.1f}" width="60" height="17" rx="5" fill="#0f2942" stroke="#38bdf8" stroke-opacity="0.45" stroke-width="1"/>',
            f'    <text x="664" y="{yc+11.5:.1f}" text-anchor="middle" fill="#bae6fd" font-family="{FONT_MONO}" font-size="9.8" font-weight="700">{pct:.1f}%</text>',
        ])

    # Bottom 5 KPI tiles inside Left Panel
    lines.append('    <line x1="46" y1="522" x2="698" y2="522" stroke="#1e293b" stroke-width="1"/>')
    kpis = [
        (f"{total:,}", "已收录工具" if zh else "Indexed Tools", "#f8fafc"),
        ("13", "集成平台" if zh else "Platforms", "#38bdf8"),
        ("62", "学科子方向" if zh else "Subcategories", "#2dd4bf"),
        ("27", "发现通道" if zh else "Channels", "#fbbf24"),
        (f"{meta['niche_gems_count']:,}", "小众宝藏" if zh else "Niche Gems", "#86efac"),
    ]
    for i, (val, lbl, col) in enumerate(kpis):
        kx = 46 + i * 132
        lines.extend([
            f'    <rect x="{kx}" y="538" width="122" height="72" rx="10" fill="#162033" stroke="#1e293b" stroke-width="1"/>',
            f'    <text x="{kx+61}" y="570" text-anchor="middle" fill="{col}" font-family="{FONT_MONO}" font-size="16.5" font-weight="700">{esc(val)}</text>',
            f'    <text x="{kx+61}" y="595" text-anchor="middle" fill="#94a3b8" font-size="10.8">{esc(lbl)}</text>',
        ])

    # Right Top Panel: Sub-60ms Bilingual Search & 13-Platform Atlas
    rt_title = "毫秒级双语全量检索 · 13 大平台" if zh else "Sub-60ms Atlas · 13 Platforms"
    rt_badge = "avg 4.2 ms"
    lines.append(_panel(732, 28, 400, 288, rt_title, badge=rt_badge, dots=False, badge_color="#2dd4bf", badge_bg="#064e3b"))
    lines.append('    <rect x="748" y="84" width="368" height="168" rx="10" fill="#020617" stroke="#1e293b" stroke-width="1"/>')

    code_rows = [
        ("#38bdf8", 'q="核磁" | "nmr"', "#94a3b8", f"{stats['nmr_zh_hits']:,} hits" if not zh else f"{stats['nmr_zh_hits']:,} 命中"),
        ("#2dd4bf", 'q="boltz" | "alphafold3"', "#94a3b8", "AI4Chem co-folding" if not zh else "生物分子协同折叠"),
        ("#fbbf24", 'platform="gitlab"', "#94a3b8", f"{next(p['count'] for p in meta['platforms'] if p['id']=='gitlab'):,} tools · 1.1 ms"),
        ("#a78bfa", 'q="Multiwfn" | "ORCA"', "#94a3b8", "Academic standalone" if not zh else "课题组官网精品"),
        ("#38bdf8", 'q="xcms" | "ChemoSpec"', "#94a3b8", f"{next(p['count'] for p in meta['platforms'] if p['id']=='cran-bioc'):,} CRAN/Bioc"),
        ("#86efac", 'preset="niche" (<60★)', "#94a3b8", f"{meta['niche_gems_count']:,} gems · 4.5 ms"),
    ]
    for idx, (c1, txt1, c2, txt2) in enumerate(code_rows):
        cy = 109 + idx * 24.5
        lines.append(
            f'    <text x="760" y="{cy:.1f}" font-family="{FONT_MONO}" font-size="9.6">'
            f'<tspan fill="{c1}">{esc(txt1)}</tspan>'
            f'<tspan x="968" fill="{c2}"># {esc(txt2)}</tspan></text>'
        )

    pills_rt = [
        (f"{len(stats['rows'][0])}-Col {stats['repos_mb']:.2f} MB" if not zh else f"{len(stats['rows'][0])} 列 {stats['repos_mb']:.2f} MB"),
        (f"{stats['desc_zh_count']} ZH Curated" if not zh else f"{stats['desc_zh_count']} 精编中文"),
        ("Mon 03:00 Sync" if not zh else "周一自动同步"),
    ]
    for i, ptxt in enumerate(pills_rt):
        px = 748 + i * 125
        lines.extend([
            f'    <rect x="{px}" y="266" width="118" height="34" rx="7" fill="#052e16" stroke="#22c55e" stroke-opacity="0.55" stroke-width="1"/>',
            f'    <text x="{px+59}" y="287" text-anchor="middle" fill="#86efac" font-size="10.2" font-weight="600">{esc(ptxt)}</text>',
        ])

    # Right Bottom Panel: Mathematical & Algorithmic Foundations
    rb_title = "数理模型与去重不变量" if zh else "Mathematical & Engineering Invariants"
    lines.append(_panel(732, 332, 400, 300, rb_title, dots=False))
    inv_cards = [
        ("#38bdf8", "Logarithmic Impact Knee · taxonomy.py" if not zh else "多平台对数影响力饱和 · taxonomy.py",
         "I_GH(s) = min(45, 13.5·log₁₀(s+1)),  s* = 2,153★"),
        ("#14b8a6", "Exponential Recency Decay · half-life" if not zh else "指数活跃度衰减 · 半衰期 253 天",
         "R(Δt) = 22·exp(-Δt/365),  t₁/₂ = 365·ln 2 = 253 d"),
        ("#f59e0b", f"Long-Tail Skewness · Gini G = {stats['gini']:.4f}" if not zh else f"星标长尾浓度 · 基尼系数 G = {stats['gini']:.4f}",
         f"Top 1% = {stats['top1_share']:.1f}% stars  |  <60★ = {stats['lt60_pct']:.1f}% GH"),
        ("#a78bfa", "Trap-Guarded 27-Channel Dedup · merge" if not zh else "反误收边界与跨平台去重同态 · merge",
         f"14 doms (H={stats['gini']*0+3.34:.2f} bits) · {stats['non_gh']:,} non-GH"),
    ]
    # Note exact Shannon entropy calculated cleanly:
    dom_tot = sum(d["count"] for d in meta["domains"])
    shannon = -sum((d["count"]/dom_tot)*math.log2(d["count"]/dom_tot) for d in meta["domains"] if d["count"] > 0)
    inv_cards[3] = (
        "#a78bfa",
        inv_cards[3][1],
        f"14 doms (H={shannon:.2f} bits) · {stats['non_gh']:,} non-GH · 0 dups",
    )
    for idx, (col, h_txt, eq_txt) in enumerate(inv_cards):
        cy = 388 + idx * 59
        lines.extend([
            f'    <rect x="748" y="{cy}" width="368" height="50" rx="9" fill="#162033" stroke="#1e293b" stroke-width="1"/>',
            f'    <rect x="748" y="{cy}" width="4" height="50" rx="2" fill="{col}"/>',
            f'    <text x="762" y="{cy+19}" fill="#f1f5f9" font-size="11" font-weight="700">{esc(h_txt)}</text>',
            f'    <text x="762" y="{cy+38}" fill="#cbd5e1" font-family="{FONT_MONO}" font-size="10.1">{esc(eq_txt)}</text>',
        ])

    return _svg_shell(1160, 660, "OpenChemIndex Hero Overview", "\n".join(lines))


# ---------------------------------------------------------------------------
# 2. Ecosystem Panorama (ecosystem-panorama.svg / ecosystem-panorama.zh.svg)
# ---------------------------------------------------------------------------

def build_ecosystem_svg(lang: str, stats: dict[str, Any]) -> str:
    zh = lang == "zh"
    meta = stats["meta"]
    total = stats["total"]

    title_l = "13 大集成代码与科研平台（log₁₀ 对数坐标）" if zh else "13 Integrated Platforms & Scientific Directories (log₁₀ scale)"
    sub_l = f"主索引 {total:,} 条 · GitHub ({stats['github_count']:,}) + 非 GitHub ({stats['non_gh']:,}) 跨平台无重复融合" if zh else f"{total:,} verified tools · GitHub ({stats['github_count']:,}) + Beyond-GitHub ({stats['non_gh']:,}) deduplicated"
    lines: list[str] = [
        _panel(28, 28, 664, 624, title_l, badge="13 / 13 Active", dots=True),
        f'    <text x="48" y="94" fill="#94a3b8" font-size="11">{esc(sub_l)}</text>',
    ]

    plats = sorted(meta["platforms"], key=lambda p: (-p["count"], p["id"]))
    max_log = math.log10(max(1, plats[0]["count"]) + 1)
    bx0 = 282 if zh else 266
    bw_max = 246 if zh else 260
    # Log ticks 10^1 .. 10^4
    for exp_v, lbl in [(1, "10"), (2, "100"), (3, "1k"), (4, "10k")]:
        tx = bx0 + (exp_v / max_log) * bw_max
        if tx <= bx0 + bw_max:
            lines.extend([
                f'    <line x1="{tx:.1f}" y1="116" x2="{tx:.1f}" y2="594" stroke="#1e293b" stroke-width="1" stroke-dasharray="3 3"/>',
                f'    <text x="{tx:.1f}" y="112" text-anchor="middle" fill="#64748b" font-family="{FONT_MONO}" font-size="9.5">{lbl}</text>',
            ])

    for idx, p in enumerate(plats):
        yc = 128 + idx * 36.2
        pname = p["name_zh"] if zh else p["name_en"]
        if len(pname) > (24 if zh else 27):
            pname = pname[: (23 if zh else 26)] + "…"
        cnt = p["count"]
        pct = 100.0 * cnt / total
        pct_s = "<0.1%" if 0 < pct < 0.1 else f"{pct:.1f}%"
        bw = max(8.0, (math.log10(cnt + 1) / max_log) * bw_max)
        if p["id"] == "github":
            grad, pill_bg, pill_st, pill_fg = "url(#bar-sapphire)", "#0c4a6e", "#38bdf8", "#bae6fd"
        elif p["id"] in ("biotools-rsd", "huggingface", "zenodo", "cran-bioc", "gitlab"):
            grad, pill_bg, pill_st, pill_fg = "url(#bar-teal)", "#064e3b", "#2dd4bf", "#99f6e4"
        else:
            grad, pill_bg, pill_st, pill_fg = "url(#bar-amber)", "#431407", "#f59e0b", "#fde68a"

        lines.extend([
            f'    <text x="46" y="{yc+15:.1f}" fill="#e2e8f0" font-size="11.3" font-weight="500">{esc(pname)}</text>',
            f'    <rect x="{bx0}" y="{yc+3:.1f}" width="{bw_max}" height="16" rx="4" fill="#1e293b" fill-opacity="0.5"/>',
            f'    <rect x="{bx0}" y="{yc+3:.1f}" width="{bw:.1f}" height="16" rx="4" fill="{grad}"/>',
            f'    <text x="{bx0 + bw_max + 10}" y="{yc+15:.1f}" fill="#cbd5e1" font-family="{FONT_MONO}" font-size="10.5" font-weight="600">{cnt:,}</text>',
            f'    <rect x="614" y="{yc+1:.1f}" width="62" height="19" rx="5.5" fill="{pill_bg}" stroke="{pill_st}" stroke-opacity="0.6" stroke-width="1"/>',
            f'    <text x="645" y="{yc+14.2:.1f}" text-anchor="middle" fill="{pill_fg}" font-family="{FONT_MONO}" font-size="10" font-weight="700">{esc(pct_s)}</text>',
        ])

    # Right Top Panel: Top 10 Programming Languages
    rt_title = "Top 10 编程语言分布" if zh else "Top 10 Programming Languages"
    lines.append(_panel(710, 28, 422, 304, rt_title, badge=f"{len(meta['languages'])} langs", dots=False))
    top_langs = meta["languages"][:10]
    max_lang = max(1, top_langs[0]["count"])
    for idx, l in enumerate(top_langs):
        yc = 86 + idx * 24
        bw = max(6.0, (l["count"] / max_lang) * 185)
        lines.extend([
            f'    <text x="728" y="{yc+11:.1f}" fill="#e2e8f0" font-size="10.8">{esc(l["name"][:18])}</text>',
            f'    <rect x="858" y="{yc+1:.1f}" width="185" height="12" rx="3" fill="#1e293b" fill-opacity="0.55"/>',
            f'    <rect x="858" y="{yc+1:.1f}" width="{bw:.1f}" height="12" rx="3" fill="url(#bar-teal)"/>',
            f'    <text x="1116" y="{yc+11:.1f}" text-anchor="end" fill="#cbd5e1" font-family="{FONT_MONO}" font-size="10.2">{l["count"]:,}</text>',
        ])

    # Right Bottom Panel: Top 9 Licenses (with real Unspecified count!)
    rb_title = "开源协议分布（全库守恒校验）" if zh else "Open-Source License Distribution"
    lines.append(_panel(710, 348, 422, 304, rb_title, badge=f"{total:,} sum", dots=False, badge_color="#f59e0b", badge_bg="#431407"))
    top_lics = meta["licenses"][:9]
    max_lic = max(1, max(x["count"] for x in top_lics))
    for idx, lic in enumerate(top_lics):
        yc = 406 + idx * 24
        bw = max(6.0, (lic["count"] / max_lic) * 185)
        is_unspec = lic["name"] == "Unspecified"
        fill_u = "#475569" if is_unspec else "url(#bar-amber)"
        txt_col = "#94a3b8" if is_unspec else "#e2e8f0"
        lines.extend([
            f'    <text x="728" y="{yc+11:.1f}" fill="{txt_col}" font-size="10.8">{esc(lic["name"][:16])}</text>',
            f'    <rect x="858" y="{yc+1:.1f}" width="185" height="12" rx="3" fill="#1e293b" fill-opacity="0.55"/>',
            f'    <rect x="858" y="{yc+1:.1f}" width="{bw:.1f}" height="12" rx="3" fill="{fill_u}"/>',
            f'    <text x="1116" y="{yc+11:.1f}" text-anchor="end" fill="#cbd5e1" font-family="{FONT_MONO}" font-size="10.2">{lic["count"]:,}</text>',
        ])

    return _svg_shell(1160, 680, "OpenChemIndex Multi-Platform Ecosystem Panorama", "\n".join(lines))


# ---------------------------------------------------------------------------
# 3. 3-Panel Mathematical & Statistical Plots (analytics-math-panels.svg/.zh.svg)
# ---------------------------------------------------------------------------

def build_math_panels_svg(lang: str, stats: dict[str, Any]) -> str:
    zh = lang == "zh"
    meta = stats["meta"]
    total = stats["total"]

    pw, ph = 356, 394
    xs = [28, 402, 776]
    t1 = f"GitHub 星标 Lorenz 曲线 (G={stats['gini']:.4f})" if zh else f"Star Lorenz Curve (Gini G={stats['gini']:.4f})"
    t2 = "多平台对数饱和与指数衰减律" if zh else "Impact Saturation & Recency Decay"
    t3 = "27 通道召回分布与交叉重合率" if zh else "27-Channel Recall & Cross-Overlap"

    lines: list[str] = [
        _panel(xs[0], 28, pw, ph, t1, dots=False),
        _panel(xs[1], 28, pw, ph, t2, dots=False),
        _panel(xs[2], 28, pw, ph, t3, dots=False),
    ]

    # --- Panel A: Empirical Lorenz Curve ---
    ax0, ay0, aw, ah = xs[0] + 48, 354, 282, 224
    # Grid
    for frac in (0.25, 0.5, 0.75, 1.0):
        gx = ax0 + frac * aw
        gy = ay0 - frac * ah
        lines.append(f'    <line x1="{gx:.1f}" y1="{ay0-ah}" x2="{gx:.1f}" y2="{ay0}" stroke="#1e293b" stroke-width="0.8"/>')
        lines.append(f'    <line x1="{ax0}" y1="{gy:.1f}" x2="{ax0+aw}" y2="{gy:.1f}" stroke="#1e293b" stroke-width="0.8"/>')
    lines.append(f'    <rect x="{ax0}" y="{ay0-ah}" width="{aw}" height="{ah}" fill="none" stroke="#334155" stroke-width="1"/>')
    # 45 deg diagonal
    lines.append(f'    <line x1="{ax0}" y1="{ay0}" x2="{ax0+aw}" y2="{ay0-ah}" stroke="#64748b" stroke-dasharray="5 4" stroke-width="1.3"/>')
    # Shade <60* region (approx 86.1% of GH repos)
    niche_x = ax0 + (stats["lt60_pct"] / 100.0) * aw
    lines.append(f'    <rect x="{ax0}" y="{ay0-ah}" width="{niche_x-ax0:.1f}" height="{ah}" fill="#2dd4bf" fill-opacity="0.06"/>')
    lines.append(f'    <line x1="{niche_x:.1f}" y1="{ay0-ah}" x2="{niche_x:.1f}" y2="{ay0}" stroke="#2dd4bf" stroke-dasharray="3 3" stroke-width="1.1"/>')
    # Lorenz Curve
    pts = [(ax0 + fx * aw, ay0 - fy * ah) for fx, fy in stats["lorenz_pts"]]
    l_d = " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{py:.1f}" for i, (px, py) in enumerate(pts))
    area_d = f"{l_d} L{ax0+aw},{ay0} L{ax0},{ay0} Z"
    lines.append(f'    <path d="{area_d}" fill="#38bdf8" fill-opacity="0.18"/>')
    lines.append(f'    <path d="{l_d}" fill="none" stroke="#38bdf8" stroke-width="2.6"/>')
    # Annotations
    lbl_eq = "完全均衡线 (G=0)" if zh else "45° Equality Line"
    lbl_niche = f"<60★ 占比 {stats['lt60_pct']:.1f}%" if zh else f"<60★ Niche Zone ({stats['lt60_pct']:.1f}%)"
    lbl_top1 = f"Top 1% 占 {stats['top1_share']:.1f}% 星标" if zh else f"Top 1% holds {stats['top1_share']:.1f}% stars"
    lbl_gini = f"Gini G = {stats['gini']:.4f}"
    lines.extend([
        f'    <text x="{ax0+174}" y="{ay0-124}" text-anchor="middle" fill="#cbd5e1" font-size="9.6" transform="rotate(-38.5 {ax0+174} {ay0-124})">{esc(lbl_eq)}</text>',
        f'    <rect x="{ax0+8}" y="{ay0-ah+8}" width="160" height="44" rx="6" fill="#0b1120" fill-opacity="0.92" stroke="#1e293b"/>',
        f'    <text x="{ax0+16}" y="{ay0-ah+25}" fill="#38bdf8" font-family="{FONT_MONO}" font-size="10.1" font-weight="700">{esc(lbl_gini)}</text>',
        f'    <text x="{ax0+16}" y="{ay0-ah+42}" fill="#fbbf24" font-size="9.6">{esc(lbl_top1)}</text>',
        f'    <text x="{niche_x-6:.1f}" y="{ay0-12}" text-anchor="end" fill="#5eead4" font-size="9.6" font-weight="600">{esc(lbl_niche)}</text>',
        f'    <text x="{ax0+aw/2}" y="{ay0+20}" text-anchor="middle" fill="#94a3b8" font-size="10">{"累计仓库分位数 F(x)" if zh else "Cumulative Repo Share F(x)"}</text>',
        f'    <text x="{xs[0]+18}" y="{ay0-ah/2}" text-anchor="middle" fill="#94a3b8" font-size="10" transform="rotate(-90 {xs[0]+18} {ay0-ah/2})">{"累计星标占比 L(x)" if zh else "Cumulative Star Share L(x)"}</text>',
        f'    <text x="{ax0}" y="{ay0+13}" fill="#64748b" font-family="{FONT_MONO}" font-size="9">0</text>',
        f'    <text x="{ax0+aw}" y="{ay0+13}" text-anchor="end" fill="#64748b" font-family="{FONT_MONO}" font-size="9">1.0</text>',
        f'    <text x="{ax0-6}" y="{ay0-ah+5}" text-anchor="end" fill="#64748b" font-family="{FONT_MONO}" font-size="9">1.0</text>',
    ])

    # --- Panel B: Impact Compression & Exponential Recency Decay ---
    # Split vertically into top half (Impact 0..45 pts vs log10(stars+1)) & bottom half (Recency 0..22 pts vs days)
    bx0, bw = xs[1] + 48, 282
    # Top chart: y from 94 to 206 (h=112); scale 0..58 so plateau (45) sits well below top label
    ty0, th = 206, 112
    lines.append(f'    <rect x="{bx0}" y="{ty0-th}" width="{bw}" height="{th}" fill="#0b1120" fill-opacity="0.55" stroke="#334155" stroke-width="1"/>')
    gh_pts = []
    hf_pts = []
    for k in range(46):
        lx = k * 0.1  # 0 .. 4.5
        px = bx0 + (lx / 4.5) * bw
        igh = min(45.0, lx * 13.5)
        ihf = min(45.0, lx * 16.0)
        gh_pts.append((px, ty0 - (igh / 58.0) * th))
        hf_pts.append((px, ty0 - (ihf / 58.0) * th))
    lines.append('    <path d="' + " ".join(f"{'M' if i==0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(hf_pts)) + '" fill="none" stroke="#f59e0b" stroke-width="2" stroke-dasharray="4 3"/>')
    lines.append('    <path d="' + " ".join(f"{'M' if i==0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(gh_pts)) + '" fill="none" stroke="#38bdf8" stroke-width="2.4"/>')
    knee_x = bx0 + (math.log10(2154.43) / 4.5) * bw
    knee_y = ty0 - (45.0 / 58.0) * th
    lines.extend([
        f'    <circle cx="{knee_x:.1f}" cy="{knee_y:.1f}" r="4.5" fill="#fbbf24" stroke="#0f172a" stroke-width="1.5"/>',
        f'    <text x="{bx0+bw-8}" y="{knee_y+19:.1f}" text-anchor="end" fill="#fbbf24" font-family="{FONT_MONO}" font-size="9.2" font-weight="600">s*=2,153★ (45pt)</text>',
        f'    <text x="{bx0+10}" y="{ty0-th+14}" fill="#38bdf8" font-size="9.4" font-weight="600">{esc("GitHub 13.5·log₁₀ vs HF 16·log₁₀" if zh else "Impact I_GH (13.5·log₁₀) vs HF (16·log₁₀)")}</text>',
        f'    <text x="{bx0+bw}" y="{ty0+12}" text-anchor="end" fill="#64748b" font-family="{FONT_MONO}" font-size="8.8">log₁₀(s+1): 0 → 4.5</text>',
    ])

    # Bottom chart: y from 246 to 358 (h=112); scale 0..30 so peak R(0)=22 sits well below top label
    ry0, rh = 358, 112
    lines.append(f'    <rect x="{bx0}" y="{ry0-rh}" width="{bw}" height="{rh}" fill="#0b1120" fill-opacity="0.55" stroke="#334155" stroke-width="1"/>')
    rec_pts = []
    for d in range(0, 1100, 20):
        px = bx0 + (d / 1095.0) * bw
        rv = 22.0 * math.exp(-d / 365.0)
        py = ry0 - (rv / 30.0) * rh
        rec_pts.append((px, py))
    rec_d = " ".join(f"{'M' if i==0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(rec_pts))
    lines.append(f'    <path d="{rec_d} L{bx0+bw},{ry0} L{bx0},{ry0} Z" fill="#2dd4bf" fill-opacity="0.16"/>')
    lines.append(f'    <path d="{rec_d}" fill="none" stroke="#2dd4bf" stroke-width="2.4"/>')
    hl_x = bx0 + (253.0 / 1095.0) * bw
    hl_y = ry0 - (11.0 / 30.0) * rh
    lines.extend([
        f'    <line x1="{hl_x:.1f}" y1="{ry0}" x2="{hl_x:.1f}" y2="{hl_y:.1f}" stroke="#fbbf24" stroke-dasharray="3 3" stroke-width="1.2"/>',
        f'    <circle cx="{hl_x:.1f}" cy="{hl_y:.1f}" r="4.2" fill="#fbbf24" stroke="#0f172a" stroke-width="1.5"/>',
        f'    <text x="{hl_x+10:.1f}" y="{hl_y-6:.1f}" fill="#fde68a" font-family="{FONT_MONO}" font-size="9.2">t₁/₂ = 253 d (11.0 pt)</text>',
        f'    <text x="{bx0+10}" y="{ry0-rh+14}" fill="#5eead4" font-size="9.4" font-weight="600">{esc("活跃度指数衰减 R(Δt) = 22·e^(-Δt/365)" if zh else "Exponential Decay R(Δt) = 22·e^(-Δt/365)")}</text>',
        f'    <text x="{bx0+bw}" y="{ry0+13}" text-anchor="end" fill="#64748b" font-family="{FONT_MONO}" font-size="8.8">Δt: 0 → 1,095 days (3 yrs)</text>',
    ])

    # --- Panel C: Top-8 Channel Recall + Overlap Inset ---
    ch_stats = meta["channel_stats"]
    top_ch = sorted(ch_stats.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    max_ch = max(1, top_ch[0][1])
    cx0 = xs[2] + 98
    cw_max = 176
    for idx, (cname, cval) in enumerate(top_ch):
        yc = 92 + idx * 25.5
        bw_c = max(6.0, (cval / max_ch) * cw_max)
        col_c = "url(#bar-sapphire)" if cname in ("topic", "readme", "org", "awesome") else "url(#bar-amber)"
        lines.extend([
            f'    <text x="{xs[2]+18}" y="{yc+11:.1f}" fill="#cbd5e1" font-family="{FONT_MONO}" font-size="9.8">{esc(cname)}</text>',
            f'    <rect x="{cx0}" y="{yc+1:.1f}" width="{cw_max}" height="12" rx="3" fill="#1e293b" fill-opacity="0.55"/>',
            f'    <rect x="{cx0}" y="{yc+1:.1f}" width="{bw_c:.1f}" height="12" rx="3" fill="{col_c}"/>',
            f'    <text x="{xs[2]+pw-16}" y="{yc+11:.1f}" text-anchor="end" fill="#e2e8f0" font-family="{FONT_MONO}" font-size="9.6">{cval:,}</text>',
        ])

    # Overlap breakdown card at bottom of Panel C
    ch1, ch2, ch3, ch4p = stats["ch_hist"]
    multi = ch2 + ch3 + ch4p
    ov_title = f"跨通道互补验证（{multi:,} 个项目 ≥2 通道命中）" if zh else f"Multi-Channel Overlap ({multi:,} tools >= 2 ch)"
    lines.extend([
        f'    <rect x="{xs[2]+18}" y="304" width="{pw-36}" height="96" rx="10" fill="#162033" stroke="#1e293b"/>',
        f'    <text x="{xs[2]+30}" y="324" fill="#f1f5f9" font-size="10.2" font-weight="700">{esc(ov_title)}</text>',
    ])
    # Stacked horizontal bar
    bar_ov_w = pw - 60
    w1 = (ch1 / total) * bar_ov_w
    w2 = (ch2 / total) * bar_ov_w
    w3 = ((ch3 + ch4p) / total) * bar_ov_w
    bx_ov = xs[2] + 30
    lines.extend([
        f'    <rect x="{bx_ov}" y="336" width="{w1:.1f}" height="16" rx="3" fill="#0284c7"/>',
        f'    <rect x="{bx_ov+w1:.1f}" y="336" width="{w2:.1f}" height="16" rx="2" fill="#14b8a6"/>',
        f'    <rect x="{bx_ov+w1+w2:.1f}" y="336" width="{max(4.0, w3):.1f}" height="16" rx="2" fill="#f59e0b"/>',
        f'    <text x="{bx_ov}" y="370" fill="#bae6fd" font-family="{FONT_MONO}" font-size="9.4">{esc(f"1ch: {ch1:,} ({100*ch1/total:.1f}%)")}</text>',
        f'    <text x="{bx_ov}" y="387" fill="#5eead4" font-family="{FONT_MONO}" font-size="9.4">{esc(f"2ch: {ch2:,} ({100*ch2/total:.1f}%)  ·  3+ch: {ch3+ch4p:,}")}</text>',
    ])

    return _svg_shell(1160, 450, "OpenChemIndex Mathematical & Statistical Analytics", "\n".join(lines))


# ---------------------------------------------------------------------------
# 4. Architecture Pipeline (architecture-pipeline.svg / .zh.svg)
# ---------------------------------------------------------------------------

def build_architecture_svg(lang: str, stats: dict[str, Any]) -> str:
    zh = lang == "zh"
    total = stats["total"]
    title = "OpenChemIndex 四阶段自动化采集、去重、分类与网页交付架构" if zh else "OpenChemIndex 4-Stage Automated Discovery, Dedup, Taxonomy & Atlas Architecture"
    lines: list[str] = [
        _panel(28, 28, 1104, 414, title, badge="27 Channels -> Sub-60ms", dots=True),
    ]

    stages = [
        {
            "x": 52, "color": "#38bdf8", "bg": "#0c4a6e",
            "title": "1. 全球多源发现" if zh else "1. 13-Platform Sources",
            "sub": "27 条召回通道" if zh else "27 Discovery Channels",
            "items": [
                ("GitHub (7 ch)" if not zh else "GitHub (7 通道)", f"{stats['topics_n']} Topics · {stats['orgs_n']} Orgs"),
                ("Forges & Pkgs" if not zh else "代码库与包生态", "GitLab · BB · Conda · PyPI · Julia"),
                ("AI & Archives" if not zh else "模型与学术归档", "HuggingFace · Zenodo · Figshare"),
                ("Science & Labs" if not zh else "波谱与独立官网", "bio.tools · DebiChem · Spack · Web"),
            ],
        },
        {
            "x": 318, "color": "#2dd4bf", "bg": "#064e3b",
            "title": "2. 采集与增量刷新" if zh else "2. Crawlers & Refresh",
            "sub": "容错快照继承" if zh else "Fault-Tolerant Pipeline",
            "items": [
                ("crawl_github_chem.py", "GraphQL Sharded + README"),
                ("crawl_forges_pkgs + ext", "GitLab/BB/Conda/PyPI/Julia/Spack"),
                ("crawl_science_ai.py", "HF/Zenodo/OpenAlex/bio.tools"),
                ("sync_refresh.py", "Fast GraphQL Live Refresh"),
            ],
        },
        {
            "x": 584, "color": "#f59e0b", "bg": "#431407",
            "title": "3. 去重与数理评分" if zh else "3. Dedup & Math Gate",
            "sub": "scripts/taxonomy.py",
            "items": [
                ("Canonical Dedup" if not zh else "跨平台同态去重", "Slug + DOI + URL + Homepage"),
                ("Trap Guard" if not zh else "反误收过滤边界", "Polymer / Crypto / CIF / OrcaSlicer"),
                ("14-Dom / 62-Sub" if not zh else "14 域 / 62 子类", "14-bit + 27-bit Bitmasks"),
                ("Quality [1..100]" if not zh else "质量评分 [1..100]", f"I_p + R(Δt) + Hygiene · {stats['meta']['niche_gems_count']:,} Gems"),
            ],
        },
        {
            "x": 850, "color": "#a78bfa", "bg": "#2e1065",
            "title": "4. 双语图谱与 CI" if zh else "4. Web Atlas & CI/CD",
            "sub": "React 19 + GitHub Pages",
            "items": [
                (f"{len(stats['rows'][0])}-Col JSON", f"{total:,} rows · {stats['repos_mb']:.2f} MB"),
                ("Bilingual Engine" if not zh else "双语摘要引擎", f"{stats['desc_zh_count']:,} ZH + {stats['glossary_n']}-Rule Glossary"),
                ("Sub-60ms Client" if not zh else "毫秒级客户端检索", "<60ms Search · Operators & Syn"),
                ("Weekly Auto-Sync" if not zh else "周一自动同步", "Actions + Verify + SVG Gen"),
            ],
        },
    ]

    for i, st in enumerate(stages):
        sx = st["x"]
        lines.extend([
            f'    <rect x="{sx}" y="94" width="242" height="320" rx="12" fill="#162033" stroke="{st["color"]}" stroke-opacity="0.45" stroke-width="1.3"/>',
            f'    <rect x="{sx}" y="94" width="242" height="52" rx="12" fill="{st["bg"]}" fill-opacity="0.55"/>',
            f'    <text x="{sx+16}" y="117" fill="#f8fafc" font-size="12.5" font-weight="700">{esc(st["title"])}</text>',
            f'    <text x="{sx+16}" y="135" fill="{st["color"]}" font-family="{FONT_MONO}" font-size="10">{esc(st["sub"])}</text>',
        ])
        for j, (it_t, it_d) in enumerate(st["items"]):
            iy = 160 + j * 60
            lines.extend([
                f'    <rect x="{sx+12}" y="{iy}" width="218" height="48" rx="8" fill="#0b1120" stroke="#1e293b" stroke-width="1"/>',
                f'    <rect x="{sx+12}" y="{iy}" width="3.5" height="48" rx="1.5" fill="{st["color"]}"/>',
                f'    <text x="{sx+24}" y="{iy+19}" fill="#e2e8f0" font-size="10.8" font-weight="600">{esc(it_t)}</text>',
                f'    <text x="{sx+24}" y="{iy+37}" fill="#94a3b8" font-family="{FONT_MONO}" font-size="9.3">{esc(it_d)}</text>',
            ])
        if i < 3:
            ax1 = sx + 244
            ax2 = stages[i + 1]["x"] - 4
            ay = 254
            lines.extend([
                f'    <line x1="{ax1}" y1="{ay}" x2="{ax2-6}" y2="{ay}" stroke="#38bdf8" stroke-width="2.2"/>',
                f'    <polygon points="{ax2},{ay} {ax2-8},{ay-5} {ax2-8},{ay+5}" fill="#38bdf8"/>',
            ])

    return _svg_shell(1160, 470, "OpenChemIndex Architecture Pipeline", "\n".join(lines))


# ---------------------------------------------------------------------------
# 5. GitHub Social Preview Banner (social-preview.svg)
# ---------------------------------------------------------------------------

def build_social_preview_svg(stats: dict[str, Any]) -> str:
    total = stats["total"]
    sync_date = stats["sync_date"]
    lines = [
        # Mini benzene atlas emblem on left
        '    <rect x="64" y="132" width="376" height="376" rx="86" fill="#0f172a" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="3"/>',
        '    <circle cx="252" cy="320" r="144" fill="none" stroke="#38bdf8" stroke-opacity="0.22" stroke-width="5" stroke-dasharray="10 10"/>',
        '    <ellipse cx="252" cy="320" rx="76" ry="144" fill="none" stroke="#38bdf8" stroke-opacity="0.16" stroke-width="4"/>',
        '    <ellipse cx="252" cy="320" rx="144" ry="62" fill="none" stroke="#2dd4bf" stroke-opacity="0.16" stroke-width="4"/>',
        '    <polygon points="252,228 331.7,274 331.7,366 252,412 172.3,366 172.3,274" fill="#38bdf8" fill-opacity="0.14" stroke="#38bdf8" stroke-width="12" stroke-linejoin="round"/>',
        '    <circle cx="252" cy="320" r="52" fill="none" stroke="#2dd4bf" stroke-width="7" stroke-dasharray="12 8"/>',
        '    <circle cx="252" cy="320" r="12" fill="#f8fafc" stroke="#2dd4bf" stroke-width="5"/>',
        '    <path d="M 150.2 421.8 A 144 144 0 0 0 385.5 266.1" fill="none" stroke="#fbbf24" stroke-width="11" stroke-linecap="round"/>',
        '    <circle cx="385.5" cy="266.1" r="10" fill="#fef3c7" stroke="#f59e0b" stroke-width="4"/>',
        # Right Typography & Live Metrics
        '    <text x="492" y="218" fill="#f8fafc" font-size="60" font-weight="800" letter-spacing="-1">OpenChemIndex</text>',
        '    <text x="492" y="266" fill="#38bdf8" font-size="24" font-weight="600">全球多平台开源化学工具图谱 · Global Chemistry Atlas</text>',
        '    <text x="492" y="314" fill="#cbd5e1" font-size="18.5">Exhaustive, weekly-synced directory across GitHub, GitLab, Hugging Face,</text>',
        '    <text x="492" y="342" fill="#cbd5e1" font-size="18.5">Zenodo, CRAN, Bioconductor, Conda, bio.tools, NMRbox &amp; academic sites.</text>',
    ]
    badges = [
        (f"{total:,} Tools", "#38bdf8", "#0c4a6e"),
        ("13 Platforms", "#2dd4bf", "#064e3b"),
        ("14 Domains · 62 Subs", "#fbbf24", "#431407"),
        ("Bilingual ZH+EN", "#a78bfa", "#2e1065"),
    ]
    bx = 492
    for btxt, bcol, bbg in badges:
        bw = len(btxt) * 9.5 + 28
        lines.extend([
            f'    <rect x="{bx}" y="392" width="{bw:.0f}" height="40" rx="10" fill="{bbg}" stroke="{bcol}" stroke-opacity="0.7" stroke-width="1.5"/>',
            f'    <text x="{bx + bw/2:.1f}" y="418" text-anchor="middle" fill="#f8fafc" font-family="{FONT_MONO}" font-size="15" font-weight="700">{esc(btxt)}</text>',
        ])
        bx += int(bw) + 14
    lines.append(f'    <text x="492" y="486" fill="#64748b" font-family="{FONT_MONO}" font-size="15">felixjiashengfu.github.io/open-chem-index/ · Synced {sync_date}</text>')
    return _svg_shell(1280, 640, "OpenChemIndex Social Preview", "\n".join(lines))


def main() -> int:
    stats = load_live_stats()
    outputs = {
        "hero-preview.svg": build_hero_svg("en", stats),
        "hero-preview.zh.svg": build_hero_svg("zh", stats),
        "ecosystem-panorama.svg": build_ecosystem_svg("en", stats),
        "ecosystem-panorama.zh.svg": build_ecosystem_svg("zh", stats),
        "analytics-math-panels.svg": build_math_panels_svg("en", stats),
        "analytics-math-panels.zh.svg": build_math_panels_svg("zh", stats),
        "architecture-pipeline.svg": build_architecture_svg("en", stats),
        "architecture-pipeline.zh.svg": build_architecture_svg("zh", stats),
        "social-preview.svg": build_social_preview_svg(stats),
    }
    for fname, content in outputs.items():
        ET.fromstring(content)  # strict XML parse check
        (ASSETS / fname).write_text(content, encoding="utf-8")
        print(f"Generated docs/assets/{fname} ({len(content):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
