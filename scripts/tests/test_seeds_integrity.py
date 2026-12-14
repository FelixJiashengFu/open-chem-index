import json
import sys
import unittest
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = SCRIPTS_DIR.parent
DATA_DIR = ROOT_DIR / "data"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import normalizers  # noqa: E402
import taxonomy  # noqa: E402


class SeedsIntegrityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.seeds = json.loads((DATA_DIR / "seeds.json").read_text(encoding="utf-8"))
        self.ng_seeds = json.loads((DATA_DIR / "non_github_seeds.json").read_text(encoding="utf-8"))
        self.valid_domains = {d["id"] for d in taxonomy.DOMAINS}
        self.valid_subs = {s["id"] for s in taxonomy.SUBCATEGORY_LIST}
        self.valid_platforms = {p["id"] for p in taxonomy.PLATFORMS}
        self.valid_sources = set(taxonomy.SOURCES)

    def test_github_seeds_integrity(self) -> None:
        self.assertGreaterEqual(len(self.seeds), 210)
        seen_repos: set[str] = set()
        for entry in self.seeds:
            repo = str(entry.get("repo") or "").strip()
            self.assertRegex(repo, r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
            self.assertNotIn(repo.lower(), seen_repos, f"Duplicate GitHub seed: {repo}")
            seen_repos.add(repo.lower())

            domains = entry.get("domains") or []
            subs = entry.get("subcategories") or []
            self.assertGreaterEqual(len(domains), 1, f"Missing domains for {repo}")
            self.assertGreaterEqual(len(subs), 1, f"Missing subcategories for {repo}")
            for d in domains:
                self.assertIn(d, self.valid_domains, f"Invalid domain {d} in {repo}")
            for s in subs:
                self.assertIn(s, self.valid_subs, f"Invalid subcategory {s} in {repo}")
            self.assertGreaterEqual(len(str(entry.get("note") or "").strip()), 6, f"Missing note for {repo}")

    def test_non_github_seeds_integrity(self) -> None:
        self.assertGreaterEqual(len(self.ng_seeds), 200)
        seen_ids: set[str] = set()
        seen_names: set[str] = set()
        seen_urls: set[str] = set()
        for entry in self.ng_seeds:
            rid = str(entry.get("id") or "").strip()
            name = str(entry.get("full_name") or "").strip()
            url = str(entry.get("url") or "").strip()
            self.assertTrue(rid and name and url, f"Missing required identity fields in {entry}")
            self.assertNotIn(rid.lower(), seen_ids, f"Duplicate non-GitHub seed id: {rid}")
            self.assertNotIn(name.lower(), seen_names, f"Duplicate non-GitHub seed full_name: {name}")
            norm_url = normalizers.normalize_url(url)
            self.assertNotIn(norm_url, seen_urls, f"Duplicate non-GitHub seed URL: {url}")
            seen_ids.add(rid.lower())
            seen_names.add(name.lower())
            seen_urls.add(norm_url)

            parsed = urlparse(url)
            self.assertIn(parsed.scheme, ("http", "https"), f"Invalid URL scheme for {rid}: {url}")
            self.assertIn(".", parsed.netloc, f"Invalid URL host for {rid}: {url}")

            plat = entry.get("platform")
            src = entry.get("source")
            self.assertIn(plat, self.valid_platforms, f"Invalid platform {plat} for {rid}")
            self.assertIn(src, self.valid_sources, f"Invalid source {src} for {rid}")

            domains = entry.get("domains") or []
            subs = entry.get("subcategories") or []
            self.assertGreaterEqual(len(domains), 1, f"Missing domains for {rid}")
            self.assertGreaterEqual(len(subs), 1, f"Missing subcategories for {rid}")
            for d in domains:
                self.assertIn(d, self.valid_domains, f"Invalid domain {d} in {rid}")
            for s in subs:
                self.assertIn(s, self.valid_subs, f"Invalid subcategory {s} in {rid}")

            desc = str(entry.get("description") or "").strip()
            self.assertGreaterEqual(len(desc), 20, f"Short description for {rid}")

    def test_all_62_subcategories_have_at_least_one_seed(self) -> None:
        sub_counts: Counter[str] = Counter()
        for entry in self.seeds + self.ng_seeds:
            for s in entry.get("subcategories") or []:
                sub_counts[s] += 1
        for sub_id in self.valid_subs:
            self.assertGreaterEqual(sub_counts[sub_id], 1, f"Subcategory {sub_id} has 0 seeds")


if __name__ == "__main__":
    unittest.main()
