import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from journal_consolidate import (  # noqa: E402
    clean_paper_title,
    consolidate_journal_records,
    extract_tool_name,
)


def paper(name, stars=10, src=1 << 25, desc=""):
    return {"full_name": name, "platform": "journals", "stars": stars, "src_mask": src, "flags": 8 | 32,
            "desc": desc, "url": "https://doi.org/10.1/x", "topics": []}


def tool(name, platform="github", stars=100, desc="", topics=None):
    return {"full_name": name, "platform": platform, "stars": stars, "src_mask": 1, "flags": 0,
            "desc": desc, "homepage": "", "url": "", "topics": topics or []}


class TestJournalConsolidate(unittest.TestCase):
    def test_clean_title(self):
        self.assertEqual(clean_paper_title("P ACKMOL: A package"), "PACKMOL: A package")
        self.assertEqual(clean_paper_title("CHARMM\u2010GUI: web"), "CHARMM-GUI: web")

    def test_extract_tool_name(self):
        self.assertEqual(extract_tool_name("GROMACS 4: Algorithms for efficient MD"), "GROMACS")
        self.assertEqual(extract_tool_name("MOLE 2.0: advanced approach"), "MOLE")
        self.assertEqual(extract_tool_name("Open Babel: An open chemical toolbox"), "Open Babel")
        self.assertEqual(extract_tool_name("PTRAJ and CPPTRAJ: Software for trajectories"), "CPPTRAJ")
        self.assertEqual(extract_tool_name("Beyond the hype: deep neural networks"), "")
        self.assertEqual(extract_tool_name("Calculation of the average properties of atoms"), "")

    def test_fold_into_owner_named_repo(self):
        recs = [tool("gromacs/gromacs"), paper("jcc/GROMACS: Fast, flexible, and free", 20000),
                paper("softwarex/GROMACS: High performance molecular simulations", 29000)]
        out, st = consolidate_journal_records(recs)
        self.assertEqual([r["full_name"] for r in out], ["gromacs/gromacs"])
        self.assertEqual(st["folded_into_tool"], 2)
        self.assertTrue(out[0]["flags"] & 8)
        self.assertTrue(out[0]["src_mask"] & (1 << 25))

    def test_homonym_without_shared_words_is_not_folded(self):
        recs = [tool("acme/lobster", stars=200, desc="agentic framework for bioinformatics"),
                paper("jcc/LOBSTER: A tool to extract chemical bonding from plane-wave DFT")]
        out, st = consolidate_journal_records(recs)
        self.assertEqual(len(out), 2)
        self.assertEqual(st["folded_into_tool"], 0)

    def test_collapse_duplicate_papers_and_drop_reviews(self):
        recs = [paper("cpc/EPW: A program for electron-phonon coupling", 500),
                paper("cpc/EPW: Electron-phonon coupling, transport", 300),
                paper("jcheminf/A review of computational drug repositioning", 400)]
        out, st = consolidate_journal_records(recs)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["stars"], 500)
        self.assertEqual(st["collapsed_duplicates"], 1)
        self.assertEqual(st["dropped_non_software"], 1)


if __name__ == "__main__":
    unittest.main()
