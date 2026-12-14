#!/usr/bin/env python3
"""Generate the bilingual README figures from the weekly catalog using only the standard library.

The data column names are defined in public/data/repos.json. The order of meta.domains
defines the bit positions in domMask, even when the figure sorts fields by size.
"""

from __future__ import annotations

import html
import json
import math
import xml.etree.ElementTree as ET
from bisect import bisect_right
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DATA = ROOT / "public" / "data"
ASSETS = ROOT / "docs" / "assets"

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Microsoft YaHei', 'Noto Sans CJK SC', 'Segoe UI', sans-serif"
FONT_MONO = "'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace"
SERIF = "Georgia, 'Times New Roman', 'Songti SC', 'Noto Serif CJK SC', SimSun, serif"
WIDTH, LEFT, RIGHT = 1100, 32, 1068
# Ink, grid and a single sequential scale. The color scheme follows the embedding page.
COLORS = {
    "paper": ("#fcfcfa", "#10151b"),
    "ink": ("#182731", "#eef2f4"),
    "muted": ("#536472", "#a7b5c1"),
    "axis": ("#70818c", "#8899a8"),
    "rule": ("#bcc7cb", "#394651"),
    "grid": ("#dee4e5", "#28333e"),
    "bar": ("#405f73", "#91afc3"),
    "accent": ("#006d6b", "#6ed2bf"),
    "heat1": ("#e1edeb", "#20333c"),
    "heat2": ("#bad9d4", "#2c5057"),
    "heat3": ("#80b9b1", "#3b797a"),
    "heat4": ("#3d9188", "#57a69d"),
    "heat5": ("#005c5b", "#90e1cd"),
}


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def field_overlap(masks: list[int], order: list[int]) -> tuple[int, Counter[tuple[int, int]]]:
    """Count each distinct field pair once per entry, including three-way assignments."""
    pairs: Counter[tuple[int, int]] = Counter()
    multi = 0
    for mask, freq in Counter(masks).items():
        if mask.bit_count() < 2:
            continue
        multi += freq
        assigned = [i for i, bit in enumerate(order) if mask & (1 << bit)]
        for pair in combinations(assigned, 2):
            pairs[pair] += freq
    return multi, pairs


def lorenz(stars: list[int]) -> tuple[list[tuple[float, float]], float]:
    """The empirical curve is exactly linear within tied ranks. Keep every change of slope."""
    n, total = len(stars), sum(stars)
    if not total:
        return [], 0.0
    curve = [(0.0, 0.0)]
    rank = cumulative = 0
    for value, count in sorted(Counter(stars).items()):
        rank += count
        cumulative += value * count
        curve.append((rank / n, cumulative / total))
    gini = 1 - math.fsum((b - a) * (v + u) for (a, u), (b, v) in zip(curve, curve[1:]))
    return curve, gini


