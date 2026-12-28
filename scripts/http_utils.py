"""
Shared resilient HTTP fetch, per-host rate limiter, atomic JSON I/O, and
connector health telemetry for OpenChemIndex (Python 3.12 stdlib only).
"""

from __future__ import annotations

import http.client
import io
import ipaddress
import json
import os
import random
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_USER_AGENT = "OpenChemIndex-Bot/2.2 (+https://github.com/FelixJiashengFu/open-chem-index)"
DEFAULT_MAX_BYTES = 50 * 1024 * 1024
_SSL_CTX = ssl.create_default_context()
_ORIG_URLOPEN = urllib.request.urlopen
_SENSITIVE_HEADERS = frozenset({
    "authorization",
    "proxy-authorization",
    "private-token",
    "cookie",
})
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_STALE_KEEPALIVE_ERRORS = (
    http.client.RemoteDisconnected,
    http.client.BadStatusLine,
    http.client.CannotSendRequest,
    http.client.ResponseNotReady,
    ConnectionResetError,
    BrokenPipeError,
    ConnectionAbortedError,
    ssl.SSLEOFError,
)


class UnsafeURLError(ValueError):
    """Raised when a URL fails scheme, host, IP, or redirect safety checks."""


class ResponseTooLargeError(ValueError):
    """Raised when an HTTP response body exceeds max_bytes."""


def _is_disallowed_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_unspecified
        or ip.is_reserved
    )


def _origin_key(parsed: urllib.parse.ParseResult) -> tuple[str, str, int]:
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    port = parsed.port or (443 if scheme == "https" else 80)
    return (scheme, host, port)


