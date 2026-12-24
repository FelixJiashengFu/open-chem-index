"""data/guides.json: curated task guides shown on the Guides tab."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDES = json.loads((ROOT / "data" / "guides.json").read_text(encoding="utf-8"))["guides"]
META = json.loads((ROOT / "public" / "data" / "meta.json").read_text(encoding="utf-8"))
NAMES = {row[0].lower() for row in json.loads((ROOT / "public" / "data" / "repos.json").read_text(encoding="utf-8"))["rows"]}
_CJK = re.compile(r"[\u4e00-\u9fff]")


class GuideSchema(unittest.TestCase):
    def test_ids_are_unique_slugs(self):
        ids = [g["id"] for g in GUIDES]
        self.assertEqual(len(ids), len(set(ids)))
        for gid in ids:
            self.assertRegex(gid, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        self.assertGreaterEqual(len(GUIDES), 20)

    def test_domains_exist(self):
        domains = {d["id"] for d in META["domains"]}
        for g in GUIDES:
            self.assertIn(g["domain"], domains, g["id"])

    def test_every_text_is_bilingual(self):
        for g in GUIDES:
            texts = [g["title"], g["ask"], g["summary"]] + ([g["tip"]] if "tip" in g else [])
            texts += [s["why"] for s in g["steps"]]
            for stage in (s["stage"] for s in g["steps"]):  # short labels such as "DIA" or "XPS" stay as they are
                self.assertEqual(set(stage), {"zh", "en"}, g["id"])
                self.assertTrue(stage["zh"].strip() and len(stage["en"]) <= 24, g["id"])
            for text in texts:
                self.assertEqual(set(text), {"zh", "en"}, g["id"])
                self.assertRegex(text["zh"], _CJK, f"{g['id']}: zh text has no Chinese")
                self.assertNotRegex(text["en"], _CJK, f"{g['id']}: en text has Chinese")
                self.assertTrue(text["zh"].strip() and text["en"].strip())

    def test_step_count_and_no_repeats(self):
        for g in GUIDES:
            tools = [s["tool"].lower() for s in g["steps"]]
            self.assertTrue(4 <= len(tools) <= 8, g["id"])
            self.assertEqual(len(tools), len(set(tools)), g["id"])


class GuideTools(unittest.TestCase):
    def test_every_tool_is_in_the_catalog(self):
        missing = [(g["id"], s["tool"]) for g in GUIDES for s in g["steps"] if s["tool"].lower() not in NAMES]
        self.assertEqual(missing, [], "rename or replace these tools in data/guides.json")


if __name__ == "__main__":
    unittest.main()
