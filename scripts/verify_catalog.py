"""
Verification gate for OpenChemIndex v2.0 Multi-Platform Catalog Data.
Ensures:
  - Scale >= 25,000 verified entries (one card per tool) & repos.json < 15 MB
  - Valid v2 schema (21 fields, 13 platforms with >= 10 populated, 27 sources, 14 domains)
  - All 24 GitHub benchmark repos (incl. nmrtist/plotium & rohankishore/Plotium)
  - Non-GitHub platform benchmarks (GitLab ase, CRAN ChemoSpec, Bioconductor xcms,
    Multiwfn, SourceForge Jmol, Zenodo >= 300, Hugging Face >= 100, bio.tools >= 200, AiiDA >= 40)
  - Zero forbidden false-positive traps & consistent v2 flags/URLs
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

TOP_SHARD_ROWS = 200
MAX_TOP_RAW_KB = 150.0
MAX_TOP_GZIP_KB = 50.0

ROOT_DIR = Path(__file__).resolve().parents[1]
PUBLIC_DATA = ROOT_DIR / "public" / "data"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_consolidate import load_aliases, noise_reason, npm_claim_is_unrelated  # noqa: E402
from normalizers import normalize_homepage, sanitize_install_cmd  # noqa: E402
from taxonomy import PLATFORMS, PLATFORM_INDEX, SOURCES, SOURCE_BIT  # noqa: E402

REQUIRED_BENCHMARKS = [
    "nmrtist/plotium",
    "rohankishore/Plotium",
    "rdkit/rdkit",
    "openbabel/openbabel",
    "pyscf/pyscf",
    "psi4/psi4",
    "lammps/lammps",
    "openmm/openmm",
    "MDAnalysis/mdanalysis",
    "materialsproject/pymatgen",
    "OpenMS/OpenMS",
    "matchms/matchms",
    "spectrochempy/spectrochempy",
    "ECSHackWeek/impedance.py",
    "pybamm-team/PyBaMM",
    "Cantera/cantera",
    "CalebBell/thermo",
    "Opentrons/opentrons",
    "epam/ketcher",
    "molstar/molstar",
    "chemprop/chemprop",
    "deepchem/deepchem",
    "ACEsuit/mace",
    "lmmentel/awesome-python-chemistry",
]

FORBIDDEN_TRAPS = [
    "home-assistant/frontend",
    "electron/electron",
    "pallets/flask",
    "crystal-lang/crystal",
    "ansible/molecule",
    "seleniumhq/selenium",
    "sindresorhus/awesome",
    "vinta/awesome-python",
    "ollama/ollama",
    "langchain-ai/langchain",
    "karpathy/autoresearch",
    "karpathy/nn-zero-to-hero",
    "gorhill/uBlock",
    "facebookresearch/detectron2",
    "bytedance/xgplayer",
    "OrcaSlicer/OrcaSlicer",
    "pymupdf/PyMuPDF",
    "moleculerjs/moleculer",
    "WebODM/OpenSplat",
    "cashapp/molecule",
    "dockpanelsuite/dockpanelsuite",
    "Dirkster99/AvalonDock",
]


def main() -> int:
    meta_path = PUBLIC_DATA / "meta.json"
    repos_path = PUBLIC_DATA / "repos.json"
    repos_top_path = PUBLIC_DATA / "repos_top.json"
    changelog_path = PUBLIC_DATA / "weekly_changelog.json"

    for p in (meta_path, repos_path, repos_top_path, changelog_path):
        if not p.exists():
            print(f"FAIL: Missing required output file {p}")
            return 1

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    repos_data = json.loads(repos_path.read_text(encoding="utf-8"))
    rows = repos_data.get("rows") or []
    fields = repos_data.get("fields") or []

    # 1. Schema version & tuple width
    if meta.get("v") != 2 or repos_data.get("v") != 2:
        print(f"FAIL: Expected v2 schema, got meta.v={meta.get('v')}, repos.v={repos_data.get('v')}")
        return 1

    if len(fields) != 21:
        print(f"FAIL: Expected 21 fields in v2 repos.json, got {len(fields)}")
        return 1

    if meta.get("sources") != SOURCES:
        print(f"FAIL: meta.sources mismatch (expected {len(SOURCES)} canonical v2 sources)")
        return 1

    platforms_meta = meta.get("platforms") or []
    if [p.get("id") for p in platforms_meta] != [p["id"] for p in PLATFORMS]:
        print("FAIL: meta.platforms does not match canonical 13-platform v2 contract")
        return 1

    # 2. Scale & file size
    total = len(rows)
    print(f"Total verified entries: {total}")
    if total < 25000:
        print(f"FAIL: Expected >= 25,000 verified entries in v2 catalog, got {total}")
        return 1

    if meta.get("total_repos") != total:
        print(f"FAIL: meta.total_repos ({meta.get('total_repos')}) != len(rows) ({total})")
        return 1

    size_mb = repos_path.stat().st_size / (1024 * 1024)
    print(f"repos.json size: {size_mb:.2f} MB")
    if size_mb > 15.0:
        print(f"FAIL: repos.json too large ({size_mb:.2f} MB > 15 MB)")
        return 1

    # 2a. Validate frequency-sorted topicsVocab dictionary & column 13 index bounds
    topics_vocab = repos_data.get("topicsVocab")
    if not isinstance(topics_vocab, list) or len(topics_vocab) == 0 or not all(isinstance(t, str) for t in topics_vocab):
        print("FAIL: repos.json must include a non-empty string list topicsVocab")
        return 1
    if len(set(topics_vocab)) != len(topics_vocab):
        print("FAIL: repos.json topicsVocab contains duplicate entries")
        return 1
    vocab_len = len(topics_vocab)
    for idx, r in enumerate(rows):
        row_topics = r[13] if len(r) > 13 else None
        if not isinstance(row_topics, list):
            print(f"FAIL: Row {idx} ({r[0]}) column 13 topics is not a list")
            return 1
        for ti in row_topics:
            if not isinstance(ti, int) or isinstance(ti, bool) or ti < 0 or ti >= vocab_len:
                print(f"FAIL: Row {idx} ({r[0]}) has invalid topicsVocab index: {ti!r} (vocab len={vocab_len})")
                return 1
    print(f"topicsVocab terms: {vocab_len:,} (all column 13 indices validated)")

    # 2b. Progressive Stage 1 shard (repos_top.json)
    top_raw_bytes = repos_top_path.read_bytes()
    top_raw_kb = len(top_raw_bytes) / 1024
    top_gz_kb = len(gzip.compress(top_raw_bytes, compresslevel=6, mtime=0)) / 1024
    print(f"repos_top.json size: {top_raw_kb:.2f} KiB raw, {top_gz_kb:.2f} KiB gzip")
    if top_raw_kb > MAX_TOP_RAW_KB or top_gz_kb > MAX_TOP_GZIP_KB:
        print(
            f"FAIL: repos_top.json too large ({top_raw_kb:.2f} KiB raw / {top_gz_kb:.2f} KiB gzip; "
            f"limits {MAX_TOP_RAW_KB:.0f} / {MAX_TOP_GZIP_KB:.0f} KiB)"
        )
        return 1
    top_data = json.loads(top_raw_bytes.decode("utf-8"))
    if "topicsVocab" in top_data:
        print("FAIL: repos_top.json must stay self-contained without topicsVocab")
        return 1
    top_rows = top_data.get("rows") or []
    top_fields = top_data.get("fields") or []
    desc_path = PUBLIC_DATA / "desc_zh.json"
    translations = json.loads(desc_path.read_text(encoding="utf-8")) if desc_path.exists() else {}
    names = [str(row[0]).lower() for row in top_rows]
    expected_zh = {key: translations[key] for key in names if key in translations}
    if top_data.get("generated_at") != meta.get("generated_at") or top_data.get("descZhMap") != expected_zh:
        print("FAIL: repos_top.json contains outdated metadata or translations")
        return 1
    if top_data.get("v") != 2 or top_fields != fields:
        print(f"FAIL: repos_top.json schema mismatch (v={top_data.get('v')}, fields={len(top_fields)})")
        return 1
    expected_top_rows = []
    for r in rows:
        if (int(r[8]) & 1) == 0:
            decoded_row = list(r)
            decoded_row[13] = [topics_vocab[ti] for ti in r[13]]
            expected_top_rows.append(decoded_row)
            if len(expected_top_rows) >= TOP_SHARD_ROWS:
                break
    if len(top_rows) != TOP_SHARD_ROWS:
        print(f"FAIL: Expected {TOP_SHARD_ROWS} non-archived rows in repos_top.json, got {len(top_rows)}")
        return 1
    if any((int(r[8]) & 1) != 0 for r in top_rows):
        print("FAIL: repos_top.json contains archived rows")
        return 1
    if top_rows != expected_top_rows:
        print("FAIL: repos_top.json rows do not match the top non-archived prefix of repos.json")
        return 1

    # 3. Platforms coverage (>= 10 populated)
    populated_platforms = [p for p in platforms_meta if int(p.get("count") or 0) > 0]
    plat_counts = {p["id"]: int(p.get("count") or 0) for p in platforms_meta}
    print(f"Populated platforms: {len(populated_platforms)}/13")
    for p in platforms_meta:
        print(f"  Platform {p['id']:<16} -> {p['count']:>6}")
    if len(populated_platforms) < 10:
        print(f"FAIL: Expected >= 10 populated platforms, got {len(populated_platforms)}")
        return 1

    # 4. 14 Domains coverage
    domains = meta.get("domains") or []
    if len(domains) != 14:
        print(f"FAIL: Expected 14 domains, got {len(domains)}")
        return 1

    for d in domains:
        if d["count"] < 30:
            print(f"FAIL: Domain {d['id']} has too few entries ({d['count']})")
            return 1
        print(f"  Domain {d['id']:<28} -> {d['count']:>6}")

    # 5. Row integrity checks across ALL rows
    expected_len = len(fields)
    for i, r in enumerate(rows):
        if len(r) != expected_len:
            print(f"FAIL: Row width mismatch at index {i} ({r[0]}): {len(r)} != {expected_len}")
            return 1
        pidx = r[18]
        if not isinstance(pidx, int) or pidx < 0 or pidx >= len(PLATFORMS):
            print(f"FAIL: Invalid platformIdx {pidx} on {r[0]}")
            return 1
        is_non_gh_flag = bool(int(r[8]) & 32)
        if (pidx != 0) != is_non_gh_flag:
            print(f"FAIL: isNonGithub flag mismatch on {r[0]} (platformIdx={pidx}, flags={r[8]})")
            return 1
        if pidx != 0 and not str(r[19] or "").startswith("http"):
            print(f"FAIL: Missing canonical URL for non-GitHub row {r[0]} (url={r[19]!r})")
            return 1

    # 6. GitHub 24 benchmarks
    indexed_names = {r[0].lower(): r for r in rows}
    missing = [b for b in REQUIRED_BENCHMARKS if b.lower() not in indexed_names]
    if missing:
        print(f"FAIL: Missing GitHub benchmark repos: {missing}")
        return 1

    # 7. Non-GitHub platform benchmarks & volume thresholds
    gitlab_idx = PLATFORM_INDEX["gitlab"]
    cran_bioc_idx = PLATFORM_INDEX["cran-bioc"]
    sf_idx = PLATFORM_INDEX["sourceforge"]
    zenodo_idx = PLATFORM_INDEX["zenodo"]
    hf_idx = PLATFORM_INDEX["huggingface"]
    biotools_idx = PLATFORM_INDEX["biotools-rsd"]

    has_gitlab_ase = any(
        r[18] == gitlab_idx and ("ase/ase" in r[0].lower() or "gitlab.com/ase/ase" in str(r[19]).lower())
        for r in rows
    )
    has_cran_chemospec = any(
        "chemospec" in r[0].lower() and (r[18] == cran_bioc_idx or bool(int(r[12]) & SOURCE_BIT["cran"]))
        for r in rows
    )
    has_bioc_xcms = any(
        "xcms" in r[0].lower() and (r[18] == cran_bioc_idx or bool(int(r[12]) & SOURCE_BIT["bioconductor"]))
        for r in rows
    )
    has_multiwfn = any(
        "multiwfn" in r[0].lower() and r[18] != 0
        for r in rows
    )
    has_sf_jmol = any(
        r[18] == sf_idx and ("jmol" in r[0].lower() or "sourceforge.net/projects/jmol" in str(r[19]).lower())
        for r in rows
    )

    non_gh_checks = [
        ("ase on GitLab", has_gitlab_ase),
        ("ChemoSpec on CRAN", has_cran_chemospec),
        ("xcms on Bioconductor", has_bioc_xcms),
        ("Multiwfn (non-GitHub)", has_multiwfn),
        ("Jmol on SourceForge", has_sf_jmol),
    ]
    failed_benchmarks = [label for label, ok in non_gh_checks if not ok]
    if failed_benchmarks:
        print(f"FAIL: Missing non-GitHub benchmarks: {failed_benchmarks}")
        return 1

    channel_stats = meta.get("channel_stats") or {}
    zenodo_count = max(plat_counts.get("zenodo", 0), int(channel_stats.get("zenodo", 0)))
    hf_count = plat_counts.get("huggingface", 0)
    biotools_count = max(plat_counts.get("biotools-rsd", 0), int(channel_stats.get("biotools", 0)))
    aiida_count = int(channel_stats.get("aiida", 0))

    print(
        f"Non-GitHub benchmarks: GitLab(ase)=OK, CRAN(ChemoSpec)=OK, Bioc(xcms)=OK, "
        f"Multiwfn=OK, SF(Jmol)=OK | Zenodo={zenodo_count}, HF={hf_count}, "
        f"bio.tools={biotools_count}, AiiDA={aiida_count}"
    )

    if zenodo_count < 300:
        print(f"FAIL: Expected Zenodo >= 300, got {zenodo_count}")
        return 1
    if hf_count < 100:
        print(f"FAIL: Expected Hugging Face >= 100, got {hf_count}")
        return 1
    if biotools_count < 200:
        print(f"FAIL: Expected bio.tools >= 200, got {biotools_count}")
        return 1
    if aiida_count < 40:
        print(f"FAIL: Expected AiiDA >= 40, got {aiida_count}")
        return 1

    # Expanded platform breadth gates
    julia_matlab_count = plat_counts.get("julia-matlab", 0)
    # Registry listings of a tool that has its own repository are folded into that tool's card
    # (scripts/catalog_consolidate.py), so coverage is counted by provenance bit, not by card.
    conda_pypi_count = int(channel_stats.get("conda", 0))
    academic_web_count = int(channel_stats.get("academic", 0))
    journals_count = plat_counts.get("journals", 0)
    if julia_matlab_count < 80:
        print(f"FAIL: Expected julia-matlab >= 80, got {julia_matlab_count}")
        return 1
    if conda_pypi_count < 350:
        print(f"FAIL: Expected conda-pypi >= 350, got {conda_pypi_count}")
        return 1
    if academic_web_count < 100:
        print(f"FAIL: Expected academic-web >= 100, got {academic_web_count}")
        return 1
    # Papers about tools already in the catalog are folded into those tools (scripts/journal_consolidate.py),
    # so the standalone journal count is lower than the raw OpenAlex paper count.
    if journals_count < 450:
        print(f"FAIL: Expected journals >= 450, got {journals_count}")
        return 1

    # 7b. One card per tool: folded listings, aliases and homonym guards
    packages_path = PUBLIC_DATA / "packages.json"
    if not packages_path.exists():
        print("FAIL: Missing public/data/packages.json")
        return 1
    packages = json.loads(packages_path.read_text(encoding="utf-8")).get("packages") or {}
    orphans = [k for k in packages if k not in indexed_names]
    bad_entries = [k for k, v in packages.items() if any(len(e) != 4 or not str(e[2]).startswith("http") for e in v)]
    if orphans or bad_entries:
        print(f"FAIL: packages.json orphans={orphans[:5]} malformed={bad_entries[:5]}")
        return 1
    aliases = load_aliases()
    dangling = [t for t in aliases.values() if t not in indexed_names]
    unfolded = [a for a in aliases if a in indexed_names]
    if dangling or unfolded:
        print(f"FAIL: tool_aliases.json targets missing={dangling[:5]}, listings still separate={unfolded[:5]}")
        return 1
    platform_ids = [p["id"] for p in platforms_meta]
    noisy = []
    for r in rows:
        why = noise_reason(
            {"full_name": r[0], "desc": r[1], "stars": r[2], "forks": r[3], "created_date": r[7], "src_mask": r[12],
             "topics": [topics_vocab[ti] for ti in r[13]], "platform": platform_ids[int(r[18])]}
        )
        if why:
            noisy.append((r[0], why))
    if noisy:
        print(f"FAIL: {len(noisy)} non-chemistry or unsafe records: {noisy[:5]}")
        return 1
    no_subfield = sum(1 for r in rows if not r[11])
    print(f"Tool cards with folded listings={len(packages)}, aliases={len(aliases)}, records without a subfield={no_subfield}")

    unrelated_npm = [f"{r[0]}: {r[20]}" for r in rows if npm_claim_is_unrelated(str(r[0]), str(r[20] or ""))]
    if unrelated_npm:
        print(f"FAIL: npm packages that only claim a repository are shown as its install command: {unrelated_npm[:5]}")
        sys.exit(1)

    # 7c. Task guides (data/guides.json). A weekly crawl may drop or rename a tool, which must not stop
    # the sync: the site skips missing tools, and the unit tests ask for a fix on the next pull request.
    guides_path = ROOT_DIR / "data" / "guides.json"
    if guides_path.exists():
        guide_tools = [s["tool"] for g in json.loads(guides_path.read_text(encoding="utf-8"))["guides"] for s in g["steps"]]
        absent = [tool for tool in guide_tools if tool.lower() not in indexed_names]
        if len(absent) > max(3, len(guide_tools) // 20):
            print(f"FAIL: {len(absent)}/{len(guide_tools)} guide tools are missing from the catalog: {absent[:8]}")
            sys.exit(1)
        if absent:
            print(f"WARN: guide tools missing from this snapshot (shown as unavailable): {absent}")
        print(f"Task guides: {len(guide_tools) - len(absent)}/{len(guide_tools)} tool references resolve")
    if no_subfield > total * 0.10:
        print("FAIL: more than 10% of records have no subfield")
        return 1

    # 8. Zero forbidden traps (exact or platform-prefixed)
    trap_set = {t.lower() for t in FORBIDDEN_TRAPS}
    traps_present = []
    for r in rows:
        ln = r[0].lower()
        unprefixed = ln.split(":", 1)[1] if ":" in ln else ln
        if ln in trap_set or unprefixed in trap_set:
            traps_present.append(r[0])
    if traps_present:
        print(f"FAIL: Trap repos leaked into catalog: {traps_present}")
        return 1

    # 9. Metadata hygiene gates (homepages, canonical licenses/languages, curated Chinese desc_zh)
    bad_homepages = [r[0] for r in rows if r[14] and not normalize_homepage(r[14])]
    if bad_homepages:
        print(f"FAIL: Found {len(bad_homepages)} malformed homepages: {bad_homepages[:10]}")
        return 1
    bad_install_cmds = [
        (r[0], r[20])
        for r in rows
        if len(r) > 20 and r[20] and sanitize_install_cmd(str(r[20])) != str(r[20])
    ]
    if bad_install_cmds:
        print(f"FAIL: Found {len(bad_install_cmds)} unsafe installCmd value(s): {bad_install_cmds[:10]}")
        return 1

    lic_names = [str(x.get("name") or "") for x in (meta.get("licenses") or []) if x.get("name")]
    if len(lic_names) != len({n.lower() for n in lic_names}):
        print(f"FAIL: Case-duplicate licenses in meta.json: {lic_names}")
        return 1

    truncated_bad = {
        n
        for n in lic_names
        if n not in {"Unspecified", "Other", "Custom", "NIST"}
        and (
            n.endswith((",", "-", " OR", " AND", " with"))
            or n in {"Apache", "AGPL", "CC-BY"}
            or "copyright (c)" in n.lower()
            or (len(n) >= 40 and " " in n)
        )
    }
    if truncated_bad:
        print(f"FAIL: Non-canonical or truncated license names detected: {sorted(truncated_bad)}")
        return 1

    lang_names = [str(x.get("name") or "") for x in (meta.get("languages") or []) if x.get("name")]
    if len(lang_names) != len({n.lower() for n in lang_names}) or "FORTRAN" in lang_names:
        print(f"FAIL: Case-duplicate or non-canonical language names: {lang_names[:20]}")
        return 1

    desc_zh_path = PUBLIC_DATA / "desc_zh.json"
    if desc_zh_path.exists():
        desc_zh = json.loads(desc_zh_path.read_text(encoding="utf-8"))
        if len(desc_zh) < 700:
            print(f"FAIL: Expected curated desc_zh >= 700, got {len(desc_zh)}")
            return 1

    print("PASS: OpenChemIndex v2.0 multi-platform catalog verified successfully!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