def validate_url(
    url: str,
    *,
    allow_http: bool = False,
    allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
    resolve_dns: bool = True,
) -> urllib.parse.ParseResult:
    """Validate URL scheme, host, optional host allowlist, and resolved IP addresses."""
    if not isinstance(url, str) or not url.strip():
        raise UnsafeURLError("URL must be a non-empty string")
    parsed = urllib.parse.urlparse(url)
    scheme = (parsed.scheme or "").lower()
    allowed_schemes = ("https", "http") if allow_http else ("https",)
    if scheme not in allowed_schemes:
        raise UnsafeURLError(f"Disallowed URL scheme: {scheme!r}")

    try:
        port = parsed.port
    except ValueError as exc:
        raise UnsafeURLError(f"Invalid port in URL: {url!r}") from exc

    hostname = parsed.hostname
    if not hostname:
        raise UnsafeURLError("URL must include a non-empty hostname")
    host_lower = hostname.lower().rstrip(".")
    if not host_lower:
        raise UnsafeURLError("URL must include a non-empty hostname")

    if allowed_hosts is not None:
        normalized_allowed = {h.lower().rstrip(".") for h in allowed_hosts}
        if host_lower not in normalized_allowed:
            raise UnsafeURLError(f"Host {host_lower!r} is not in allowed hosts")

    if host_lower == "localhost" or host_lower.endswith(".localhost"):
        raise UnsafeURLError(f"Disallowed loopback host: {host_lower!r}")

    host_no_zone = host_lower.split("%", 1)[0]
    try:
        ip = ipaddress.ip_address(host_no_zone)
    except ValueError:
        ip = None

    if ip is not None:
        if _is_disallowed_ip(ip):
            raise UnsafeURLError(f"Disallowed IP address: {ip}")
        return parsed

    if resolve_dns:
        target_port = port or (443 if scheme == "https" else 80)
        try:
            infos = socket.getaddrinfo(host_lower, target_port, type=socket.SOCK_STREAM)
        except socket.gaierror:
            return parsed
        for family, _, _, _, sockaddr in infos:
            if family in (socket.AF_INET, socket.AF_INET6) and sockaddr:
                addr_str = str(sockaddr[0]).split("%", 1)[0]
                resolved_ip = ipaddress.ip_address(addr_str)
                if _is_disallowed_ip(resolved_ip):
                    raise UnsafeURLError(
                        f"Host {host_lower!r} resolved to disallowed IP address: {resolved_ip}"
                    )
    return parsed


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Redirect handler that re-validates targets and strips credentials cross-origin."""

    def __init__(
        self,
        *,
        allow_http: bool = False,
        allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
        resolve_dns: bool = True,
    ) -> None:
        super().__init__()
        self._allow_http = allow_http
        self._allowed_hosts = allowed_hosts
        self._resolve_dns = resolve_dns

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old_parsed = urllib.parse.urlparse(req.full_url)
        resolved_newurl = urllib.parse.urljoin(req.full_url, newurl)
        new_parsed = urllib.parse.urlparse(resolved_newurl)

        if (old_parsed.scheme or "").lower() == "https" and (new_parsed.scheme or "").lower() != "https":
            raise UnsafeURLError(
                f"Blocked HTTPS-to-{(new_parsed.scheme or '').lower()!r} redirect downgrade"
            )

        validate_url(
            resolved_newurl,
            allow_http=self._allow_http,
            allowed_hosts=self._allowed_hosts,
            resolve_dns=self._resolve_dns,
        )

        new_req = super().redirect_request(req, fp, code, msg, headers, resolved_newurl)
        if new_req is None:
            return None

        if _origin_key(old_parsed) != _origin_key(new_parsed):
            for hdr_dict in (new_req.headers, new_req.unredirected_hdrs):
                for key in list(hdr_dict.keys()):
                    if key.lower() in _SENSITIVE_HEADERS:
                        del hdr_dict[key]
        return new_req


def build_safe_opener(
    *,
    ssl_context: ssl.SSLContext | None = None,
    allow_http: bool = False,
    allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
    resolve_dns: bool = True,
) -> urllib.request.OpenerDirector:
    """Build a dedicated OpenerDirector without file://, ftp://, or data: handlers."""
    opener = urllib.request.OpenerDirector()
    ctx = ssl_context or _SSL_CTX
    handlers: list[urllib.request.BaseHandler] = [
        urllib.request.ProxyHandler(),
        urllib.request.HTTPDefaultErrorHandler(),
        SafeRedirectHandler(
            allow_http=allow_http,
            allowed_hosts=allowed_hosts,
            resolve_dns=resolve_dns,
        ),
        urllib.request.HTTPSHandler(context=ctx),
        urllib.request.HTTPErrorProcessor(),
    ]
    if allow_http:
        handlers.append(urllib.request.HTTPHandler())
    for handler in handlers:
        opener.add_handler(handler)
    return opener


def read_response_bytes(resp: Any, max_bytes: int = DEFAULT_MAX_BYTES) -> bytes:
    """Read at most max_bytes from a response, raising ResponseTooLargeError if exceeded."""
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    try:
        data = resp.read(max_bytes + 1)
    except TypeError:
        data = resp.read()
    if len(data) > max_bytes:
        raise ResponseTooLargeError(f"Response body exceeded maximum limit of {max_bytes} bytes")
    return data


