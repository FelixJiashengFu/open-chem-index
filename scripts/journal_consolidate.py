"""
Consolidate peer-reviewed journal records (platform="journals") into the tools they describe.

The OpenAlex journal connector emits one record per *paper*. Without this pass the catalog
listed the same program several times (GROMACS appeared as five separate papers), showed
method papers and reviews that are not software at all, and kept paper titles with PDF
artefacts such as "P ACKMOL" or U+2010 hyphens.

Rules (applied after every merge, weekly or full):
  1. Title clean-up: Unicode hyphens/minus -> "-", re-join small-caps splits ("P ACKMOL").
  2. Non-software filter: a paper whose title has no "Tool: ..." prefix and reads as a review,
     comparison, benchmark, tutorial or perspective is dropped.
  3. Fold into an existing tool: if the title starts with "Name:" / "Name 2.0:" and a
     non-journal record in the catalog is clearly the same tool, the paper's source bits and
     peer-reviewed flag move onto that tool record and the paper record is removed.
  4. Collapse duplicates: several papers about the same tool with no other record become one
     record (the most-cited paper), carrying every paper's source bits.
"""

from __future__ import annotations

import re
from typing import Any

PEER_REVIEWED_FLAG = 8

_HYPHENS = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2212": "-", "\u00ad": ""})

# "P ACKMOL" -> "PACKMOL", "C HARMM" -> "CHARMM" (small-caps first letter split by PDF extraction)
_SMALLCAPS_RE = re.compile(r"\b([A-Z]) ([A-Z]{2,})\b")

# Tool-name prefix such as "GROMACS:", "GROMACS 4:", "MOLE 2.0:", "Open Babel:", "CHARMM-GUI:",
# "PTRAJ and CPPTRAJ:", "ZINC - A Free Database ..."
_TOOL_PREFIX_RE = re.compile(
    r"^(?:The\s+)?"
    r"(?P<name>[A-Za-z0-9][\w+.\-]*(?:\s(?:and\s)?[A-Z0-9][\w+.\-]*){0,2}?)"
    r"(?:\s+v?\d+(?:\.\d+)*)?"
    r"\s*(?::|\s[-\u2014\u2013]\s)\s*\S"
)

# Words that make a leading phrase a sentence fragment rather than a tool name.
_NOT_TOOL_WORDS = {
    "a", "an", "the", "on", "in", "of", "for", "towards", "toward", "beyond", "review", "editorial",
    "correction", "erratum", "deep-learning", "machine", "molecular", "chemical", "quantum", "how",
    "why", "what", "can", "could", "is", "are", "does", "do", "perspective", "tutorial", "commentary",
}

_NON_SOFTWARE_TITLE_RE = re.compile(
    r"(?:^|\b)("
    r"a\s+review|review\s+of|reviews?\b|a\s+survey|survey\s+of|comparison\s+of|comparing\b|comparative\b|"
    r"benchmark(?:ing)?\s+of|how\s+well|could\s+\w+\s+\w+\s+learn|beyond\s+the\s+hype|perspective|tutorial|"
    r"practical\s+guide|lessons\s+learned|on-line\s+monitoring|validation\s+of\s+the|"
    r"^calculation\s+of\s+the|^microscopic\s+(?:models|and\s+semimicroscopic)"
    r")",
    re.I,
)


def clean_paper_title(title: str) -> str:
    t = (title or "").translate(_HYPHENS)
    t = _SMALLCAPS_RE.sub(lambda m: m.group(1) + m.group(2), t)
    return re.sub(r"\s{2,}", " ", t).strip()


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def extract_tool_name(title: str) -> str:
    """Return the tool name a paper title announces ("GROMACS 4: ..." -> "GROMACS"), else ""."""
    t = clean_paper_title(title)
    m = _TOOL_PREFIX_RE.match(t)
    if not m:
        return ""
    name = m.group("name").strip()
    first = name.split()[0].lower()
    if first in _NOT_TOOL_WORDS:
        return ""
    if " and " in name:  # "PTRAJ and CPPTRAJ" -> the later, current tool
        name = name.split(" and ")[-1].strip()
    if len(_key(name)) < 3:
        return ""
    return name


def _paper_title(full_name: str) -> str:
    return full_name.split("/", 1)[1] if "/" in full_name else full_name


