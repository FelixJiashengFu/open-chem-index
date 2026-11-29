"""
Verification gate for OpenChemIndex catalog data.
Ensures scale, 14-domain coverage, benchmark inclusion (including nmrtist/plotium
and rohankishore/Plotium), zero trap false positives, and valid JSON schema.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
PUBLIC_DATA = ROOT_DIR / "public" / "data"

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
]


def main() -> int:
    meta_path = PUBLIC_DATA / "meta.json"
    repos_path = PUBLIC_DATA / "repos.json"
    changelog_path = PUBLIC_DATA / "weekly_changelog.json"

    for p in (meta_path, repos_path, changelog_path):
        if not p.exists():
            print(f"FAIL: Missing required output file {p}")
            return 1

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    repos_data = json.loads(repos_path.read_text(encoding="utf-8"))
    rows = repos_data.get("rows") or []

    total = len(rows)
    print(f"Total verified repos: {total}")
    if total < 8000:
        print(f"FAIL: Expected >= 8000 verified repos, got {total}")
        return 1

    size_mb = repos_path.stat().st_size / (1024 * 1024)
    print(f"repos.json size: {size_mb:.2f} MB")
    if size_mb > 15.0:
        print(f"FAIL: repos.json too large ({size_mb:.2f} MB > 15 MB)")
        return 1

    domains = meta.get("domains") or []
    if len(domains) != 14:
        print(f"FAIL: Expected 14 domains, got {len(domains)}")
        return 1

    for d in domains:
        if d["count"] < 30:
            print(f"FAIL: Domain {d['id']} has too few repos ({d['count']})")
            return 1
        print(f"  Domain {d['id']:<28} -> {d['count']:>5}")

    indexed_names = {r[0].lower(): r for r in rows}

    missing = [b for b in REQUIRED_BENCHMARKS if b.lower() not in indexed_names]
    if missing:
        print(f"FAIL: Missing benchmark repos: {missing}")
        return 1

    traps_present = [t for t in FORBIDDEN_TRAPS if t.lower() in indexed_names]
    if traps_present:
        print(f"FAIL: Trap repos leaked into catalog: {traps_present}")
        return 1

    # Validate row tuple width
    expected_len = len(repos_data["fields"])
    bad_rows = [r[0] for r in rows[:200] if len(r) != expected_len]
    if bad_rows:
        print(f"FAIL: Row width mismatch on {bad_rows[:5]}")
        return 1

    print("PASS: OpenChemIndex catalog verified successfully!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
