import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crawl_github_chem as cgc


class FakeGraphQLClient:
    def __init__(self):
        self.queries = []

    def graphql(self, query: str):
        self.queries.append(query)
        return {
            "data": {
                "r0": {
                    "nameWithOwner": "rdkit/rdkit",
                    "description": "Cheminformatics and machine-learning software",
                    "stargazerCount": 2500,
                    "forkCount": 800,
                    "isArchived": False,
                    "isFork": False,
                    "createdAt": "2014-01-01T00:00:00Z",
                    "pushedAt": "2026-12-01T00:00:00Z",
                    "homepageUrl": "http:/www.rdkit.org",
                    "primaryLanguage": {"name": "C++"},
                    "licenseInfo": {"spdxId": "BSD-3-Clause"},
                    "repositoryTopics": {"nodes": [{"topic": {"name": "cheminformatics"}}]},
                    "latestRelease": {"tagName": "Release_2025_09_1", "publishedAt": "2026-10-01T00:00:00Z"},
                }
            }
        }


class GitHubCrawlerHardeningTests(unittest.TestCase):
    def test_valid_slug_filter_blocks_malformed_graphql_injection(self):
        client = FakeGraphQLClient()
        state = cgc.CrawlerState()
        cgc.hydrate_slugs_graphql(
            client,
            ['bad/slug"inject', "missing-slash", "rdkit/rdkit"],
            state,
            default_signal="seed",
        )
        self.assertEqual(len(client.queries), 1)
        self.assertNotIn("inject", client.queries[0])
        self.assertIn("rdkit/rdkit", state.repos)
        self.assertEqual(state.repos["rdkit/rdkit"]["homepage"], "http://www.rdkit.org")

    def test_mega_orgs_excluded_from_auto_expand(self):
        client = FakeGraphQLClient()
        state = cgc.CrawlerState()
        for idx in range(5):
            state.add_repo(
                {
                    "full_name": f"bytedance/tool-{idx}",
                    "stars": 100,
                    "topics": ["chemistry"],
                    "description": "tool",
                },
                "readme",
            )
        # Ensure MEGA_NON_CHEM_ORGS suppresses auto expansion without calling REST
        called = []
        client.request_json = lambda *a, **kw: called.append(a)
        cgc.auto_expand_orgs(client, set(), state)
        self.assertEqual(called, [])


if __name__ == "__main__":
    unittest.main()
