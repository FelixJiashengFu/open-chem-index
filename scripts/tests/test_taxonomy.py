import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from taxonomy import (
    DOMAINS,
    classify_repo,
    compute_quality_and_flags,
    score_chemistry_relevance,
)


class TaxonomyTestCase(unittest.TestCase):
    def test_fourteen_domains_defined(self):
        self.assertEqual(len(DOMAINS), 14)

    def test_nmrtist_plotium_zero_topics_accepted(self):
        repo = {
            "full_name": "nmrtist/plotium",
            "description": "Scientific data analysis and figure preparation",
            "topics": [],
            "stars": 3,
            "is_fork": False,
            "is_archived": False,
            "release_tag": "v0.2.0",
            "license": "MIT",
            "readme_snippet": "Import NMR, mass spectrometry, electrophysiology, and XRD data. DOSY and relaxation analysis.",
        }
        signals = {"org", "readme", "readme:DOSY NMR"}
        ok, score, _ = score_chemistry_relevance(repo, signals, chem_orgs={"nmrtist"})
        self.assertTrue(ok)
        self.assertGreaterEqual(score, 50)

        primary, doms, subs, _ = classify_repo(repo, signals)
        self.assertIn(primary, ("spectroscopy-analytical", "viz-plotting"))
        self.assertIn("nmr-spectroscopy", subs)

        _, flags = compute_quality_and_flags(repo, score, pushed_days_ago=4, created_days_ago=200, signals=signals, is_awesome=False)
        self.assertTrue(bool(flags & 4), "nmrtist/plotium should be flagged as a Niche Gem")

    def test_rohankishore_plotium_accepted(self):
        repo = {
            "full_name": "rohankishore/Plotium",
            "description": "Python Library to plot Chemical Periodic Trends",
            "topics": ["chemistry", "cheminformatics", "chemistry-plotter", "plotting"],
            "stars": 7,
            "is_fork": False,
            "is_archived": False,
            "release_tag": "1.0.0",
            "license": "MIT",
        }
        signals = {"topic", "readme"}
        ok, score, _ = score_chemistry_relevance(repo, signals)
        self.assertTrue(ok)
        primary, doms, subs, _ = classify_repo(repo, signals)
        self.assertIn(primary, ("viz-plotting", "education-curated"))

    def test_traps_rejected(self):
        traps = [
            {
                "full_name": "home-assistant/frontend",
                "description": "Frontend for Home Assistant",
                "topics": ["polymer", "webcomponents", "home-assistant"],
                "stars": 4000,
                "is_fork": False,
            },
            {
                "full_name": "pallets/flask",
                "description": "The Python micro framework for building web applications.",
                "topics": ["python", "flask", "web"],
                "stars": 68000,
                "is_fork": False,
            },
            {
                "full_name": "someone/multicoin-address-validator",
                "description": "Validate cryptocurrency and NMR Numeraire wallet addresses",
                "topics": ["nmr", "cryptocurrency", "wallet"],
                "stars": 120,
                "is_fork": False,
            },
            {
                "full_name": "someone/gnome-battery-widget",
                "description": "Show laptop battery percentage in status bar",
                "topics": ["battery", "gnome-shell"],
                "stars": 45,
                "is_fork": False,
            },
            {
                "full_name": "someone/audio-dft-visualizer",
                "description": "Real-time audio spectrum analyzer using discrete fourier transform",
                "topics": ["dft", "audio"],
                "stars": 80,
                "is_fork": False,
            },
        ]
        for repo in traps:
            ok, _, reason = score_chemistry_relevance(repo, {"topic"})
            self.assertFalse(ok, f"Trap {repo['full_name']} should be rejected, got reason={reason}")


if __name__ == "__main__":
    unittest.main()
