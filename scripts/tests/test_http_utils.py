import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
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

    def test_validate_url_rejects_non_http_schemes_and_empty_hosts(self):
        for bad_url in (
            "",
            "file:///etc/passwd",
            "ftp://example.org/file.txt",
            "data:text/plain;base64,SGVsbG8=",
            "javascript:alert(1)",
            "https:///missing-host",
            "http://api.example.org/x",  # http disallowed by default
        ):
            with self.assertRaises(http_utils.UnsafeURLError, msg=f"Should reject {bad_url!r}"):
                http_utils.validate_url(bad_url, resolve_dns=False)

        # http allowed only when explicitly opted in
        parsed = http_utils.validate_url("http://api.example.org/x", allow_http=True, resolve_dns=False)
        self.assertEqual(parsed.scheme, "http")

    def test_validate_url_rejects_loopback_private_link_local_multicast_unspecified(self):
        for bad_url in (
            "https://127.0.0.1/secret",
            "https://[::1]/secret",
            "https://localhost/secret",
            "https://sub.localhost/secret",
            "https://10.0.0.1/internal",
            "https://172.16.0.1/internal",
            "https://192.168.1.1/internal",
            "https://169.254.169.254/latest/meta-data/",
            "https://[fe80::1]/internal",
            "https://224.0.0.1/multicast",
            "https://0.0.0.0/unspecified",
            "https://[::]/unspecified",
            "https://[::ffff:127.0.0.1]/mapped",
        ):
            with self.assertRaises(http_utils.UnsafeURLError, msg=f"Should reject {bad_url!r}"):
                http_utils.validate_url(bad_url, resolve_dns=False)

    def test_validate_url_rejects_dns_resolving_to_private_ip(self):
        fake_addrinfo = [(2, 1, 6, "", ("169.254.169.254", 443))]
        with mock.patch("socket.getaddrinfo", return_value=fake_addrinfo):
            with self.assertRaises(http_utils.UnsafeURLError):
                http_utils.validate_url("https://rebind.example.org/data", resolve_dns=True)

        public_addrinfo = [(2, 1, 6, "", ("93.184.216.34", 443))]
        with mock.patch("socket.getaddrinfo", return_value=public_addrinfo):
            parsed = http_utils.validate_url("https://api.example.org/data", resolve_dns=True)
            self.assertEqual(parsed.hostname, "api.example.org")

    def test_validate_url_allowed_hosts(self):
        parsed = http_utils.validate_url(
            "https://api.github.com/repos/a/b",
            allowed_hosts={"api.github.com"},
            resolve_dns=False,
        )
        self.assertEqual(parsed.hostname, "api.github.com")
        with self.assertRaises(http_utils.UnsafeURLError):
            http_utils.validate_url(
                "https://evil.example.org/repos/a/b",
                allowed_hosts={"api.github.com"},
                resolve_dns=False,
            )

    def test_http_fetch_bytes_rejects_file_and_ftp_without_reading(self):
        with tempfile.TemporaryDirectory() as td:
            canary = Path(td) / "canary.txt"
            canary.write_text("SECRET_CANARY", encoding="utf-8")
            raw = http_utils.http_fetch_bytes(canary.as_uri(), retries=0, timeout=5.0)
            self.assertIsNone(raw)
        self.assertIsNone(http_utils.http_fetch_bytes("ftp://example.org/a.txt", retries=0, timeout=5.0))

    def test_safe_redirect_handler_blocks_downgrade_and_private_targets(self):
        handler = http_utils.SafeRedirectHandler(allow_http=True, resolve_dns=False)
        req = urllib.request.Request(
            "https://api.example.org/start",
            headers={"Authorization": "Bearer SECRET", "PRIVATE-TOKEN": "GLSECRET"},
        )
        # HTTPS -> HTTP downgrade must be blocked even when allow_http=True
        with self.assertRaises(http_utils.UnsafeURLError):
            handler.redirect_request(req, None, 302, "Found", Message(), "http://api.example.org/downgraded")

        # Redirect to file:// must be blocked
        with self.assertRaises(http_utils.UnsafeURLError):
            handler.redirect_request(req, None, 302, "Found", Message(), "file:///etc/passwd")

        # Redirect to loopback / metadata IP must be blocked
        for target in (
            "https://127.0.0.1/sink",
            "https://localhost/sink",
            "https://169.254.169.254/latest/meta-data/",
            "https://10.0.0.5/internal",
        ):
            with self.assertRaises(http_utils.UnsafeURLError, msg=f"Should block redirect to {target}"):
                handler.redirect_request(req, None, 302, "Found", Message(), target)

    def test_safe_redirect_handler_strips_sensitive_headers_cross_origin(self):
        handler = http_utils.SafeRedirectHandler(allow_http=False, resolve_dns=False)
        base_headers = {
            "Authorization": "Bearer TOKEN",
            "Proxy-Authorization": "Basic PROXY",
            "PRIVATE-TOKEN": "GL_TOKEN",
            "Cookie": "session=abc",
            "User-Agent": "test-agent/1.0",
        }

        # Different host -> sensitive headers stripped, User-Agent preserved
        req_host = urllib.request.Request("https://api.example.org/v1/a", headers=dict(base_headers))
        redirected_host = handler.redirect_request(
            req_host, None, 302, "Found", Message(), "https://other.example.org/v1/b"
        )
        self.assertIsNotNone(redirected_host)
        lower_keys = {k.lower() for k in redirected_host.headers} | {k.lower() for k in redirected_host.unredirected_hdrs}
        self.assertNotIn("authorization", lower_keys)
        self.assertNotIn("proxy-authorization", lower_keys)
        self.assertNotIn("private-token", lower_keys)
        self.assertNotIn("cookie", lower_keys)
        self.assertIn("user-agent", lower_keys)

        # Different port -> sensitive headers stripped
        req_port = urllib.request.Request("https://api.example.org:443/v1/a", headers=dict(base_headers))
        redirected_port = handler.redirect_request(
            req_port, None, 302, "Found", Message(), "https://api.example.org:8443/v1/b"
        )
        lower_keys_port = {k.lower() for k in redirected_port.headers} | {k.lower() for k in redirected_port.unredirected_hdrs}
        self.assertNotIn("authorization", lower_keys_port)
        self.assertNotIn("private-token", lower_keys_port)

        # Same origin -> sensitive headers preserved
        req_same = urllib.request.Request("https://api.example.org/v1/a", headers=dict(base_headers))
        redirected_same = handler.redirect_request(
            req_same, None, 302, "Found", Message(), "https://api.example.org/v1/b"
        )
        lower_keys_same = {k.lower() for k in redirected_same.headers}
        self.assertIn("authorization", lower_keys_same)
        self.assertIn("private-token", lower_keys_same)

    def test_response_size_limit_enforced_without_unbounded_read(self):
        class _BoundedFakeResponse:
            def __init__(self, data: bytes):
                self._buf = io.BytesIO(data)
                self.read_sizes: list[int | None] = []

            def read(self, size: int = -1) -> bytes:
                self.read_sizes.append(size)
                return self._buf.read(size)

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        oversized = _BoundedFakeResponse(b"A" * 1024)
        with mock.patch("urllib.request.urlopen", return_value=oversized):
            with self.assertRaises(http_utils.ResponseTooLargeError):
                http_utils.http_fetch_bytes("https://api.example.org/large", retries=0, max_bytes=16)
        self.assertEqual(oversized.read_sizes, [17])

        exact = _BoundedFakeResponse(b"A" * 16)
        with mock.patch("urllib.request.urlopen", return_value=exact):
            data = http_utils.http_fetch_bytes("https://api.example.org/exact", retries=0, max_bytes=16)
        self.assertEqual(data, b"A" * 16)

    def test_loopback_redirect_blocked_against_local_server(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer

        sink_headers: list[dict[str, str]] = []

        class _SinkHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                sink_headers.append({k.lower(): v for k, v in self.headers.items()})
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"leaked")

            def log_message(self, format, *args):
                return

        sink_srv = HTTPServer(("127.0.0.1", 0), _SinkHandler)
        sink_port = sink_srv.server_address[1]

        class _RedirectHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", f"http://localhost:{sink_port}/sink")
                self.end_headers()

            def log_message(self, format, *args):
                return

        redir_srv = HTTPServer(("127.0.0.1", 0), _RedirectHandler)
        redir_port = redir_srv.server_address[1]

        t1 = threading.Thread(target=sink_srv.serve_forever, daemon=True)
        t2 = threading.Thread(target=redir_srv.serve_forever, daemon=True)
        t1.start()
        t2.start()
        try:
            res = http_utils.http_fetch_bytes(
                f"http://127.0.0.1:{redir_port}/auth-test",
                headers={"Authorization": "Bearer INERT_AUTH_MARKER", "PRIVATE-TOKEN": "INERT_GL_MARKER"},
                retries=0,
                timeout=5.0,
                allow_http=True,
            )
            self.assertIsNone(res)
            self.assertEqual(sink_headers, [])
        finally:
            redir_srv.shutdown()
            sink_srv.shutdown()
            redir_srv.server_close()
            sink_srv.server_close()

    def test_keepalive_pool_reuses_single_tcp_connection_for_50_requests(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class _CountingServer(ThreadingHTTPServer):
            allow_reuse_address = True

            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.connection_count = 0

            def get_request(self):
                conn, addr = super().get_request()
                self.connection_count += 1
                return conn, addr

        class _KeepAliveHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                body = b'{"ok":true}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                return

        srv = _CountingServer(("127.0.0.1", 0), _KeepAliveHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        http_utils.close_pooled_connections()
        try:
            url = f"http://127.0.0.1:{port}/ping"
            with mock.patch.object(http_utils, "_is_disallowed_ip", return_value=False):
                for _ in range(50):
                    raw = http_utils.http_fetch_bytes(url, allow_http=True, retries=0, timeout=5.0)
                    self.assertEqual(raw, b'{"ok":true}')
                self.assertEqual(srv.connection_count, 1)
        finally:
            http_utils.close_pooled_connections()
            srv.shutdown()
            srv.server_close()

    def test_keepalive_transparently_retries_once_on_stale_socket(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class _CountingServer(ThreadingHTTPServer):
            allow_reuse_address = True

            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.connection_count = 0

            def get_request(self):
                conn, addr = super().get_request()
                self.connection_count += 1
                return conn, addr

        class _DropAfterFirstHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                body = b"ok"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()
                self.close_connection = True

            def log_message(self, format, *args):
                return

        srv = _CountingServer(("127.0.0.1", 0), _DropAfterFirstHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        http_utils.close_pooled_connections()
        try:
            url = f"http://127.0.0.1:{port}/stale"
            with mock.patch.object(http_utils, "_is_disallowed_ip", return_value=False):
                self.assertEqual(http_utils.http_fetch_bytes(url, allow_http=True, retries=0, timeout=5.0), b"ok")
                self.assertEqual(http_utils.http_fetch_bytes(url, allow_http=True, retries=0, timeout=5.0), b"ok")
                self.assertEqual(srv.connection_count, 2)
        finally:
            http_utils.close_pooled_connections()
            srv.shutdown()
            srv.server_close()

    def test_keepalive_gzip_and_cross_origin_redirect_header_stripping(self):
        import gzip
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        received_headers: list[dict[str, str]] = []
        payload = b'{"compressed": true, "items": [1, 2, 3]}'
        gz_payload = gzip.compress(payload)

        class _TargetHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                received_headers.append({k.lower(): v for k, v in self.headers.items()})
                self.send_response(200)
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(gz_payload)))
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                self.wfile.write(gz_payload)

            def log_message(self, format, *args):
                return

        target_srv = ThreadingHTTPServer(("127.0.0.1", 0), _TargetHandler)
        target_port = target_srv.server_address[1]

        class _RedirectHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{target_port}/final")
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "keep-alive")
                self.end_headers()

            def log_message(self, format, *args):
                return

        redir_srv = ThreadingHTTPServer(("127.0.0.1", 0), _RedirectHandler)
        redir_port = redir_srv.server_address[1]

        t1 = threading.Thread(target=target_srv.serve_forever, daemon=True)
        t2 = threading.Thread(target=redir_srv.serve_forever, daemon=True)
        t1.start()
        t2.start()
        http_utils.close_pooled_connections()
        try:
            with mock.patch.object(http_utils, "_is_disallowed_ip", return_value=False):
                data = http_utils.http_fetch_bytes(
                    f"http://127.0.0.1:{redir_port}/start",
                    headers={"Authorization": "Bearer SECRET", "PRIVATE-TOKEN": "GLSECRET"},
                    allow_http=True,
                    retries=0,
                    timeout=5.0,
                )
                self.assertEqual(data, payload)
                self.assertEqual(len(received_headers), 1)
                self.assertNotIn("authorization", received_headers[0])
                self.assertNotIn("private-token", received_headers[0])
                self.assertIn("user-agent", received_headers[0])

                with self.assertRaises(http_utils.ResponseTooLargeError):
                    http_utils.http_fetch_bytes(
                        f"http://127.0.0.1:{target_port}/final",
                        allow_http=True,
                        retries=0,
                        timeout=5.0,
                        max_bytes=10,
                    )
        finally:
            http_utils.close_pooled_connections()
            redir_srv.shutdown()
            target_srv.shutdown()
            redir_srv.server_close()
            target_srv.server_close()


if __name__ == "__main__":
    unittest.main()
