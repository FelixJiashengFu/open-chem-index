import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
from email.message import Message
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import http_utils


class _FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class HttpUtilsTests(unittest.TestCase):
    def test_retry_with_retry_after_header(self):
        hdrs = Message()
        hdrs["Retry-After"] = "0.2"
        err_429 = urllib.error.HTTPError("https://api.example.org/x", 429, "Too Many", hdrs, io.BytesIO(b""))
        calls = {"n": 0}

        def fake_urlopen(req, timeout=25.0, context=None):
            calls["n"] += 1
            if calls["n"] == 1:
                raise err_429
            return _FakeResponse(b'{"ok": true}')

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen), mock.patch("time.sleep") as m_sleep:
            res = http_utils.http_fetch_json("https://api.example.org/x", retries=2)
        self.assertEqual(res, {"ok": True})
        self.assertEqual(calls["n"], 2)
        m_sleep.assert_called_once()

    def test_fast_return_on_404_without_retries(self):
        err_404 = urllib.error.HTTPError("https://api.example.org/missing", 404, "Not Found", Message(), io.BytesIO(b""))
        calls = {"n": 0}

        def fake_urlopen(req, timeout=25.0, context=None):
            calls["n"] += 1
            raise err_404

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = http_utils.http_fetch_bytes("https://api.example.org/missing", retries=4)
        self.assertIsNone(res)
        self.assertEqual(calls["n"], 1)

    def test_invalid_json_returns_none(self):
        with mock.patch("urllib.request.urlopen", return_value=_FakeResponse(b"{bad json")):
            self.assertIsNone(http_utils.http_fetch_json("https://api.example.org/bad", retries=0))

    def test_host_rate_limiter_per_host(self):
        limiter = http_utils.HostRateLimiter()
        with mock.patch("time.sleep") as m_sleep:
            limiter.wait("https://a.example.org/1", min_interval=0.1)
            limiter.wait("https://b.example.org/1", min_interval=0.1)
            self.assertEqual(m_sleep.call_count, 0)
            limiter.wait("https://a.example.org/2", min_interval=0.5)
            self.assertEqual(m_sleep.call_count, 1)

    def test_write_json_atomic_preserves_old_on_failure(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "out.json"
            http_utils.write_json_atomic(target, {"a": 1}, compact=True)
            self.assertEqual(target.read_text(encoding="utf-8"), '{"a":1}')

            with self.assertRaises(TypeError):
                http_utils.write_json_atomic(target, {"bad": object()})

            self.assertEqual(target.read_text(encoding="utf-8"), '{"a":1}')
            leftovers = [p for p in Path(td).iterdir() if ".tmp." in p.name]
            self.assertEqual(leftovers, [])

    def test_connector_health_tracker_thread_safe(self):
        tracker = http_utils.ConnectorHealthTracker()

        def worker(i: int):
            tracker.record(f"conn-{i}", "ok", i * 10, 0.25 * i)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "health.json"
            tracker.flush(out)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(data["connectors"]), 8)
            self.assertEqual(data["connectors"]["conn-3"]["records"], 30)


if __name__ == "__main__":
    unittest.main()
