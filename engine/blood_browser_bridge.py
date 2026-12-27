# -*- coding: utf-8 -*-
"""
Blood Browser Bridge for Strata.
Integrates context-dot-dev/blood-browser (single-file JS-capable headless browser,
zero Chromium, ~20ms launch, ~29MB crawl footprint) in two seamless modes:
  1. HTTP Server Mode (when BLOOD_BROWSER_URL or local :9222 responds — WSL/Docker/Linux)
  2. Native CLI Mode (auto-detects .tools/blood-browser.exe or `blood-browser` in PATH)

Provides:
  - render_page(): multi-output render (html, markdown, text, data via --script)
  - render_for_lead_enrichment(): 1-shot JS DOM intelligence (mailto/tel/wa.me, JSON-LD,
    runtime pixels window.fbq/gtag/dataLayer, dynamic contact/team/careers links)
  - fetch_markdown(): clean JS-rendered Markdown (replaces slow/rate-limited r.jina.ai)
  - extract_links(): dynamic SPA navigation links
  - take_screenshot_jpeg(): cached visual website audit snapshot (~400ms on Windows)
  - get_status(): live telemetry for /api/stats & Source Health Inspector
"""

import os
import re
import json
import time
import shutil
import hashlib
import tempfile
import threading
import subprocess
from typing import Any, Dict, List, Optional, Tuple

import requests

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SHOT_CACHE_DIR = os.path.join(_PROJECT_ROOT, ".cache", "bb_shots")
_SHOT_CACHE_TTL = 24 * 3600.0

# 1-shot JS extraction script executed inside Blood Browser after page scripts settle
_ENRICHMENT_JS = """JSON.stringify((function(){
  try {
    var anchors = Array.from(document.querySelectorAll('a[href]'));
    var mailto = [], tel = [], wa = [], contactLinks = [], hiringLinks = [], socials = {instagram:'',facebook:'',linkedin:''};
    var contactRe = /(contact|kontakt|impressum|imprint|about|team|ueber|over-ons|colofon|mentions|aviso|contatti|chi-siamo|yhtey|ota-yhtey|contacto|propos)/i;
    var hireRe = /(career|careers|jobs|hiring|stellen|karriere|join-us|join|vacanc|emploi|empleo|lavora)/i;
    for (var i = 0; i < anchors.length && i < 400; i++) {
      var h = String(anchors[i].getAttribute('href') || '').trim();
      var full = String(anchors[i].href || h);
      var t = String(anchors[i].textContent || '').trim().toLowerCase();
      if (/^mailto:/i.test(h)) mailto.push(h.replace(/^mailto:/i,'').split('?')[0]);
      else if (/^tel:/i.test(h)) tel.push(h.replace(/^tel:/i,''));
      else if (/wa\\.me\\/|api\\.whatsapp\\.com/i.test(full)) wa.push(full);
      else {
        if (/instagram\\.com\\//i.test(full) && !socials.instagram) socials.instagram = full;
        if (/facebook\\.com\\//i.test(full) && !socials.facebook) socials.facebook = full;
        if (/linkedin\\.com\\/(company|in)\\//i.test(full) && !socials.linkedin) socials.linkedin = full;
        if (full.indexOf(location.hostname) !== -1) {
          if (contactRe.test(full) || contactRe.test(t)) contactLinks.push(full);
          if (hireRe.test(full) || hireRe.test(t)) hiringLinks.push(full);
        }
      }
    }
    var ld = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(function(s){ return (s.textContent || '').slice(0, 6000); }).slice(0, 6);
    var runtime = {
      fb_pixel: typeof window.fbq === 'function' || !!window._fbq,
      google_tag: typeof window.gtag === 'function' || Array.isArray(window.dataLayer) && window.dataLayer.length > 0,
      hotjar: typeof window.hj === 'function',
      intercom: !!window.Intercom || !!window.intercomSettings,
      shopify: !!window.Shopify,
      calendly: !!window.Calendly,
      hubspot: !!window._hsq || !!window.HubSpotConversations,
      crisp: !!window.$crisp,
      tawk: !!window.Tawk_API,
      has_viewport: !!document.querySelector('meta[name="viewport"]'),
      has_form: document.querySelectorAll('form').length > 0,
      is_https: location.protocol === 'https:',
      text_len: (document.body ? (document.body.innerText || '').length : 0)
    };
    return {
      title: document.title || '',
      final_url: location.href || '',
      mailto: mailto.slice(0, 15),
      tel: tel.slice(0, 15),
      wa: wa.slice(0, 5),
      contact_links: Array.from(new Set(contactLinks)).slice(0, 8),
      hiring_links: Array.from(new Set(hiringLinks)).slice(0, 4),
      socials: socials,
      json_ld: ld,
      runtime: runtime
    };
  } catch (e) {
    return { error: String(e) };
  }
})())"""