class _PooledHTTPResponse:
    """Context-managed HTTP response backed by a thread-local KeepAliveConnectionPool."""

    def __init__(
        self,
        resp: http.client.HTTPResponse,
        pool: KeepAliveConnectionPool,
        key: tuple[str, str, int, int],
        conn: http.client.HTTPConnection,
        url: str,
    ) -> None:
        self._resp = resp
        self._pool = pool
        self._key = key
        self._conn = conn
        self.url = url
        self.status = resp.status
        self.code = resp.status
        self.reason = resp.reason
        self.headers = resp.headers
        self._closed = False
        self._fully_read = False
        content_encoding = (resp.getheader("Content-Encoding") or "").lower()
        self._is_gzip = "gzip" in content_encoding
        self._decomp = zlib.decompressobj(16 + zlib.MAX_WBITS) if self._is_gzip else None
        self._gz_buf = bytearray()
        self._raw_eof = False

    def geturl(self) -> str:
        return self.url

    def info(self) -> Any:
        return self.headers

    def _read_gzip(self, size: int) -> bytes:
        assert self._decomp is not None
        if size < 0:
            chunks: list[bytes] = []
            if self._gz_buf:
                chunks.append(bytes(self._gz_buf))
                self._gz_buf.clear()
            if self._decomp.unconsumed_tail:
                chunks.append(self._decomp.decompress(self._decomp.unconsumed_tail))
            while not self._raw_eof:
                raw = self._resp.read(65536)
                if not raw:
                    self._raw_eof = True
                    break
                chunks.append(self._decomp.decompress(raw))
            chunks.append(self._decomp.flush())
            self._fully_read = True
            return b"".join(chunks)

        if size == 0:
            return b""

        while len(self._gz_buf) < size:
            need = size - len(self._gz_buf)
            if self._decomp.unconsumed_tail:
                self._gz_buf.extend(self._decomp.decompress(self._decomp.unconsumed_tail, need))
                continue
            if self._raw_eof:
                flushed = self._decomp.flush()
                if flushed:
                    self._gz_buf.extend(flushed)
                break
            raw = self._resp.read(65536)
            if not raw:
                self._raw_eof = True
                flushed = self._decomp.flush()
                if flushed:
                    self._gz_buf.extend(flushed)
                break
            self._gz_buf.extend(self._decomp.decompress(raw, need))

        out = bytes(self._gz_buf[:size])
        del self._gz_buf[:size]
        if self._raw_eof and not self._gz_buf and not self._decomp.unconsumed_tail:
            self._fully_read = True
        return out

    def read(self, size: int = -1) -> bytes:
        if self._is_gzip:
            return self._read_gzip(size)
        if size is None or size < 0:
            data = self._resp.read()
            self._fully_read = True
            return data
        data = self._resp.read(size)
        if self._resp.isclosed() or len(data) < size:
            self._fully_read = True
        return data

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        conn_hdr = (self._resp.getheader("Connection") or "").lower()
        reusable = self._fully_read and not self._resp.will_close and "close" not in conn_hdr
        try:
            self._resp.close()
        finally:
            if not reusable:
                self._pool._discard(self._key, self._conn)

    def __enter__(self) -> _PooledHTTPResponse:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        self.close()
        return False


