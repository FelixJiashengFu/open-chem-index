"""Unit and regression tests for frequency-sorted topicsVocab encoding in repos.json."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from merge_all_platforms import (  # noqa: E402
    V2_FIELDS,
    build_top_rows_shard,
    build_topics_vocab,
    decode_row_topics,
    encode_topics_for_repos_json,
)


def _make_row(name: str, topics: list, *, archived: bool = False) -> list:
    row = [
        name, "desc", 100, 10, 0, 0, 1, "2025-01-01",
        1 if archived else 0, 0, 1, [], 1, topics, "", "", 0, 90.0, 0, "", "",
    ]
    while len(row) < len(V2_FIELDS):
        row.append(0)
    return row


class TestTopicsVocab(unittest.TestCase):
    def test_frequency_order_and_lexicographic_tie_break(self) -> None:
        rows = [
            _make_row("org/a", ["zeta", "python", "chemistry"]),
            _make_row("org/b", ["alpha", "python", "chemistry"]),
            _make_row("org/c", ["python"]),
        ]
        vocab, vocab_idx = build_topics_vocab(rows)
        self.assertEqual(vocab, ["python", "chemistry", "alpha", "zeta"])
        self.assertEqual(vocab_idx, {"python": 0, "chemistry": 1, "alpha": 2, "zeta": 3})

    def test_encode_decode_roundtrip_and_non_mutation(self) -> None:
        raw_rows = [
            _make_row("org/a", ["zeta", "python"]),
            _make_row("org/b", ["python", "alpha"]),
            _make_row("org/c", []),
        ]
        snapshot = [list(r[13]) for r in raw_rows]
        vocab, indexed_rows = encode_topics_for_repos_json(raw_rows)

        self.assertEqual([r[13] for r in raw_rows], snapshot)
        for orig, enc in zip(raw_rows, indexed_rows):
            self.assertTrue(all(isinstance(i, int) and not isinstance(i, bool) for i in enc[13]))
            self.assertEqual(decode_row_topics(enc[13], vocab), orig[13])

    def test_decode_backward_compat_and_bounds_guards(self) -> None:
        vocab = ["python", "rdkit"]
        self.assertEqual(decode_row_topics([0, 1], vocab), ["python", "rdkit"])
        self.assertEqual(decode_row_topics([-1, 0, 2, 999, True, False, None, "legacy"], vocab), ["python", "legacy"])
        self.assertEqual(decode_row_topics(["raw-a", "raw-b"], None), ["raw-a", "raw-b"])
        self.assertEqual(decode_row_topics([], vocab), [])

    def test_top_shard_keeps_raw_topics_without_vocab(self) -> None:
        raw_rows = [
            _make_row("org/a", ["python", "chemistry"]),
            _make_row("org/b", ["dft"], archived=True),
        ]
        shard = build_top_rows_shard(raw_rows, V2_FIELDS, limit=5)
        self.assertNotIn("topicsVocab", shard)
        self.assertEqual(shard["rows"][0][13], ["python", "chemistry"])

    def test_live_repos_json_uses_topics_vocab_regression(self) -> None:
        repos_path = ROOT / "public" / "data" / "repos.json"
        if not repos_path.exists():
            self.skipTest("public/data/repos.json not present")
        data = json.loads(repos_path.read_text(encoding="utf-8"))
        vocab = data.get("topicsVocab")
        self.assertIsInstance(vocab, list, "repos.json must contain topicsVocab list")
        self.assertGreater(len(vocab), 0, "repos.json topicsVocab must be non-empty")
        vocab_len = len(vocab)
        checked_non_empty = 0
        for row in data["rows"]:
            topics = row[13]
            self.assertIsInstance(topics, list)
            if topics:
                checked_non_empty += 1
            for ti in topics:
                self.assertIsInstance(ti, int, "repos.json row[13] must contain integer indices, not raw strings")
                self.assertNotIsInstance(ti, bool)
                self.assertGreaterEqual(ti, 0)
                self.assertLess(ti, vocab_len)
        self.assertGreater(checked_non_empty, 0)


if __name__ == "__main__":
    unittest.main()