def load_live_stats() -> dict[str, Any]:
    def read(name: str) -> Any:
        return json.loads((PUBLIC_DATA / name).read_text(encoding="utf-8"))

    meta, raw = read("meta.json"), read("repos.json")
    rows, columns = raw["rows"], raw["fields"]
    dom, plat, star, src = map(columns.index, ("domMask", "platformIdx", "stars", "srcMask"))
    domains = meta["domains"]
    order = sorted(range(len(domains)), key=lambda i: (-domains[i]["count"], domains[i]["id"]))
    multi, pairs = field_overlap([r[dom] for r in rows], order)
    github = next(i for i, p in enumerate(meta["platforms"]) if p["id"] == "github")
    stars = sorted(r[star] for r in rows if r[plat] == github)
    curve, gini = lorenz(stars)
    total = len(rows)
    return {
        "meta": meta,
        "total": total,
        "columns": len(columns),
        "domains": [domains[i] for i in order],
        "sub_count": sum(len(d["subcategories"]) for d in domains),
        "multi": multi,
        "pairs": pairs,
        "github_count": len(stars),
        "non_gh": total - len(stars),
        "sync_date": meta["generated_at"][:10],
        "repos_mib": (PUBLIC_DATA / "repos.json").stat().st_size / (1024 * 1024),
        "desc_zh_count": len(read("desc_zh.json")),
        "gini": gini,
        "top1_share": 100 * sum(stars[-max(1, len(stars) // 100):]) / max(1, sum(stars)),
        "lorenz_pts": curve,
        "ch_multi": sum(r[src].bit_count() > 1 for r in rows),
    }


def styles() -> str:
    light = "".join(f".{k}{{color:{v[0]}}}" for k, v in COLORS.items())
    dark = "".join(f".{k}{{color:{v[1]}}}" for k, v in COLORS.items())
    return (f"<style>{light}@media (prefers-color-scheme:dark){{{dark}}}"
            "text{font-variant-numeric:tabular-nums}</style>")


class Figure:
    """Drawing primitives in viewBox units. All text stays selectable in the standalone SVG."""

    def __init__(self, lang: str, number: int, title: str, summary: str, date: str, height: int):
        self.zh = lang == "zh"
        self.height = height
        self.svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" '
            f'role="img" lang="{lang}" aria-labelledby="title desc" font-family="{FONT_SANS}" fill="currentColor">',
            f'<title id="title">{esc(title)}</title>',
            f'<desc id="desc">{esc(summary)}</desc>',
            styles(),
        ]
        self.rect(0, 0, WIDTH, height, "paper")
        self.text(LEFT, 53, f"图 {number}" if self.zh else f"Fig. {number}", 24, "accent", font=SERIF, bold=True)
        self.line(116, 28, 116, 57, "rule", 1.4)
        self.text(139, 55, title, 34, font=SERIF, bold=True)
        self.text(RIGHT, 51, date, 16, "muted", "end", font=FONT_MONO)
        self.text(LEFT, 94, summary, 18, "muted")
        self.line(LEFT, 119, RIGHT, 119, "axis", 1.3)

    def text(self, x, y, s, size=17, color="ink", anchor="start", *, bold=False, font=None):
        face = f' font-family="{font}"' if font else ""
        weight = ' font-weight="600"' if bold else ""
        self.svg.append(f'<text class="{color}" x="{x:g}" y="{y:g}" font-size="{size}" '
                        f'text-anchor="{anchor}"{face}{weight}>{esc(str(s))}</text>')

    def rect(self, x, y, w, h, color, label=""):
        desc = f"<title>{esc(label)}</title>" if label else ""
        self.svg.append(f'<rect class="{color}" x="{x:g}" y="{y:g}" width="{w:.2f}" height="{h:g}">{desc}</rect>')

    def path(self, d, color="axis", width=1, dash=""):
        style = f' stroke-dasharray="{dash}"' if dash else ""
        self.svg.append(f'<path class="{color}" d="{d}" fill="none" stroke="currentColor" '
                        f'stroke-width="{width}"{style}/>')

    def line(self, x, y, x2, y2, color="grid", width=1, dash=""):
        self.path(f"M{x:g} {y:g}L{x2:g} {y2:g}", color, width, dash)

    def dot(self, x, y, r=5, color="accent"):
        self.svg.append(f'<circle class="{color}" cx="{x:.2f}" cy="{y:.2f}" r="{r:g}"/>')

    def panel(self, x, y, letter, label):
        self.text(x, y, letter, 18, "accent", bold=True, font=FONT_MONO)
        self.text(x + 29, y, label, 20, bold=True)

    def finish(self) -> str:
        return "\n".join([*self.svg, "</svg>", ""])


SHORT_DOMAINS = {
    "cheminformatics": "Cheminformatics",
    "spectroscopy-analytical": "Spectroscopy & analysis",
    "quantum-chemistry": "Quantum chemistry",
    "materials-crystallography": "Materials & crystals",
    "molecular-dynamics": "Molecular dynamics",
    "drug-discovery": "Drug discovery & docking",
    "chem-eng-thermo": "Chemical engineering",
    "ml-ai-chemistry": "AI & ML potentials",
    "education-curated": "Education & resources",
    "biochem-structural": "Biochemistry & structure",
    "electrochemistry-energy": "Electrochemistry & energy",
    "synthesis-catalysis": "Synthesis & catalysis",
    "viz-plotting": "Molecular visualization",
    "lab-automation-eln": "Lab automation & ELNs",
}


def build_hero_svg(lang: str, stats: dict[str, Any]) -> str:
    zh = lang == "zh"
    domains, pairs = stats["domains"], stats["pairs"]
    n, total, multi = len(domains), stats["total"], stats["multi"]
    title = "化学软件的学科分布与交集" if zh else "Chemistry fields and their overlap"
    summary = (f"共收录 {total:,} 条记录，涵盖 {n} 个学科。其中 {multi:,} 条（{multi / total:.1%}）涉及多个学科。"
               if zh else f"Of {total:,} entries across {n} fields, {multi:,} ({multi / total:.1%}) belong to more than one field.")
    step, top = 28, 209
    bottom = top + n * step
    f = Figure(lang, 1, title, summary, stats["sync_date"], bottom + 95)
    f.panel(LEFT, 157, "A", "各学科收录量" if zh else "Entries by field")
    f.panel(676, 157, "B", "两学科共同收录的条目数" if zh else "Entries shared by two fields")
    f.text(LEFT, 191, "学科" if zh else "Field", 15, "muted")
    f.text(555, 191, "条目数" if zh else "Count", 15, "muted", "end")
    f.text(644, 191, "全库占比" if zh else "Share", 15, "muted", "end")
    bar_x, bar_w = 299, 182
    largest = nice_limit(domains[0]["count"])
    for i in range(3):
        x = bar_x + bar_w * i / 2
        f.line(x, top, x, bottom, "rule" if not i else "grid")
        f.text(x, 191, f"{round(largest * i / 2):,}", 14, "muted", "middle")
    labels = [d["name_zh"] if zh else SHORT_DOMAINS.get(d["id"], d["name_en"]) for d in domains]
    for i, (d, label) in enumerate(zip(domains, labels)):
        y = top + (i + .5) * step
        value = d["count"]
        f.text(LEFT, y + 5, f"{i+1:02}", 14, "muted", font=FONT_MONO)
        f.text(66, y + 6, label, 16.5)
        f.rect(bar_x, y - 6, bar_w * value / largest, 12, "bar", d["name_" + lang])
        f.text(555, y + 6, f"{value:,}", 17, "ink", "end", bold=True)
        f.text(644, y + 6, f"{value / total:.1%}", 16, "muted", "end")
        f.text(676 + step * (i + .5), 191, f"{i+1:02}", 14, "muted", "middle", font=FONT_MONO)
        for j, other in enumerate(labels):
            x = 676 + j * step
            if i == j:
                f.line(x + 6, y - 8, x + 22, y + 8, "axis", 1.4)
                continue
            count = pairs[tuple(sorted((i, j)))]
            level = bisect_right([1, 25, 100, 250, 500], count)
            f.rect(x + 1, y - 13, 26, 26, f"heat{level}" if level else "paper",
                   f"{label} × {other} · {count:,}")
    f.line(LEFT, bottom + 19, RIGHT, bottom + 19, "rule")
    f.text(LEFT, bottom + 50, "共同收录条数" if zh else "Shared entries", 16, bold=True)
    for i, key in enumerate(("1–24", "25–99", "100–249", "250–499", "≥500")):
        x = (178, 255, 345, 451, 560)[i]
        f.rect(x, bottom + 36, 16, 16, f"heat{i+1}")
        f.text(x + 23, bottom + 50, key, 15, "muted")
    if pairs:
        (a, b), count = pairs.most_common(1)[0]
        note = f"最大交集 · {a+1:02} × {b+1:02} · {count:,} 条" if zh else f"Largest overlap · {a+1:02} × {b+1:02} · {count:,} entries"
        f.text(676, bottom + 50, note, 16, "accent", bold=True)
    return f.finish()


def nice_limit(v: int) -> int:
    """Round a count axis up to a whole multiple of its leading decimal place."""
    unit = 10 ** max(0, len(str(max(1, v))) - 1)
    return max(1, math.ceil(v / unit)) * unit


def rank_bars(f: Figure, items, left, top, start, end, right, step, limit):
    """Use one linear scale across all rows, including missing metadata categories."""
    f.line(start, top - step / 2, start, top + (len(items) - .5) * step, "rule")
    for i, (name, count) in enumerate(items):
        y = top + i * step
        f.text(left, y + 5, name, 16)
        f.rect(start, y - 5, (end - start) * count / limit, 10, "bar")
        f.text(right, y + 5, f"{count:,}", 16, "ink", "end", bold=True)


def build_ecosystem_svg(lang: str, stats: dict[str, Any]) -> str:
    zh = lang == "zh"
    meta, total, outside = stats["meta"], stats["total"], stats["non_gh"]
    title = "收录来源、编程语言与许可证" if zh else "Sources, languages and licenses"
    summary = (f"全库 {total:,} 条记录中，有 {outside:,} 条（{outside / total:.1%}）来自 GitHub 以外的平台。"
               if zh else f"{outside:,} of {total:,} entries ({outside / total:.1%}) come from platforms other than GitHub.")
    f = Figure(lang, 2, title, summary, stats["sync_date"], 796)
    f.panel(LEFT, 158, "A", "各平台收录量" if zh else "Entries by platform")
    f.text(LEFT, 198, "平台" if zh else "Platform", 15, "muted")
    f.text(543, 198, "条目数" if zh else "Count", 15, "muted", "end")
    f.text(624, 198, "全库占比" if zh else "Share", 15, "muted", "end")
    platforms = sorted(meta["platforms"], key=lambda p: (-p["count"], p["id"]))
    # Dot position represents log10(count). A zero stays in the numeric column, without a dot.
    positive = [p["count"] for p in platforms if p["count"]]
    low = math.floor(math.log10(min(positive)))
    high = max(low + 1, math.ceil(2 * math.log10(max(positive))) / 2)
    x0, x1, top, bottom = 258, 465, 217, 713
    step = (bottom - top) / len(platforms)
    for exp in range(low, int(high) + 1):
        x = x0 + (exp - low) / (high - low) * (x1 - x0)
        f.line(x, top, x, bottom, "rule")
        f.text(x, 198, f"{10**exp:,}", 14, "muted", "middle")
    for i, entry in enumerate(platforms):
        y = top + (i + .5) * step
        count = entry["count"]
        label = entry["name_" + lang]
        f.text(LEFT, y + 6, label, 16.5)
        f.line(x0 - 8, y, x1 + 5, y, "rule", 1, "2 4")
        if count:
            x = x0 + (math.log10(count) - low) / (high - low) * (x1 - x0)
            f.dot(x, y, 6)
        f.text(543, y + 6, f"{count:,}", 17, "ink", "end", bold=True)
        f.text(624, y + 6, f"{count / total:.1%}", 16, "muted", "end")

    f.line(651, 143, 651, 713, "rule")
    groups = [
        ("B", "语言标签前十位" if zh else "Top 10 language labels", "languages", 158),
        ("C", "许可证标签前十位" if zh else "Top 10 license labels", "licenses", 459),
    ]
    limit = max(1, max(item["count"] for _, _, k, _ in groups for item in meta[k]))
    for letter, header, key, y in groups:
        f.panel(678, y, letter, header)
        ranked = sorted(meta[key], key=lambda e: (-e["count"], e["name"]))[:10]
        labels = {"Other": "其他", "Unspecified": "未注明"} if zh else {}
        items = [(labels.get(e["name"], e["name"]), e["count"]) for e in ranked]
        rank_bars(f, items, 678, y + 35, 827, 993, RIGHT, 22, limit)
    f.line(678, 422, RIGHT, 422, "rule")
    f.line(LEFT, 733, RIGHT, 733, "rule")
    f.text(LEFT, 770, "A  点的位置表示条目数，横轴为以 10 为底的对数刻度。" if zh
           else "A   Dots show entry counts on a base-10 log scale.", 16, "muted")
    f.text(678, 770, "B、C  条形长度按相同的线性比例绘制。" if zh
           else "B, C   Bars share a linear scale from zero.", 16, "muted")
    return f.finish()


def plot_frame(f: Figure, x0, y0, w, h, xmax, ymax, xticks, yticks):
    """Draw axes and return the transform from model units to SVG coordinates."""
    def xy(x, y):
        return x0 + w * x / xmax, y0 - h * y / ymax

    for y, label in yticks:
        _, sy = xy(0, y)
        f.line(x0, sy, x0 + w, sy, "grid" if y else "axis")
        f.text(x0 - 11, sy + 5, label, 14.5, "muted", "end")
    for x, label in xticks:
        sx, _ = xy(x, 0)
        if x:
            f.line(sx, y0, sx, y0 + 5, "axis")
        else:
            f.line(sx, y0, sx, y0 - h, "axis")
        f.text(sx, y0 + 24, label, 14.5, "muted", "middle")
    return xy


def curve(f: Figure, xy, points, color="accent", dash=""):
    seq = "L".join("%.3f %.3f" % xy(x, y) for x, y in points)
    if seq:
        f.path("M" + seq, color, 3, dash)


def build_math_panels_svg(lang: str, stats: dict[str, Any]) -> str:
    zh = lang == "zh"
    n, top, gini = stats["github_count"], stats["top1_share"], stats["gini"]
    title = "星标分布、发现渠道与评分模型" if zh else "Discovery and ranking"
    summary = (f"在 {n:,} 个 GitHub 仓库中，星标数排名前 1% 的仓库占全部星标的 {top:.1f}%。"
               if zh else f"Among {n:,} GitHub repositories, the top 1% account for {top:.1f}% of all stars.")
    f = Figure(lang, 3, title, summary, stats["sync_date"], 798)
    f.panel(LEFT, 159, "A", "GitHub 星标的洛伦兹曲线" if zh else "GitHub star concentration")
    f.panel(576, 159, "B", "发现条目最多的八个渠道" if zh else "Eight largest discovery channels")
    f.line(550, 142, 550, 448, "rule")
    f.line(LEFT, 469, RIGHT, 469, "rule")
    f.line(550, 492, 550, 773, "rule")

    f.text(LEFT, 189, "星标累计占比" if zh else "Cumulative share of stars", 16, "muted")
    f.text(521, 189, f"Gini = {gini:.4f}", 16, "accent", "end", bold=True)
    ticks = [(i / 4, f"{i * 25}%") for i in range(5)]
    xy = plot_frame(f, 92, 386, 406, 174, 1, 1, ticks, ticks)
    f.line(*xy(0, 0), *xy(1, 1), "axis", 1.5, "6 5")
    f.text(123, 275, "均等分布" if zh else "Equal shares", 15, "muted")
    curve(f, xy, stats["lorenz_pts"])
    f.text(294, 443, "按星标从少到多排列的仓库累计占比" if zh
           else "Share of repositories, fewest stars first", 16, "muted", "middle")

    channels = sorted(stats["meta"]["channel_stats"].items(), key=lambda item: (-item[1], item[0]))[:8]
    names = {
        "topic": "GitHub 主题" if zh else "GitHub topics",
        "readme": "README 检索" if zh else "README search",
        "org": "组织与课题组" if zh else "Groups & labs",
        "biotools": "bio.tools", "huggingface": "Hugging Face", "zenodo": "Zenodo",
        "openalex": "OpenAlex", "conda": "Conda", "gitlab": "GitLab", "seed": "种子项目" if zh else "Seed projects",
    }
    labels = [(names.get(k, k), count) for k, count in channels]
    rank_bars(f, labels, 576, 194, 739, 976, RIGHT, 25, max(1, channels[0][1]))
    hits = stats["ch_multi"]
    f.text(576, 416, f"{hits:,} 条记录（{hits / stats['total']:.1%}）由多个渠道发现。" if zh
           else f"{hits:,} entries ({hits / stats['total']:.1%}) appear in multiple channels.", 16, "muted")
    f.text(576, 442, "各渠道分别计数，同一条记录可计入多行。" if zh else
           "An entry can count toward more than one row.", 16, "muted")

    f.panel(LEFT, 511, "C", "影响力得分" if zh else "Impact score")
    f.panel(576, 511, "D", "更新时效得分" if zh else "Recency score")
    # taxonomy.compute_quality_and_flags: isolate stars / likes by holding downloads at zero.
    f.line(LEFT, 540, 64, 540, "accent", 3)
    f.text(73, 545, "GitHub 星标" if zh else "GitHub stars", 15.5)
    f.line(220, 540, 252, 540, "bar", 3, "6 4")
    f.text(261, 545, "Hugging Face 点赞" if zh else "Hugging Face likes", 15.5)
    xy = plot_frame(f, 92, 708, 406, 137, 4, 45, [(i, i) for i in range(5)], [(i, i) for i in range(0, 46, 15)])
    for slope, color, dash in ((13.5, "accent", ""), (16, "bar", "7 5")):
        curve(f, xy, [(0, 0), (45 / slope, 45), (4, 45)], color, dash)
    f.text(294, 766, "log₁₀（星标数或点赞数 + 1），下载量设为 0" if zh else
           "log₁₀(stars or likes + 1), with zero downloads", 16, "muted", "middle")

    half = 365 * math.log(2)
    f.text(576, 545, "已知更新时间时，分值随时间指数衰减。" if zh else "Exponential decay for known update dates", 16, "muted")
    xy = plot_frame(f, 623, 708, 419, 137, 1095, 22, [(i, f"{i:,}") for i in (0, 365, 730, 1095)],
                    [(0, "0"), (11, "11"), (22, "22")])
    f.line(*xy(half, 0), *xy(half, 11), "axis", 1.5, "4 4")
    curve(f, xy, [(d, 22 * math.exp(-d / 365)) for d in range(0, 1096, 5)])
    f.dot(*xy(half, 11), 5.5)
    f.text(742, 622, f"{half:.0f} 天，11 分" if zh else f"{half:.0f} days, 11 points", 15, "accent", bold=True)
    f.text(832, 766, "距上次更新的天数" if zh else "Days since last update", 16, "muted", "middle")
    return f.finish()


def build_architecture_svg(lang: str, stats: dict[str, Any]) -> str:
    zh = lang == "zh"
    meta = stats["meta"]
    title = "从数据采集到图谱发布" if zh else "How the weekly catalog is built"
    summary = ("GitHub Actions 计划于每周一 03:00 UTC 更新目录。校验通过后，GitHub Pages 发布新版图谱。"
               if zh else "The Monday sync is scheduled for 03:00 UTC. GitHub Pages publishes the atlas after validation.")
    f = Figure(lang, 4, title, summary, stats["sync_date"], 580)
    f.panel(LEFT, 162, "A", "采集来源" if zh else "Sources")
    f.panel(381, 162, "B", "合并与分类" if zh else "Merge and classify")
    f.panel(381, 364, "C", "校验与构建" if zh else "Validate and build")
    f.panel(794, 162, "D", "发布文件" if zh else "Published files")

    sources = [
        ("代码托管平台" if zh else "Code hosts", "GitHub, GitLab, SourceForge"),
        ("软件包仓库" if zh else "Package registries", "CRAN, Conda, PyPI, Julia"),
        ("模型与科研存档" if zh else "Models and archives", "Hugging Face, Zenodo"),
        ("专业目录与论文" if zh else "Directories and papers", "bio.tools, NMRbox, OpenAlex"),
    ]
    total, columns = stats["total"], stats["columns"]
    files = [
        ("repos.json", f"{total:,} 条记录，{columns} 列" if zh else f"{total:,} entries, {columns} columns"),
        ("meta.json", "学科分类与各平台统计" if zh else "Taxonomy and platform totals"),
        ("desc_zh.json", f"{stats['desc_zh_count']:,} 条中文简介" if zh else f"{stats['desc_zh_count']:,} Chinese descriptions"),
        ("weekly_changelog.json", "新增条目、版本与趋势" if zh else "New entries, releases and trends"),
    ]
    for i, ((source, examples), (name, detail)) in enumerate(zip(sources, files)):
        y = 220 + i * 80
        f.text(LEFT, y, source, 18, bold=True)
        f.text(LEFT, y + 26, examples, 16, "muted")
        f.text(794, y, name, 17, font=FONT_MONO)
        f.text(794, y + 26, detail, 16, "muted")
        f.line(274, y - 5, 314, y - 5, "axis", 1.5)
        f.line(736, y - 5, 772, y - 5, "axis", 1.5)
        f.path(f"M764 {y-10}l8 5-8 5", "axis", 1.5)
    f.line(314, 215, 314, 455, "axis", 1.5)
    f.line(314, 245, 360, 245, "accent", 2)
    f.path("M351 239l9 6-9 6", "accent", 2)
    f.line(736, 215, 736, 455, "axis", 1.5)
    f.line(705, 425, 736, 425, "accent", 2)
    f.line(533, 296, 533, 331, "accent", 2)
    f.path("M527 322l6 9 6-9", "accent", 2)

    fields, subs = len(stats["domains"]), stats["sub_count"]
    stages = [
        (197, "merge_all_platforms.py", [
            "按仓库标识、DOI 和网址合并重复记录。" if zh else "Match repository IDs, DOIs and URLs.",
            f"按 {fields} 个学科和 {subs} 个子方向分类。" if zh else f"Use {fields} fields and {subs} subfields.",
            "计算质量得分，保留发现渠道。" if zh else "Score entries and record sources.",
        ]),
        (399, "verify_catalog.py", [
            "核对数据结构、总量和分类标签。" if zh else "Check schema, counts and labels.",
            "验证评分公式与基准样本。" if zh else "Test scoring rules and benchmarks.",
            "生成图表和文档，构建静态站点。" if zh else "Generate figures and build the site.",
        ]),
    ]
    for y, script, steps in stages:
        f.text(381, y, script, 16, "accent", font=FONT_MONO)
        for i, detail in enumerate(steps):
            f.text(381, y + 32 + 25 * i, detail, 16.5)
    f.line(LEFT, 517, RIGHT, 517, "rule")
    channels, platforms = len(meta["sources"]), len(meta["platforms"])
    f.text(LEFT, 554, f"{platforms} 个平台，{channels} 个发现渠道" if zh else
           f"{platforms} platforms, {channels} discovery channels", 16, "muted")
    f.text(RIGHT, 554, f"public/data/repos.json   {stats['repos_mib']:.2f} MiB", 15, "muted", "end", font=FONT_MONO)
    return f.finish()


# The stand-alone social card uses the brand artwork, independent of the statistical figures.
# ---------------------------------------------------------------------------

def build_social_preview_svg(stats: dict[str, Any], logo: str) -> str:
    """Set the site mark into a field of tiles like the atlas search mosaic."""
    meta = stats["meta"]
    platforms = sum(p["count"] > 0 for p in meta["platforms"])
    domains = len(meta["domains"])
    rows = [
        ["Mg", "Al", "Si", "P"],
        ["Ca", "", "", "Co"],
        ["Zn", "", "", "Kr"],
        ["Cd", "Sn", "Sb", "Te"],
    ]
    colors = ("#60bdff", "#42df99", "#c197ff", "#ff657c", "#ffd054")
    tiles = []
    for row, symbols in enumerate(rows):
        for col, symbol in enumerate(symbols):
            if not symbol:
                continue
            x, y = 686 + col * 140, 46 + row * 140
            color = colors[(col * 2 + row * 3 + 1) % len(colors)]
            opacity = 0.12 if col in (0, 3) and row in (0, 3) else 0.24
            tiles.append(
                f'    <g transform="translate({x} {y})" opacity="{opacity}">'
                f'<rect width="128" height="128" rx="28" fill="{color}"/>'
                f'<text x="64" y="80" text-anchor="middle" fill="#fff" font-size="44" font-weight="600">{symbol}</text></g>'
            )
    # Embed the mark so the preview also renders in viewers that block external files.
    mark = logo.strip().replace("<svg ", '<svg x="826" y="186" width="268" height="268" ', 1)
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" role="img" aria-label="OpenChemIndex">',
        '  <title>OpenChemIndex · Open-source chemistry software</title>',
        '  <rect width="1280" height="640" fill="#0b0c10"/>',
        f'  <g font-family="{FONT_SANS}">',
        *tiles,
        mark,
        f'    <text x="70" y="157" fill="#64dfac" font-size="22" font-family="{FONT_MONO}">UPDATED WEEKLY  /  EN + ZH</text>',
        '    <text x="64" y="278" fill="#f8f9fc" font-size="82" letter-spacing="-2.6" font-weight="300">Open<tspan font-weight="700">ChemIndex</tspan></text>',
        '    <text x="70" y="359" fill="#d8dae3" font-size="33">Search open-source chemistry tools</text>',
        '    <text x="70" y="404" fill="#d8dae3" font-size="33">from GitHub, Zenodo, CRAN and more.</text>',
        f'    <text x="70" y="499" fill="#abb2c4" font-size="21" font-family="{FONT_MONO}">{stats["total"]:,} entries · {platforms} platforms · {domains} fields</text>',
        f'    <text x="70" y="540" fill="#abb2c4" font-size="17" font-family="{FONT_MONO}">felixjiashengfu.github.io/open-chem-index/ · {stats["sync_date"]}</text>',
        '  </g>',
        '</svg>',
        '',
    ])


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    stats = load_live_stats()
    logo = (ROOT / "public" / "favicon.svg").read_text(encoding="utf-8")
    outputs = {
        "logo.svg": logo,
        "hero-preview.svg": build_hero_svg("en", stats),
        "hero-preview.zh.svg": build_hero_svg("zh", stats),
        "ecosystem-panorama.svg": build_ecosystem_svg("en", stats),
        "ecosystem-panorama.zh.svg": build_ecosystem_svg("zh", stats),
        "analytics-math-panels.svg": build_math_panels_svg("en", stats),
        "analytics-math-panels.zh.svg": build_math_panels_svg("zh", stats),
        "architecture-pipeline.svg": build_architecture_svg("en", stats),
        "architecture-pipeline.zh.svg": build_architecture_svg("zh", stats),
        "social-preview.svg": build_social_preview_svg(stats, logo),
    }
    for fname, content in outputs.items():
        ET.fromstring(content)  # strict XML parse check
        (ASSETS / fname).write_text(content, encoding="utf-8")
        print(f"Generated docs/assets/{fname} ({len(content):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