class KeepAliveConnectionPool:
    """Thread-local HTTP/HTTPS keep-alive connection pool built on stdlib http.client."""

    def __init__(self, max_per_thread: int = 32) -> None:
        self._max_per_thread = max(1, int(max_per_thread))
        self._local = threading.local()

    def _conns(self) -> dict[tuple[str, str, int, int], http.client.HTTPConnection]:
        conns = getattr(self._local, "conns", None)
        if conns is None:
            conns = {}
            self._local.conns = conns
        return conns

    def _create_connection(
        self,
        scheme: str,
        host: str,
        port: int,
        timeout: float,
        ssl_context: ssl.SSLContext,
    ) -> http.client.HTTPConnection:
        if scheme == "https":
            return http.client.HTTPSConnection(host, port=port, timeout=timeout, context=ssl_context)
        return http.client.HTTPConnection(host, port=port, timeout=timeout)

    def _get_connection(
        self,
        key: tuple[str, str, int, int],
        scheme: str,
        host: str,
        port: int,
        timeout: float,
        ssl_context: ssl.SSLContext,
    ) -> tuple[http.client.HTTPConnection, bool]:
        conns = self._conns()
        existing = conns.get(key)
        if existing is not None:
            existing.timeout = timeout
            if existing.sock is not None:
                try:
                    existing.sock.settimeout(timeout)
                except OSError:
                    pass
            return existing, True
        if len(conns) >= self._max_per_thread:
            oldest_key = next(iter(conns))
            oldest_conn = conns.pop(oldest_key)
            try:
                oldest_conn.close()
            except Exception:
                pass
        conn = self._create_connection(scheme, host, port, timeout, ssl_context)
        conns[key] = conn
        return conn, False

    def _discard(
        self,
        key: tuple[str, str, int, int],
        conn: http.client.HTTPConnection,
    ) -> None:
        conns = self._conns()
        if conns.get(key) is conn:
            del conns[key]
        try:
            conn.close()
        except Exception:
            pass

    def close_thread_connections(self) -> None:
        conns = self._conns()
        for conn in list(conns.values()):
            try:
                conn.close()
            except Exception:
                pass
        conns.clear()

    def _send_with_reconnect(
        self,
        key: tuple[str, str, int, int],
        scheme: str,
        host: str,
        port: int,
        timeout: float,
        ssl_context: ssl.SSLContext,
        method: str,
        target: str,
        body: bytes | None,
        headers: dict[str, str],
    ) -> tuple[http.client.HTTPConnection, http.client.HTTPResponse]:
        conn, reused = self._get_connection(key, scheme, host, port, timeout, ssl_context)
        try:
            conn.request(method, target, body=body, headers=headers)
            resp = conn.getresponse()
            return conn, resp
        except _STALE_KEEPALIVE_ERRORS:
            self._discard(key, conn)
            if not reused:
                raise
            # Transparently reconnect once when a pooled keep-alive socket closed server-side
            fresh = self._create_connection(scheme, host, port, timeout, ssl_context)
            self._conns()[key] = fresh
            try:
                fresh.request(method, target, body=body, headers=headers)
                resp = fresh.getresponse()
                return fresh, resp
            except Exception:
                self._discard(key, fresh)
                raise
        except Exception:
            self._discard(key, conn)
            raise

    def open(
        self,
        req_or_url: str | urllib.request.Request,
        *,
        timeout: float = 25.0,
        ssl_context: ssl.SSLContext | None = None,
        allow_http: bool = False,
        allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
        resolve_dns: bool = True,
        max_redirects: int = 10,
    ) -> _PooledHTTPResponse:
        if isinstance(req_or_url, urllib.request.Request):
            current_url = req_or_url.full_url
            method = req_or_url.get_method()
            body = req_or_url.data if isinstance(req_or_url.data, (bytes, bytearray)) else None
            raw_headers: dict[str, str] = {}
            for k, v in req_or_url.header_items():
                raw_headers[k] = v
        else:
            current_url = req_or_url
            method = "GET"
            body = None
            raw_headers = {}

        ctx = ssl_context or _SSL_CTX
        headers = dict(raw_headers)

        for _ in range(max_redirects + 1):
            parsed = validate_url(
                current_url,
                allow_http=allow_http,
                allowed_hosts=allowed_hosts,
                resolve_dns=resolve_dns,
            )
            scheme = (parsed.scheme or "").lower()
            host = (parsed.hostname or "").lower().rstrip(".")
            port = parsed.port or (443 if scheme == "https" else 80)
            target = parsed.path or "/"
            if parsed.params:
                target = f"{target};{parsed.params}"
            if parsed.query:
                target = f"{target}?{parsed.query}"

            send_headers = dict(headers)
            lower_keys = {k.lower() for k in send_headers}
            if "connection" not in lower_keys:
                send_headers["Connection"] = "keep-alive"
            if "accept-encoding" not in lower_keys:
                send_headers["Accept-Encoding"] = "gzip"

            key = (scheme, host, port, id(ctx))
            conn, resp = self._send_with_reconnect(
                key, scheme, host, port, timeout, ctx, method, target, body, send_headers
            )

            status = resp.status
            location = resp.getheader("Location")
            if status in _REDIRECT_STATUSES and location:
                conn_hdr = (resp.getheader("Connection") or "").lower()
                try:
                    resp.read(65536)
                except Exception:
                    self._discard(key, conn)
                else:
                    reusable = resp.isclosed() and not resp.will_close and "close" not in conn_hdr
                    resp.close()
                    if not reusable:
                        self._discard(key, conn)

                resolved_newurl = urllib.parse.urljoin(current_url, location)
                new_parsed = urllib.parse.urlparse(resolved_newurl)
                if scheme == "https" and (new_parsed.scheme or "").lower() != "https":
                    raise UnsafeURLError(
                        f"Blocked HTTPS-to-{(new_parsed.scheme or '').lower()!r} redirect downgrade"
                    )
                validate_url(
                    resolved_newurl,
                    allow_http=allow_http,
                    allowed_hosts=allowed_hosts,
                    resolve_dns=resolve_dns,
                )
                if _origin_key(parsed) != _origin_key(new_parsed):
                    for k in list(headers.keys()):
                        if k.lower() in _SENSITIVE_HEADERS:
                            del headers[k]
                if status in (301, 302, 303) and method not in ("GET", "HEAD"):
                    method = "GET"
                    body = None
                    for k in list(headers.keys()):
                        if k.lower() in ("content-length", "content-type"):
                            del headers[k]
                current_url = resolved_newurl
                continue

            if status >= 400:
                conn_hdr = (resp.getheader("Connection") or "").lower()
                try:
                    err_body = resp.read(65536)
                except Exception:
                    err_body = b""
                    self._discard(key, conn)
                else:
                    reusable = resp.isclosed() and not resp.will_close and "close" not in conn_hdr
                    resp.close()
                    if not reusable:
                        self._discard(key, conn)
                raise urllib.error.HTTPError(
                    current_url,
                    status,
                    resp.reason,
                    resp.headers,
                    io.BytesIO(err_body),
                )

            return _PooledHTTPResponse(resp, self, key, conn, current_url)

        raise urllib.error.HTTPError(
            current_url,
            310,
            "Too many redirects",
            http.client.HTTPMessage(),
            io.BytesIO(b""),
        )