_SPA_MARKERS = (
    'id="root"', "id='root'",
    'id="__next"', "id='__next'",
    'id="__nuxt"', "id='__nuxt'",
    'id="app"', "id='app'",
    "enable javascript",
    "you need to enable javascript",
    "window.__initial_state__",
    "__next_data__",
    "data-reactroot",
)


def looks_like_spa_or_thin(html: str) -> bool:
    """Detect JS-heavy SPAs or thin HTML shells where real JS rendering adds value."""
    if not html:
        return True
    low = html.lower()
    if len(html) < 2200:
        return True
    if any(m in low for m in _SPA_MARKERS):
        # Check visible text stripped of scripts/styles
        stripped = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
        stripped = re.sub(r"<[^>]+>", " ", stripped)
        if len(stripped.strip()) < 600:
            return True
    return False


class BloodBrowserBridge:
    """Dual-mode Blood Browser engine bridge (HTTP server or native CLI)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._cli_sem = threading.BoundedSemaphore(value=2)
        self._binary = self._find_binary()
        self._server_url = (os.environ.get("BLOOD_BROWSER_URL") or "").strip().rstrip("/")
        self._server_token = (os.environ.get("BLOOD_BROWSER_TOKEN") or "").strip()
        self._version: str = ""
        self._version_checked = False
        self._down_until: float = 0.0
        self._stats: Dict[str, Any] = {
            "renders": 0,
            "markdown_calls": 0,
            "screenshots": 0,
            "screenshot_cache_hits": 0,
            "failures": 0,
            "total_ms": 0.0,
            "last_error": "",
        }

    def _find_binary(self) -> Optional[str]:
        env_bin = (os.environ.get("BLOOD_BROWSER_BIN") or "").strip()
        if env_bin and os.path.isfile(env_bin):
            return env_bin
        candidates = [
            os.path.join(_PROJECT_ROOT, ".tools", "blood-browser.exe"),
            os.path.join(_PROJECT_ROOT, ".tools", "blood-browser"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "blood-browser", "blood-browser.exe"),
            shutil.which("blood-browser") or "",
        ]
        for path in candidates:
            if path and os.path.isfile(path):
                return path
        return None

    def _http_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._server_token:
            headers["Authorization"] = f"Bearer {self._server_token}"
        return headers

    def _detect_mode(self) -> str:
        if self._server_url:
            return "http"
        if self._binary:
            return "cli"
        return "unavailable"

    def is_available(self) -> bool:
        if time.time() < self._down_until:
            return False
        return self._detect_mode() != "unavailable"

    def get_version(self) -> str:
        if self._version_checked:
            return self._version
        self._version_checked = True
        if self._binary:
            try:
                p = subprocess.run(
                    [self._binary, "version"],
                    capture_output=True, text=True, timeout=5,
                )
                if p.returncode == 0:
                    self._version = (p.stdout or "").strip()
            except Exception:
                self._version = ""
        elif self._server_url:
            self._version = "http-server"
        return self._version

    def _record_ok(self, elapsed_ms: float, kind: str = "renders"):
        with self._lock:
            self._stats[kind] = self._stats.get(kind, 0) + 1
            self._stats["total_ms"] += elapsed_ms
            self._stats["last_error"] = ""

    def _record_err(self, msg: str):
        with self._lock:
            self._stats["failures"] += 1
            self._stats["last_error"] = str(msg)[:240]

    def get_status(self) -> Dict[str, Any]:
        mode = self._detect_mode()
        ver = self.get_version() if mode != "unavailable" else ""
        with self._lock:
            calls = self._stats["renders"] + self._stats["markdown_calls"] + self._stats["screenshots"]
            avg_ms = round(self._stats["total_ms"] / calls, 1) if calls else 0.0
            return {
                "available": self.is_available(),
                "mode": mode,
                "binary": os.path.basename(self._binary) if self._binary else "",
                "server_url": self._server_url,
                "version": ver,
                "renders": self._stats["renders"],
                "markdown_calls": self._stats["markdown_calls"],
                "screenshots": self._stats["screenshots"],
                "screenshot_cache_hits": self._stats["screenshot_cache_hits"],
                "failures": self._stats["failures"],
                "avg_ms": avg_ms,
                "last_error": self._stats["last_error"],
            }

    def _run_cli(self, args: List[str], timeout_sec: float = 12.0) -> Tuple[int, str, str]:
        if not self._binary:
            return -1, "", "blood-browser binary not found"
        acquired = self._cli_sem.acquire(timeout=max(2.0, timeout_sec))
        if not acquired:
            return -2, "", "blood-browser worker busy"
        try:
            p = subprocess.run(
                [self._binary] + args,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
            )
            return p.returncode, p.stdout or "", p.stderr or ""
        except subprocess.TimeoutExpired:
            return 5, "", f"timeout after {timeout_sec}s"
        except Exception as exc:
            return 6, "", str(exc)
        finally:
            self._cli_sem.release()

    def render_page(
        self,
        url: str,
        outputs: Tuple[str, ...] = ("html", "markdown", "data"),
        script: Optional[str] = None,
        block: Tuple[str, ...] = ("image", "font", "media"),
        settle_ms: int = 2500,
        timeout_ms: int = 9000,
        wait_until: str = "settled",
    ) -> Optional[Dict[str, Any]]:
        """Render a URL with full JS execution and return structured outputs."""
        if not url or not url.startswith(("http://", "https://")) or not self.is_available():
            return None

        t0 = time.time()
        mode = self._detect_mode()

        if mode == "http":
            try:
                payload: Dict[str, Any] = {
                    "url": url,
                    "outputs": list(outputs),
                    "block": list(block),
                    "settle_ms": settle_ms,
                    "timeout_ms": timeout_ms,
                    "wait_until": wait_until,
                }
                if script:
                    payload["script"] = script
                r = requests.post(
                    f"{self._server_url}/v1/render",
                    json=payload,
                    headers=self._http_headers(),
                    timeout=max(4.0, timeout_ms / 1000.0 + 2.0),
                )
                if r.status_code == 200:
                    env = r.json()
                    elapsed = round((time.time() - t0) * 1000, 1)
                    self._record_ok(elapsed, "renders")
                    return self._normalize_render_env(env, elapsed)
                self._record_err(f"HTTP {r.status_code}")
                return None
            except Exception as exc:
                self._record_err(str(exc))
                return None

        # Native CLI mode
        args = [
            "render", url,
            "--outputs", ",".join(outputs),
            "--wait-until", wait_until,
            "--settle-ms", str(settle_ms),
            "--timeout-ms", str(timeout_ms),
            "--json",
            "--timings",
        ]
        for b in block:
            args.extend(["--block", b])
        if script:
            args.extend(["--script", script])

        rc, stdout, stderr = self._run_cli(args, timeout_sec=max(4.0, timeout_ms / 1000.0 + 3.0))
        elapsed = round((time.time() - t0) * 1000, 1)
        if rc != 0 or not stdout.strip():
            self._record_err(stderr.strip() or f"exit {rc}")
            return None

        try:
            env = json.loads(stdout)
            self._record_ok(elapsed, "renders")
            return self._normalize_render_env(env, elapsed)
        except Exception as exc:
            self._record_err(f"JSON parse error: {exc}")
            return None

    def _normalize_render_env(self, env: Dict[str, Any], elapsed_ms: float) -> Dict[str, Any]:
        payload = env.get("data") if isinstance(env.get("data"), dict) else {}
        raw_js = payload.get("data")
        parsed_js: Any = raw_js
        if isinstance(raw_js, str):
            try:
                parsed_js = json.loads(raw_js)
            except Exception:
                parsed_js = raw_js
        return {
            "url": env.get("url", ""),
            "status": env.get("status", 0),
            "title": env.get("title", ""),
            "html": payload.get("html", "") if isinstance(payload.get("html"), str) else "",
            "markdown": payload.get("markdown", "") if isinstance(payload.get("markdown"), str) else "",
            "text": payload.get("text", "") if isinstance(payload.get("text"), str) else "",
            "data": parsed_js,
            "timings": env.get("timings", {}),
            "elapsed_ms": elapsed_ms,
        }

    def render_for_lead_enrichment(self, url: str, timeout_ms: int = 8500) -> Optional[Dict[str, Any]]:
        """1-shot JS-rendered page fetch + live DOM contact & runtime signal extraction."""
        return self.render_page(
            url,
            outputs=("html", "markdown", "data"),
            script=_ENRICHMENT_JS,
            block=("image", "font", "media"),
            settle_ms=2200,
            timeout_ms=timeout_ms,
        )

    def fetch_markdown(self, url: str, main_only: bool = False, timeout_ms: int = 8000) -> str:
        """Return clean JS-rendered Markdown directly via Blood Browser (zero external Jina call)."""
        if not url or not url.startswith(("http://", "https://")) or not self.is_available():
            return ""
        t0 = time.time()
        mode = self._detect_mode()
        if mode == "http":
            try:
                r = requests.post(
                    f"{self._server_url}/v1/markdown",
                    json={"url": url, "main_only": main_only, "timeout_ms": timeout_ms},
                    headers=self._http_headers(),
                    timeout=max(4.0, timeout_ms / 1000.0 + 2.0),
                )
                if r.status_code == 200:
                    elapsed = round((time.time() - t0) * 1000, 1)
                    self._record_ok(elapsed, "markdown_calls")
                    try:
                        j = r.json()
                        return str(j.get("content") or j.get("markdown") or j.get("data") or "")
                    except Exception:
                        return r.text
                self._record_err(f"HTTP {r.status_code}")
                return ""
            except Exception as exc:
                self._record_err(str(exc))
                return ""

        args = [
            "markdown", url,
            "--block", "image", "--block", "font", "--block", "media",
            "--settle-ms", "2000",
            "--timeout-ms", str(timeout_ms),
        ]
        if main_only:
            args.append("--main-only")
        rc, stdout, stderr = self._run_cli(args, timeout_sec=max(4.0, timeout_ms / 1000.0 + 3.0))
        elapsed = round((time.time() - t0) * 1000, 1)
        if rc == 0 and stdout.strip():
            self._record_ok(elapsed, "markdown_calls")
            return stdout
        self._record_err(stderr.strip() or f"exit {rc}")
        return ""

    def extract_links(self, url: str, timeout_ms: int = 8000) -> List[str]:
        """Extract all links from a JS-rendered page."""
        if not url or not url.startswith(("http://", "https://")) or not self.is_available():
            return []
        args = [
            "links", url,
            "--block", "image", "--block", "font", "--block", "media",
            "--settle-ms", "1800",
            "--timeout-ms", str(timeout_ms),
        ]
        rc, stdout, stderr = self._run_cli(args, timeout_sec=max(4.0, timeout_ms / 1000.0 + 3.0))
        if rc != 0 or not stdout.strip():
            self._record_err(stderr.strip() or f"exit {rc}")
            return []
        try:
            data = json.loads(stdout)
            if isinstance(data, list):
                return [str(x.get("href") if isinstance(x, dict) else x) for x in data if x]
            if isinstance(data, dict):
                items = data.get("links") or data.get("data") or []
                return [str(x.get("href") if isinstance(x, dict) else x) for x in items if x]
        except Exception:
            pass
        return []

    def take_screenshot_jpeg(
        self,
        url: str,
        viewport: str = "1280x720",
        quality: int = 72,
        full_page: bool = False,
        timeout_ms: int = 12000,
        use_cache: bool = True,
    ) -> Tuple[Optional[bytes], Dict[str, Any]]:
        """
        Capture a real rendered JPEG screenshot of a website via Blood Browser (~400ms).
        Caches results under .cache/bb_shots/ for 24h so repeat preview clicks are instant.
        """
        if not url or not url.startswith(("http://", "https://")) or not self.is_available():
            return None, {"error": "Blood Browser unavailable"}

        cache_key = hashlib.sha256(f"{url}|{viewport}|{quality}|{full_page}".encode("utf-8")).hexdigest()
        cache_path = os.path.join(_SHOT_CACHE_DIR, f"{cache_key}.jpg")

        if use_cache and os.path.isfile(cache_path):
            if (time.time() - os.path.getmtime(cache_path)) < _SHOT_CACHE_TTL:
                try:
                    with open(cache_path, "rb") as f:
                        img = f.read()
                    if img:
                        with self._lock:
                            self._stats["screenshot_cache_hits"] += 1
                        return img, {"cached": True, "elapsed_ms": 0.0, "bytes": len(img)}
                except Exception:
                    pass

        t0 = time.time()
        mode = self._detect_mode()

        if mode == "http":
            try:
                r = requests.post(
                    f"{self._server_url}/v1/screenshot",
                    json={
                        "url": url,
                        "format": "jpeg",
                        "quality": quality,
                        "viewport": viewport,
                        "full_page": full_page,
                        "timeout_ms": timeout_ms,
                    },
                    headers=self._http_headers(),
                    timeout=max(5.0, timeout_ms / 1000.0 + 3.0),
                )
                if r.status_code == 200 and r.content:
                    elapsed = round((time.time() - t0) * 1000, 1)
                    self._record_ok(elapsed, "screenshots")
                    self._save_shot_cache(cache_path, r.content)
                    return r.content, {"cached": False, "elapsed_ms": elapsed, "bytes": len(r.content), "mode": "http"}
                self._record_err(f"HTTP {r.status_code}")
                return None, {"error": f"HTTP {r.status_code}"}
            except Exception as exc:
                self._record_err(str(exc))
                return None, {"error": str(exc)}

        # Native CLI mode
        tf = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
        out_path = tf.name
        tf.close()
        try:
            args = [
                "screenshot", url,
                "--format", "jpeg",
                "--quality", str(max(20, min(95, quality))),
                "--viewport", viewport,
                "--block", "media",
                "--settle-ms", "2200",
                "--timeout-ms", str(timeout_ms),
                "-o", out_path,
            ]
            if full_page:
                args.append("--full-page")
            rc, _, stderr = self._run_cli(args, timeout_sec=max(5.0, timeout_ms / 1000.0 + 4.0))
            elapsed = round((time.time() - t0) * 1000, 1)
            if rc != 0 or not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
                err = stderr.strip() or f"exit {rc}"
                self._record_err(err)
                return None, {"error": err}
            with open(out_path, "rb") as f:
                img = f.read()
            self._record_ok(elapsed, "screenshots")
            self._save_shot_cache(cache_path, img)
            return img, {"cached": False, "elapsed_ms": elapsed, "bytes": len(img), "mode": "cli"}
        finally:
            try:
                if os.path.exists(out_path):
                    os.unlink(out_path)
            except Exception:
                pass

    def _save_shot_cache(self, path: str, data: bytes):
        try:
            os.makedirs(_SHOT_CACHE_DIR, exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
        except Exception:
            pass


GLOBAL_BLOOD_BROWSER = BloodBrowserBridge()
