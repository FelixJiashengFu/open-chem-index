"""
Shared resilient HTTP fetch, per-host rate limiter, atomic JSON I/O, and
connector health telemetry for OpenChemIndex (Python 3.12 stdlib only).
"""

from __future__ import annotations

import http.client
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


def safe_urlopen(
    req_or_url: str | urllib.request.Request,
    *,
    timeout: float = 25.0,
    ssl_context: ssl.SSLContext | None = None,
    allow_http: bool = False,
    allowed_hosts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
    resolve_dns: bool = True,
) -> Any:
    """Validate URL and open via the hardened opener (delegating when urlopen is mocked)."""
    url = req_or_url.full_url if isinstance(req_or_url, urllib.request.Request) else req_or_url
    is_mocked = urllib.request.urlopen is not _ORIG_URLOPEN
    validate_url(
        url,
        allow_http=allow_http,
        allowed_hosts=allowed_hosts,
        resolve_dns=(resolve_dns and not is_mocked),
    )
    if is_mocked:
        ctx = ssl_context or _SSL_CTX
        return urllib.request.urlopen(req_or_url, timeout=timeout, context=ctx)
    opener = build_safe_opener(
        ssl_context=ssl_context,
        allow_http=allow_http,
        allowed_hosts=allowed_hosts,
        resolve_dns=resolve_dns,
    )
    return opener.open(req_or_url, timeout=timeout)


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