_CONNECTION_POOL = KeepAliveConnectionPool()


def close_pooled_connections() -> None:
    """Close all keep-alive connections cached for the current thread."""
    _CONNECTION_POOL.close_thread_connections()


def safe_urlopen(
    req_or_url: str | urllib.request.Request,
    *,
    timeout: float = 25.0,
    ssl_context: ssl.SSLContext | None = None,
    allow_http: bool = False,
    allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
    resolve_dns: bool = True,
) -> Any:
    """Validate URL and open via the keep-alive pool (delegating when urlopen is mocked)."""
    url = req_or_url.full_url if isinstance(req_or_url, urllib.request.Request) else req_or_url
    is_mocked = urllib.request.urlopen is not _ORIG_URLOPEN
    if is_mocked:
        validate_url(
            url,
            allow_http=allow_http,
            allowed_hosts=allowed_hosts,
            resolve_dns=False,
        )
        ctx = ssl_context or _SSL_CTX
        return urllib.request.urlopen(req_or_url, timeout=timeout, context=ctx)
    parsed = validate_url(
        url,
        allow_http=allow_http,
        allowed_hosts=allowed_hosts,
        resolve_dns=resolve_dns,
    )
    proxies = urllib.request.getproxies()
    if proxies.get((parsed.scheme or "").lower()):
        opener = build_safe_opener(
            ssl_context=ssl_context,
            allow_http=allow_http,
            allowed_hosts=allowed_hosts,
            resolve_dns=resolve_dns,
        )
        return opener.open(req_or_url, timeout=timeout)
    return _CONNECTION_POOL.open(
        req_or_url,
        timeout=timeout,
        ssl_context=ssl_context,
        allow_http=allow_http,
        allowed_hosts=allowed_hosts,
        resolve_dns=resolve_dns,
    )


