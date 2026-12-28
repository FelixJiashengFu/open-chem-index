"""Unit tests for the progressive Stage 1 top-rows shard builder."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from merge_all_platforms import TOP_SHARD_LIMIT, V2_FIELDS, build_top_rows_shard  # noqa: E402


def _make_row(name: str, *, archived: bool = False, quality: float = 90.0) -> list:
    flags = 1 if archived else 0
    return [
        name, "desc", 100, 10, 0, 0, 1, "2025-01-01",
        flags, 0, 1, [], 1, [], "", "", 0, quality, 0, "", "",
    ]


class TestTopRowsShard(unittest.TestCase):
    def test_excludes_archived_and_preserves_order(self) -> None:
        rows = [
            _make_row("org/archived-first", archived=True, quality=99.0),
            _make_row("org/active-1", archived=False, quality=98.0),
            _make_row("org/archived-mid", archived=True, quality=97.0),
            _make_row("org/active-2", archived=False, quality=96.0),
        ]
        shard = build_top_rows_shard(rows, V2_FIELDS, limit=2)
        self.assertEqual(shard["v"], 2)
        self.assertEqual(shard["fields"], V2_FIELDS)
        self.assertEqual([r[0] for r in shard["rows"]], ["org/active-1", "org/active-2"])

    def test_only_matching_translations_are_included(self) -> None:
        shard = build_top_rows_shard(
            [_make_row("Org/Active"), _make_row("Org/Archived", archived=True)],
            generated_at="2026-12-21",
            translations={"org/active": "featured", "org/archived": "excluded"},
        )
        self.assertEqual(shard["generated_at"], "2026-12-21")
        self.assertEqual(shard["descZhMap"], {"org/active": "featured"})

    def test_caps_at_top_shard_limit(self) -> None:
        rows = [_make_row(f"org/repo-{i}", archived=(i % 7 == 0)) for i in range(TOP_SHARD_LIMIT + 100)]
        shard = build_top_rows_shard(rows, V2_FIELDS)
        self.assertEqual(len(shard["rows"]), TOP_SHARD_LIMIT)
        self.assertTrue(all((int(r[8]) & 1) == 0 for r in shard["rows"]))


if __name__ == "__main__":
    unittest.main()