def _tool_keys(rec: dict[str, Any]) -> list[str]:
    """Lookup keys under which a non-journal record can be matched by a paper's tool name."""
    fn = str(rec.get("full_name") or "")
    plat = rec.get("platform") or "github"
    keys: list[str] = []
    if plat == "github":
        owner, _, repo = fn.partition("/")
        keys.append(_key(repo))
        if _key(owner) == _key(repo):
            keys.append(_key(owner))
    else:
        tail = fn.split("/")[-1]
        tail = tail.split(":")[-1]
        keys.append(_key(tail))
    return [k for k in keys if k]


def _is_strong_target(rec: dict[str, Any], key: str) -> bool:
    """A tool record that is safe to fold a paper into (avoid random forks named like the tool)."""
    if (rec.get("platform") or "github") != "github":
        return True
    owner, _, repo = str(rec.get("full_name") or "").partition("/")
    if _key(owner) == key or (_key(repo) == key and int(rec.get("stars") or 0) >= 25):
        return True
    return False


_STOP = {
    "using", "based", "large", "scale", "program", "programs", "software", "package", "library", "python",
    "source", "toolkit", "analysis", "tools", "calculation", "calculations", "improved", "efficient",
    "general", "approach", "method", "methods", "their", "towards", "through", "about", "which", "these",
    "framework", "platform", "version", "advanced", "comprehensive", "integrated", "flexible", "free",
}


def _content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{5,}", (text or "").lower()) if w not in _STOP}


def _same_tool(paper: dict[str, Any], target: dict[str, Any], key: str) -> bool:
    """Owner == tool name or a long distinctive name is decisive; otherwise the paper and the tool must share a content word."""
    if (target.get("platform") or "github") == "github":
        owner = str(target.get("full_name") or "").partition("/")[0]
        if _key(owner) == key:
            return True
    if len(key) >= 8:  # long names ("mofchecker", "smartreact") are distinctive enough on their own
        return True
    paper_words = _content_words(f"{_paper_title(str(paper.get('full_name') or ''))} {paper.get('desc') or ''}")
    target_words = _content_words(f"{target.get('desc') or ''} {' '.join(target.get('topics') or [])}")
    paper_words.discard(key)
    return bool(paper_words & target_words)


def consolidate_journal_records(
    records: list[dict[str, Any]],
    source_bit: dict[str, int] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Return (records_after, stats). Records are dicts in merge_all_platforms' internal format."""
    stats = {"titles_cleaned": 0, "dropped_non_software": 0, "folded_into_tool": 0, "collapsed_duplicates": 0}

    # Index candidate tool records (non-journal), keeping the strongest per key.
    index: dict[str, dict[str, Any]] = {}
    for rec in records:
        if rec.get("platform") == "journals":
            continue
        for k in _tool_keys(rec):
            if not _is_strong_target(rec, k):
                continue
            cur = index.get(k)
            if cur is None or int(rec.get("stars") or 0) > int(cur.get("stars") or 0):
                index[k] = rec

    kept: list[dict[str, Any]] = []
    paper_groups: dict[str, list[dict[str, Any]]] = {}

    for rec in records:
        if rec.get("platform") != "journals":
            kept.append(rec)
            continue

        fn = str(rec.get("full_name") or "")
        prefix, sep, title = fn.partition("/")
        new_title = clean_paper_title(title if sep else fn)
        new_fn = f"{prefix}/{new_title}" if sep else new_title
        if new_fn != fn:
            rec["full_name"] = new_fn
            stats["titles_cleaned"] += 1
        if rec.get("desc"):
            rec["desc"] = clean_paper_title(str(rec["desc"]))

        tool = extract_tool_name(_paper_title(rec["full_name"]))
        if not tool:
            if _NON_SOFTWARE_TITLE_RE.search(_paper_title(rec["full_name"])):
                stats["dropped_non_software"] += 1
                continue
            kept.append(rec)
            continue

        k = _key(tool)
        target = index.get(k)
        if target is not None and _same_tool(rec, target, k):
            target["src_mask"] = int(target.get("src_mask") or 0) | int(rec.get("src_mask") or 0)
            target["flags"] = int(target.get("flags") or 0) | PEER_REVIEWED_FLAG
            if not target.get("homepage") and rec.get("url"):
                target["homepage"] = rec["url"]
            stats["folded_into_tool"] += 1
            continue
        paper_groups.setdefault(k, []).append(rec)

    for k, group in paper_groups.items():
        group.sort(key=lambda r: (-int(r.get("stars") or 0), str(r.get("full_name") or "").lower()))
        head = group[0]
        for other in group[1:]:
            head["src_mask"] = int(head.get("src_mask") or 0) | int(other.get("src_mask") or 0)
            stats["collapsed_duplicates"] += 1
        kept.append(head)

    return kept, stats
