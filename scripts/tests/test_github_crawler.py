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


def _chem_node(slug: str) -> dict:
    return {
        "nameWithOwner": slug,
        "description": "Cheminformatics and quantum chemistry toolkit",
        "stargazerCount": 120,
        "forkCount": 10,
        "isArchived": False,
        "isFork": False,
        "createdAt": "2020-01-01T00:00:00Z",
        "pushedAt": "2026-12-01T00:00:00Z",
        "homepageUrl": "https://example.org",
        "primaryLanguage": {"name": "Python"},
        "licenseInfo": {"spdxId": "MIT"},
        "repositoryTopics": {"nodes": [{"topic": {"name": "cheminformatics"}}]},
        "latestRelease": {"tagName": "v1.0.0", "publishedAt": "2026-10-01T00:00:00Z"},
    }


class CrawlerConcurrencyTests(unittest.TestCase):
    def test_hydrate_large_batches_concurrent_and_thread_safe(self):
        import re
        import threading
        import time

        self.assertGreater(cgc.HYDRATE_BATCH_SIZE, 40)
        self.assertGreaterEqual(cgc.HYDRATE_WORKERS, 3)

        slugs = [f"org/chem-{i}" for i in range(240)]
        state = cgc.CrawlerState()
        for s in slugs:
            state.queue_slug(s, "topic")

        lock = threading.Lock()
        inflight = [0]
        max_inflight = [0]
        batch_sizes = []

        class ConcurrentClient:
            gql_remaining = 4500

            def graphql(self, query: str):
                matches = re.findall(r'r(\d+): repository\(owner: "([^"]+)", name: "([^"]+)"\)', query)
                with lock:
                    batch_sizes.append(len(matches))
                    inflight[0] += 1
                    max_inflight[0] = max(max_inflight[0], inflight[0])
                time.sleep(0.02)
                data = {"rateLimit": {"remaining": 4500, "resetAt": "2026-12-28T00:00:00Z"}}
                for idx, owner, name in matches:
                    slug = f"{owner}/{name}"
                    if slug == "org/chem-3":
                        data[f"r{idx}"] = None
                    elif slug == "org/chem-5":
                        data[f"r{idx}"] = _chem_node("neworg/chem-5-renamed")
                    else:
                        data[f"r{idx}"] = _chem_node(slug)
                with lock:
                    inflight[0] -= 1
                return {"data": data}

        cgc.hydrate_slugs_graphql(ConcurrentClient(), slugs, state, batch_size=80, max_workers=3)
        self.assertEqual(batch_sizes, [80, 80, 80])
        self.assertGreaterEqual(max_inflight[0], 2)
        self.assertEqual(len(state.repos), 239)
        self.assertIn("org/chem-3", state.unresolved)
        self.assertEqual(state.aliases.get("org/chem-5"), "neworg/chem-5-renamed")

    def test_hydrate_splits_failed_and_partial_batches_without_dropping_repos(self):
        import re

        slugs = [f"org/item-{i}" for i in range(24)]
        state = cgc.CrawlerState()
        calls = []

        class FlakyClient:
            gql_remaining = 4800

            def graphql(self, query: str):
                matches = re.findall(r'r(\d+): repository\(owner: "([^"]+)", name: "([^"]+)"\)', query)
                calls.append(len(matches))
                if len(matches) > 12:
                    return {"errors": [{"message": "Something went wrong while executing your query. Timeout"}]}
                if len(matches) == 12 and matches[0][2] == "item-0":
                    data = {f"r{idx}": _chem_node(f"{owner}/{name}") for idx, owner, name in matches[:6]}
                    return {"data": data}
                data = {}
                for idx, owner, name in matches:
                    slug = f"{owner}/{name}"
                    data[f"r{idx}"] = None if slug == "org/item-23" else _chem_node(slug)
                return {"data": data}

        cgc.hydrate_slugs_graphql(FlakyClient(), slugs, state, default_signal="seed", batch_size=24, max_workers=1)
        self.assertGreaterEqual(len(calls), 4)
        self.assertEqual(len(state.repos), 23)
        self.assertIn("org/item-23", state.unresolved)

    def test_http_client_adaptive_pacing_and_shared_backoff(self):
        from unittest.mock import patch

        client = cgc.HttpClient("fake-token")
        sleeps = []

        with patch.object(cgc.time, "sleep", side_effect=lambda s: sleeps.append(s)):
            client.update_gql_rate_limit({"remaining": 4000, "resetAt": "2026-12-28T00:00:00Z"})
            client.wait_for_gql_budget()
            self.assertEqual(sleeps, [])

            calls = [0]

            def fake_request_json(*args, **kwargs):
                calls[0] += 1
                if calls[0] == 1:
                    return {"errors": [{"message": "You have exceeded a secondary rate limit."}]}
                return {"data": {"rateLimit": {"remaining": 300, "resetAt": "2026-12-28T00:00:00Z"}}}

            client.request_json = fake_request_json
            res = client.graphql("query { viewer { login } }")
            self.assertIn("data", res)
            self.assertEqual(client.gql_remaining, 300)
            self.assertTrue(any(s >= 59.0 for s in sleeps))

    def test_weekly_topics_and_readme_use_thread_pool_and_honor_deadline(self):
        import threading
        import time

        lock = threading.Lock()
        inflight = [0]
        max_inflight = [0]
        paced = [0]

        class SearchClient:
            gql_remaining = 4900

            def search_pace(self, min_interval: float = 0.0):
                with lock:
                    paced[0] += 1

            def graphql(self, query: str, variables=None, is_search: bool = False):
                if is_search:
                    self.search_pace()
                with lock:
                    inflight[0] += 1
                    max_inflight[0] = max(max_inflight[0], inflight[0])
                time.sleep(0.02)
                q = (variables or {}).get("q", "")
                slug = f"org/hit-{abs(hash(q)) % 100000}"
                with lock:
                    inflight[0] -= 1
                return {
                    "data": {
                        "search": {
                            "repositoryCount": 1,
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [_chem_node(slug)],
                        }
                    }
                }

        cgc.set_discovery_budget(10.0)
        try:
            state = cgc.CrawlerState()
            client = SearchClient()
            cgc.channel_topics(client, {"strict_topics": [f"t{i}" for i in range(8)]}, state, mode="weekly")
            self.assertGreaterEqual(max_inflight[0], 2)
            self.assertGreaterEqual(paced[0], 8)

            max_inflight[0] = 0
            cgc.channel_readme_deep_scan(client, [f"q{i}" for i in range(8)], state, mode="weekly")
            self.assertGreaterEqual(max_inflight[0], 2)

            before_paced = paced[0]
            cgc._DISCOVERY_DEADLINE = time.monotonic() - 1.0
            cgc.channel_topics(client, {"strict_topics": ["after-deadline"]}, state, mode="weekly")
            cgc.channel_readme_deep_scan(client, ["after-deadline"], state, mode="weekly")
            self.assertEqual(paced[0], before_paced)
        finally:
            cgc.set_discovery_budget(0)

    def test_run_discovery_channels_executes_concurrently(self):
        import threading
        import time

        lock = threading.Lock()
        inflight = [0]
        max_inflight = [0]
        ran = []

        def make_task(name: str):
            def _fn():
                with lock:
                    inflight[0] += 1
                    max_inflight[0] = max(max_inflight[0], inflight[0])
                time.sleep(0.03)
                with lock:
                    ran.append(name)
                    inflight[0] -= 1
            return _fn

        cgc.run_discovery_channels([
            ("gh", make_task("gh")),
            ("ext", make_task("ext")),
        ], max_workers=2)
        self.assertEqual(set(ran), {"gh", "ext"})
        self.assertGreaterEqual(max_inflight[0], 2)


if __name__ == "__main__":
    unittest.main()
