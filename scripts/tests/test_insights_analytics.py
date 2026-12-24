"""Unit tests for precomputed InsightsView analytics in scripts/merge_all_platforms.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import merge_all_platforms as map_mod  # noqa: E402


class TestComputeInsightsAnalytics(unittest.TestCase):
    def test_empty_records(self) -> None:
        res = map_mod.compute_insights_analytics([])
        self.assertEqual(res["gini"], 0.0)
        self.assertEqual(res["top1Share"], 0.0)
        self.assertEqual(res["nichePct"], 0.0)
        self.assertEqual(res["lorenzPts"], [[0, 0], [1, 1]])
        self.assertEqual(res["bins"], [0] * 10)
        self.assertEqual(res["maxBin"], 1)
        self.assertEqual(res["meanQ"], 0.0)
        self.assertEqual(res["medianQ"], 0.0)
        self.assertEqual(res["licensedPct"], 0.0)
        self.assertEqual(res["identifiedLangPct"], 0.0)
        self.assertEqual(res["validHomepagePct"], 0.0)
        self.assertEqual(res["multiChannelPct"], 0.0)
        self.assertEqual(res["beyondGithubPct"], 0.0)
        self.assertEqual(res["active365Pct"], 0.0)

    def test_mixed_github_and_non_github_records(self) -> None:
        records = [
            {
                "stars": 10,
                "language": "Python",
                "license": "MIT",
                "pushed_days": 30,
                "flags": 0,
                "src_mask": 0b11,
                "homepage": "https://example.org/tool",
                "quality": 85.44,
                "platform_idx": 0,
            },
            {
                "stars": 90,
                "language": "Other",
                "license": "Unspecified",
                "pushed_days": 400,
                "flags": 0,
                "src_mask": 0b01,
                "homepage": "https://user:pass@example.org",
                "quality": 52.0,
                "platform_idx": 0,
            },
            {
                "stars": 0,
                "language": "C++",
                "license": "",
                "pushed_days": 365,
                "flags": 32,
                "src_mask": 0b101,
                "homepage": "https://docs.example.org/user's-guide",
                "quality": 100.0,
                "platform_idx": 1,
            },
            {
                "stars": 0,
                "language": "Fortran",
                "license": "GPL-3.0",
                "pushed_days": 100,
                "flags": 32,
                "src_mask": 0b100,
                "homepage": "https://doiÖ10.1109/88.311574",
                "quality": 15.0,
                "platform_idx": 2,
            },
        ]
        res = map_mod.compute_insights_analytics(records)

        # GitHub stars: [10, 90], total=100, n=2
        # weighted_sum = (-1)*10 + (1)*90 = 80 -> gini = 80 / 200 = 0.4
        self.assertAlmostEqual(res["gini"], 0.4, places=12)
        self.assertAlmostEqual(res["top1Share"], 90.0, places=12)
        self.assertAlmostEqual(res["nichePct"], 50.0, places=12)
        self.assertEqual(res["lorenzPts"][0], [0, 0])
        self.assertEqual(res["lorenzPts"][-1], [1.0, 1.0])

        # Rounded qualities sorted: [15.0, 52.0, 85.4, 100.0] -> median at idx 2 = 85.4
        self.assertAlmostEqual(res["meanQ"], (15.0 + 52.0 + 85.4 + 100.0) / 4.0, places=12)
        self.assertAlmostEqual(res["medianQ"], 85.4, places=12)
        self.assertEqual(res["bins"], [0, 1, 0, 0, 0, 1, 0, 0, 1, 1])
        self.assertEqual(res["maxBin"], 1)

        # Hygiene percentages (denom = 4)
        self.assertAlmostEqual(res["licensedPct"], 50.0, places=12)  # MIT, GPL-3.0
        self.assertAlmostEqual(res["identifiedLangPct"], 75.0, places=12)  # Python, C++, Fortran
        self.assertAlmostEqual(res["validHomepagePct"], 25.0, places=12)  # only https://example.org/tool
        self.assertAlmostEqual(res["multiChannelPct"], 50.0, places=12)  # 0b11, 0b101
        self.assertAlmostEqual(res["beyondGithubPct"], 50.0, places=12)  # platform_idx 1, 2
        self.assertAlmostEqual(res["active365Pct"], 75.0, places=12)  # 30, 365, 100


if __name__ == "__main__":
    unittest.main()
