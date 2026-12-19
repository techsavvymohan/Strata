# -*- coding: utf-8 -*-
"""
Shared High-Speed HTTP Client for LeadFinder AI.
Solves free public API throttling with 4 zero-cost layers:
  1. L1 in-memory + L2 persistent SQLite WAL cache (survives restarts; stale-if-error fallback)
  2. Per-host thread-safe rate pacer (prevents self-inflicted 429s)
  3. Per-host circuit breakers honoring HTTP 429 Retry-After headers
  4. Multi-mirror Overpass failover pool validating JSON payloads (skips 502/HTML error mirrors)
"""

import os
import json
import time
import random
import sqlite3
import threading
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:132.0) Gecko/20100101 Firefox/132.0",
]

# Ordered with fastest verified healthy JSON mirror first
OVERPASS_MIRRORS: List[str] = [
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

# Minimum gap (seconds) between consecutive requests to the same host
_HOST_MIN_INTERVAL: Dict[str, float] = {
    "nominatim.openstreetmap.org": 1.05,  # Official OSM policy: max 1 req/sec
    "photon.komoot.io": 0.25,
    "overpass.private.coffee": 0.40,
    "overpass-api.de": 0.60,
    "lz4.overpass-api.de": 0.60,
    "z.overpass-api.de": 0.60,
    "overpass.kumi.systems": 0.60,
}

# Shared pooled HTTP session
_SESSION = requests.Session()
_ADAPTER = HTTPAdapter(pool_connections=40, pool_maxsize=80, max_retries=0)
_SESSION.mount("https://", _ADAPTER)
_SESSION.mount("http://", _ADAPTER)

_LOCK = threading.Lock()
_PACER_LOCK = threading.Lock()
_HOST_DOWN_UNTIL: Dict[str, float] = {}
_HOST_NEXT_OK: Dict[str, float] = {}
_RESPONSE_CACHE: Dict[str, Tuple[float, Any]] = {}  # key -> (fresh_until, data)
_INFLIGHT_EVENTS: Dict[str, threading.Event] = {}
_LAST_GOOD_OVERPASS: str = OVERPASS_MIRRORS[0]

_MAX_CACHE_ENTRIES = 2500
_STALE_MAX_AGE_SECONDS = 7 * 24 * 3600.0  # Serve stale real data up to 7 days if upstream is down

# Telemetry counters
CACHE_STATS: Dict[str, int] = {
    "mem_hits": 0,
    "disk_hits": 0,
    "stale_fallbacks": 0,
    "network_calls": 0,
    "mirror_failovers": 0,
}

# ── Persistent L2 SQLite Cache (stores ONLY public geo/registry API JSON) ───
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE_DIR = os.path.join(_PROJECT_ROOT, ".cache")
_CACHE_DB_PATH = os.path.join(_CACHE_DIR, "api_cache.sqlite")
_DB_LOCK = threading.Lock()
_DB_CONN: Optional[sqlite3.Connection] = None


def _get_db() -> Optional[sqlite3.Connection]:
    global _DB_CONN
    if _DB_CONN is not None:
        return _DB_CONN
    with _DB_LOCK:
        if _DB_CONN is not None:
            return _DB_CONN
        try:
            os.makedirs(_CACHE_DIR, exist_ok=True)
            conn = sqlite3.connect(_CACHE_DB_PATH, check_same_thread=False, timeout=5.0)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS api_cache ("
                "key TEXT PRIMARY KEY, "
                "payload TEXT NOT NULL, "
                "created_at REAL NOT NULL, "
                "fresh_until REAL NOT NULL)"
            )
            conn.commit()
            _DB_CONN = conn
        except Exception:
            return None
    return _DB_CONN


def _disk_get(key: str, allow_stale: bool = False) -> Tuple[bool, bool, Any]:
    """Returns (found, is_fresh, value)."""
    conn = _get_db()
    if conn is None:
        return False, False, None
    try:
        with _DB_LOCK:
            row = conn.execute(
                "SELECT payload, created_at, fresh_until FROM api_cache WHERE key = ?",
                (key,),
            ).fetchone()
        if not row:
            return False, False, None
        payload_str, created_at, fresh_until = row
        now = time.time()
        is_fresh = now <= fresh_until
        if not is_fresh and (not allow_stale or (now - created_at) > _STALE_MAX_AGE_SECONDS):
            return False, False, None
        return True, is_fresh, json.loads(payload_str)
    except Exception:
        return False, False, None


def _disk_set(key: str, value: Any, ttl_seconds: float) -> None:
    if value is None:
        return
    conn = _get_db()
    if conn is None:
        return
    try:
        now = time.time()
        payload = json.dumps(value, ensure_ascii=False)
        with _DB_LOCK:
            conn.execute(
                "INSERT OR REPLACE INTO api_cache (key, payload, created_at, fresh_until) VALUES (?, ?, ?, ?)",
                (key, payload, now, now + ttl_seconds),
            )
            conn.commit()
    except Exception:
        pass


def get_cache_stats() -> Dict[str, int]:
    return dict(CACHE_STATS)


def get_random_ua() -> str:
    return random.choice(USER_AGENTS)


def _extract_host(url_or_host: str) -> str:
    if "://" in url_or_host:
        return (urlparse(url_or_host).hostname or "").lower()
    return url_or_host.lower()


def is_host_available(url_or_host: str) -> bool:
    """Returns False if the host is currently in circuit-breaker cooldown."""
    host = _extract_host(url_or_host)
    if not host:
        return True
    return time.time() >= _HOST_DOWN_UNTIL.get(host, 0.0)


def mark_host_down(url_or_host: str, cooldown_seconds: float = 20.0) -> None:
    """Trips the global circuit breaker for a host so all adapters skip it immediately."""
    host = _extract_host(url_or_host)
    if not host:
        return
    with _LOCK:
        _HOST_DOWN_UNTIL[host] = time.time() + max(1.0, cooldown_seconds)


def reset_host_breaker(url_or_host: str) -> None:
    host = _extract_host(url_or_host)
    if not host:
        return
    with _LOCK:
        _HOST_DOWN_UNTIL.pop(host, None)


def _parse_retry_after(resp: requests.Response, default_seconds: float) -> float:
    ra = resp.headers.get("Retry-After", "").strip()
    if ra.isdigit():
        return min(max(float(ra), 5.0), 120.0)
    return default_seconds


def _pace_host(url: str) -> None:
    """Thread-safe minimum interval spacing per host to prevent self-inflicted 429s."""
    host = _extract_host(url)
    min_gap = _HOST_MIN_INTERVAL.get(host, 0.0)
    if min_gap <= 0:
        return
    wait_for = 0.0
    with _PACER_LOCK:
        now = time.time()
        next_ok = _HOST_NEXT_OK.get(host, now)
        if next_ok > now:
            # Cap wait so a burst doesn't stall a request forever
            wait_for = min(next_ok - now, 2.2)
            _HOST_NEXT_OK[host] = max(next_ok, now) + min_gap
        else:
            _HOST_NEXT_OK[host] = now + min_gap
    if wait_for > 0:
        time.sleep(wait_for)


def _mem_get(key: str, allow_stale: bool = False) -> Tuple[bool, bool, Any]:
    now = time.time()
    entry = _RESPONSE_CACHE.get(key)
    if entry is None:
        return False, False, None
    fresh_until, value = entry
    if now <= fresh_until:
        return True, True, value
    if allow_stale:
        return True, False, value
    return False, False, None


def _mem_set(key: str, value: Any, ttl_seconds: float) -> None:
    with _LOCK:
        if len(_RESPONSE_CACHE) >= _MAX_CACHE_ENTRIES:
            now = time.time()
            expired = [k for k, (exp, _) in _RESPONSE_CACHE.items() if now > exp]
            for k in expired:
                _RESPONSE_CACHE.pop(k, None)
            if len(_RESPONSE_CACHE) >= _MAX_CACHE_ENTRIES:
                for k in list(_RESPONSE_CACHE.keys())[: _MAX_CACHE_ENTRIES // 4]:
                    _RESPONSE_CACHE.pop(k, None)
        _RESPONSE_CACHE[key] = (time.time() + ttl_seconds, value)


def _cache_lookup(key: str) -> Tuple[bool, Any]:
    """L1 memory -> L2 disk lookup for fresh entries."""
    hit, fresh, val = _mem_get(key, allow_stale=False)
    if hit and fresh:
        CACHE_STATS["mem_hits"] += 1
        return True, val
    dhit, dfresh, dval = _disk_get(key, allow_stale=False)
    if dhit and dfresh:
        CACHE_STATS["disk_hits"] += 1
        _mem_set(key, dval, 300.0)
        return True, dval
    return False, None


def _stale_lookup(key: str) -> Tuple[bool, Any]:
    """Fallback to stale real data (never fabricated) when upstream is throttled/down."""
    hit, _, val = _mem_get(key, allow_stale=True)
    if hit and val:
        CACHE_STATS["stale_fallbacks"] += 1
        return True, val
    dhit, _, dval = _disk_get(key, allow_stale=True)
    if dhit and dval:
        CACHE_STATS["stale_fallbacks"] += 1
        return True, dval
    return False, None


def get_json(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: Tuple[float, float] = (1.0, 2.5),
    cache_ttl: float = 0.0,
    host_cooldown: float = 20.0,
    persist_cache: bool = False,
) -> Optional[Any]:
    """
    Pooled HTTP GET returning parsed JSON with L1+L2 caching, single-flight dedup,
    per-host rate pacing, Retry-After circuit breaking, and stale-if-error fallback.
    """
    cache_key = f"json:{url}"
    if cache_ttl > 0:
        hit, val = _cache_lookup(cache_key)
        if hit:
            return val

    if not is_host_available(url):
        if cache_ttl > 0:
            shit, sval = _stale_lookup(cache_key)
            if shit:
                return sval
        return None

    is_leader = False
    event = None
    if cache_ttl > 0:
        with _LOCK:
            existing = _INFLIGHT_EVENTS.get(cache_key)
            if existing is not None:
                event = existing
            else:
                event = threading.Event()
                _INFLIGHT_EVENTS[cache_key] = event
                is_leader = True
        if not is_leader and event is not None:
            event.wait(timeout=sum(timeout) + 2.5)
            hit, val = _cache_lookup(cache_key)
            if hit:
                return val
            shit, sval = _stale_lookup(cache_key)
            return sval if shit else None

    result: Optional[Any] = None
    got_live = False
    try:
        _pace_host(url)
        CACHE_STATS["network_calls"] += 1
        hdrs = {"User-Agent": get_random_ua(), "Accept": "application/json"}
        if headers:
            hdrs.update(headers)
        r = _SESSION.get(url, headers=hdrs, timeout=timeout)
        if r.status_code == 200:
            result = r.json()
            got_live = True
            if cache_ttl > 0 and result is not None:
                # Only persist non-empty responses to disk so transient empty hits never poison cache
                is_non_empty = (isinstance(result, list) and len(result) > 0) or (
                    isinstance(result, dict) and bool(result.get("features") or result.get("elements") or result.get("results") or result.get("items") or result.get("cik") or result.get("name") or len(result) > 2)
                )
                if is_non_empty:
                    _mem_set(cache_key, result, min(cache_ttl, 3600.0))
                    if persist_cache:
                        _disk_set(cache_key, result, cache_ttl)
        elif r.status_code in (429, 502, 503, 504):
            cd = _parse_retry_after(r, host_cooldown) if r.status_code == 429 else host_cooldown
            mark_host_down(url, cooldown_seconds=cd)
    except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        mark_host_down(url, cooldown_seconds=host_cooldown)
    except Exception:
        pass
    finally:
        if is_leader and event is not None:
            with _LOCK:
                _INFLIGHT_EVENTS.pop(cache_key, None)
            event.set()

    if not got_live and cache_ttl > 0:
        shit, sval = _stale_lookup(cache_key)
        if shit:
            return sval
    return result


def get_text(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: Tuple[float, float] = (1.5, 3.5),
    verify: bool = True,
    host_cooldown: float = 0.0,
) -> str:
    """Pooled HTTP GET returning response text."""
    if host_cooldown > 0 and not is_host_available(url):
        return ""
    try:
        _pace_host(url)
        CACHE_STATS["network_calls"] += 1
        hdrs = {"User-Agent": get_random_ua()}
        if headers:
            hdrs.update(headers)
        r = _SESSION.get(url, headers=hdrs, timeout=timeout, verify=verify, allow_redirects=True)
        if r.status_code == 200:
            return r.text or ""
        if host_cooldown > 0 and r.status_code in (429, 502, 503, 504):
            cd = _parse_retry_after(r, host_cooldown) if r.status_code == 429 else host_cooldown
            mark_host_down(url, cooldown_seconds=cd)
    except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        if host_cooldown > 0:
            mark_host_down(url, cooldown_seconds=host_cooldown)
    except Exception:
        pass
    return ""


def post_json(
    url: str,
    data: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: Tuple[float, float] = (1.5, 4.5),
    cache_key: str = "",
    cache_ttl: float = 0.0,
    host_cooldown: float = 25.0,
    persist_cache: bool = False,
) -> Optional[Any]:
    """Pooled HTTP POST returning validated JSON with caching, pacing & stale fallback."""
    full_key = f"post:{cache_key}" if cache_key else ""
    if full_key and cache_ttl > 0:
        hit, val = _cache_lookup(full_key)
        if hit:
            return val
    if not is_host_available(url):
        if full_key and cache_ttl > 0:
            shit, sval = _stale_lookup(full_key)
            if shit:
                return sval
        return None
    try:
        _pace_host(url)
        CACHE_STATS["network_calls"] += 1
        hdrs = {"User-Agent": get_random_ua(), "Accept": "application/json"}
        if headers:
            hdrs.update(headers)
        r = _SESSION.post(url, data=data, headers=hdrs, timeout=timeout)
        if r.status_code == 200:
            val = r.json()  # Raises ValueError if server returned HTTP 200 HTML/XML error page
            if isinstance(val, (dict, list)):
                if full_key and cache_ttl > 0:
                    _mem_set(full_key, val, min(cache_ttl, 3600.0))
                    if persist_cache:
                        _disk_set(full_key, val, cache_ttl)
                return val
        if r.status_code in (429, 502, 503, 504):
            cd = _parse_retry_after(r, host_cooldown) if r.status_code == 429 else host_cooldown
            mark_host_down(url, cooldown_seconds=cd)
    except ValueError:
        # HTTP 200 non-JSON (e.g. XML/HTML error page from overloaded mirror)
        mark_host_down(url, cooldown_seconds=host_cooldown)
    except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        mark_host_down(url, cooldown_seconds=host_cooldown)
    except Exception:
        pass
    if full_key and cache_ttl > 0:
        shit, sval = _stale_lookup(full_key)
        if shit:
            return sval
    return None


def overpass_query(
    op_query: str,
    cache_key: str,
    cache_ttl: float = 86400.0,
    timeout: Tuple[float, float] = (1.5, 4.0),
) -> Optional[Dict[str, Any]]:
    """
    Runs an Overpass QL query across multiple free public mirrors with:
      - L1 memory + L2 persistent SQLite cache (24h fresh, 7d stale-if-error)
      - Sticky last-healthy mirror ordering
      - Automatic failover past 429 / 502 / 504 / HTTP-200-XML error mirrors
    """
    global _LAST_GOOD_OVERPASS
    full_key = f"overpass:{cache_key}"
    hit, val = _cache_lookup(full_key)
    if hit and isinstance(val, dict):
        return val

    ordered = [_LAST_GOOD_OVERPASS] + [m for m in OVERPASS_MIRRORS if m != _LAST_GOOD_OVERPASS]
    attempts = 0
    for mirror in ordered:
        if not is_host_available(mirror):
            continue
        attempts += 1
        data = post_json(
            mirror,
            data={"data": op_query},
            headers={"User-Agent": "LeadFinder-AI/3.0 (open-data-b2b-research)"},
            timeout=timeout,
            cache_key="",  # Cache once under unified full_key below
            cache_ttl=0.0,
            host_cooldown=30.0,
        )
        if isinstance(data, dict) and "elements" in data:
            _LAST_GOOD_OVERPASS = mirror
            if data.get("elements"):
                _mem_set(full_key, data, min(cache_ttl, 3600.0))
                _disk_set(full_key, data, cache_ttl)
            return data
        CACHE_STATS["mirror_failovers"] += 1
        if attempts >= 3:
            break

    shit, sval = _stale_lookup(full_key)
    if shit and isinstance(sval, dict):
        return sval
    return None


def photon_search(query: str, limit: int = 40, osm_tag: str = "") -> List[dict]:
    """
    Single-flight, paced, persistently cached Photon geocoder search shared across ALL adapters.
    Always fetches canonical limit=50 and slices locally so different adapters share 1 cache key!
    """
    q = (query or "").strip()
    if not q:
        return []
    lim = min(max(int(limit), 1), 60)
    url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(q)}&limit=50"
    if osm_tag:
        url += f"&osm_tag={urllib.parse.quote(osm_tag)}"
    data = get_json(url, timeout=(1.0, 2.5), cache_ttl=86400.0, host_cooldown=20.0, persist_cache=True)
    if isinstance(data, dict):
        return (data.get("features", []) or [])[:lim]
    return []


def nominatim_search(
    query: str,
    country_code: str = "",
    limit: int = 30,
    extratags: bool = True,
) -> List[dict]:
    """
    Single-flight, policy-paced (1 req/sec), persistently cached OSM Nominatim search.
    Always fetches canonical limit=30 and slices locally so different adapters share 1 cache key!
    """
    q = (query or "").strip()
    if not q:
        return []
    lim = min(max(int(limit), 1), 40)
    url = (
        f"https://nominatim.openstreetmap.org/search"
        f"?q={urllib.parse.quote(q)}&format=jsonv2&addressdetails=1"
        f"{'&extratags=1' if extratags else ''}&limit=30"
    )
    cc = (country_code or "").lower()
    if cc == "uk":
        cc = "gb"
    if cc and cc != "global":
        url += f"&countrycodes={cc}"
    data = get_json(
        url,
        headers={"User-Agent": "LeadFinder-AI/3.0 (open-data-b2b-research)"},
        timeout=(1.2, 3.0),
        cache_ttl=86400.0,
        host_cooldown=25.0,
        persist_cache=True,
    )
    return data[:lim] if isinstance(data, list) else []