class HostRateLimiter:
    """Thread-safe per-host minimum-interval rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._next_allowed: dict[str, float] = {}

    def wait(self, url_or_host: str, min_interval: float = 0.2) -> None:
        if min_interval <= 0:
            return
        parsed = urllib.parse.urlparse(url_or_host)
        host = (parsed.netloc or url_or_host).lower()
        with self._lock:
            now = time.monotonic()
            target = max(now, self._next_allowed.get(host, 0.0))
            sleep_for = target - now
            self._next_allowed[host] = target + min_interval
        if sleep_for > 0:
            time.sleep(sleep_for)


def _retry_delay_from_headers(err: urllib.error.HTTPError, attempt: int) -> float:
    retry_after = err.headers.get("Retry-After") if err.headers else None
    if retry_after:
        try:
            return min(60.0, max(0.2, float(retry_after.strip())))
        except ValueError:
            pass
    reset = err.headers.get("X-RateLimit-Reset") if err.headers else None
    if reset:
        try:
            delta = float(reset.strip()) - time.time()
            if 0 < delta <= 60.0:
                return delta + 0.5
        except ValueError:
            pass
    base = min(30.0, 1.5 * (2 ** attempt))
    return base + random.uniform(0.05, 0.35)


def http_fetch_bytes(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: float = 25.0,
    retries: int = 4,
    rate_limiter: HostRateLimiter | None = None,
    min_interval: float = 0.0,
    user_agent: str = DEFAULT_USER_AGENT,
    max_bytes: int = DEFAULT_MAX_BYTES,
    allow_http: bool = False,
    allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
) -> bytes | None:
    """Fetch raw bytes with retry/backoff, Retry-After support, and fast 404 exit."""
    req_headers = {
        "User-Agent": user_agent,
        "Accept": "application/json, text/plain, */*",
    }
    if headers:
        req_headers.update(headers)

    for attempt in range(max(1, retries + 1)):
        if rate_limiter is not None and min_interval > 0:
            rate_limiter.wait(url, min_interval)
        req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
        try:
            with safe_urlopen(
                req,
                timeout=timeout,
                ssl_context=_SSL_CTX,
                allow_http=allow_http,
                allowed_hosts=allowed_hosts,
            ) as resp:
                return read_response_bytes(resp, max_bytes=max_bytes)
        except UnsafeURLError:
            return None
        except urllib.error.HTTPError as e:
            code = e.code
            if code in (400, 401, 404, 410, 451):
                return None
            if code in (403, 429, 500, 502, 503, 504):
                if code == 403 and e.headers:
                    rem = e.headers.get("X-RateLimit-Remaining")
                    ra = e.headers.get("Retry-After")
                    if rem not in ("0", "0.0") and not ra:
                        return None
                if attempt >= retries:
                    return None
                time.sleep(_retry_delay_from_headers(e, attempt))
                continue
            return None
        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionResetError,
            http.client.IncompleteRead,
            OSError,
        ):
            if attempt >= retries:
                return None
            time.sleep(min(20.0, 0.8 * (2 ** attempt)) + random.uniform(0.05, 0.25))
    return None


def http_fetch_text(
    url: str,
    *,
    encoding: str = "utf-8",
    **kwargs: Any,
) -> str | None:
    raw = http_fetch_bytes(url, **kwargs)
    if raw is None:
        return None
    return raw.decode(encoding, errors="replace")


def http_fetch_json(url: str, **kwargs: Any) -> Any | None:
    txt = http_fetch_text(url, **kwargs)
    if txt is None:
        return None
    try:
        return json.loads(txt)
    except (json.JSONDecodeError, ValueError):
        return None


def http_post_json(
    url: str,
    payload: Any,
    *,
    headers: dict[str, str] | None = None,
    **kwargs: Any,
) -> Any | None:
    body = json.dumps(payload).encode("utf-8")
    merged_headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        merged_headers.update(headers)
    return http_fetch_json(url, method="POST", headers=merged_headers, body=body, **kwargs)


def write_json_atomic(
    path: Path,
    data: Any,
    *,
    compact: bool = False,
    indent: int | None = None,
) -> None:
    """Serialize JSON safely to a sibling temp file and atomically replace path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}.{threading.get_ident()}")
    try:
        text = (
            json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            if compact
            else json.dumps(data, ensure_ascii=False, indent=indent)
        )
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise


class ConnectorHealthTracker:
    """Thread-safe recorder for per-connector status, counts, and latency."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, dict[str, Any]] = {}

    def record(
        self,
        name: str,
        status: str,
        records: int,
        elapsed_s: float,
        error: str = "",
    ) -> None:
        entry = {
            "name": name,
            "status": status,
            "records": int(records),
            "elapsed_s": round(float(elapsed_s), 3),
            "error": str(error or ""),
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        with self._lock:
            self._records[name] = entry

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "connectors": dict(sorted(self._records.items())),
            }

    def flush(self, path: Path) -> None:
        write_json_atomic(path, self.snapshot(), indent=2)
