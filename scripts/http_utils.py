"""
Shared resilient HTTP fetch, per-host rate limiter, atomic JSON I/O, and
connector health telemetry for OpenChemIndex (Python 3.12 stdlib only).
"""

from __future__ import annotations

import http.client
import json
import os
import random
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
_SSL_CTX = ssl.create_default_context()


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
            with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
                return resp.read()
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
