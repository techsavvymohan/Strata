# -*- coding: utf-8 -*-
"""
Obscura Stealth & Anti-Fingerprint Engine Bridge for LeadFinder AI.
Connects Obscura's anti-detection architecture (stealth headers, TLS fingerprint emulation,
Cloudflare email de-obfuscation, tracker blocking, and optional CLI/CDP headless driver)
into the lead scraping and contact enrichment pipeline.
"""

import os
import re
import sys
import json
import random
import shutil
import subprocess
import urllib.parse
from typing import Optional, Dict, Any, List, Tuple

import requests
from requests.adapters import HTTPAdapter
import urllib3
import urllib3.exceptions
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
]

CLIENT_HINTS_PROFILES = [
    {
        "sec-ch-ua": '"Chromium";v="128", "Not;A=Brand";v="24", "Google Chrome";v="128"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "none",
        "sec-fetch-user": "?1",
        "Upgrade-Insecure-Requests": "1",
    },
    {
        "sec-ch-ua": '"Not)A;Brand";v="99", "Google Chrome";v="127", "Chromium";v="127"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"macOS"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "cross-site",
        "sec-fetch-user": "?1",
        "Upgrade-Insecure-Requests": "1",
    },
]

ANTIBOT_PATTERNS = [
    "just a moment...",
    "attention required! | cloudflare",
    "cloudflare ray id",
    "cf-chl-bypass",
    "ddos protection by cloudflare",
    "enable javascript and cookies",
    "access denied",
    "403 forbidden",
    "please verify you are a human",
    "security verification",
    "shieldsquare",
    "distil networks",
    "datadome",
]


class ObscuraStealthEngine:
    """
    Obscura-powered anti-detect and stealth fetching bridge.
    """

    def __init__(self):
        self._obscura_bin = self._find_obscura_binary()
        self._session = requests.Session()
        adapter = HTTPAdapter(pool_connections=25, pool_maxsize=50)
        self._session.mount("https://", adapter)
        self._session.mount("http://", adapter)

    def _find_obscura_binary(self) -> Optional[str]:
        """Check for obscura binary in PATH or local target release."""
        found = shutil.which("obscura")
        if found:
            return found
        # Check local obscura submodule build directory
        project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidate_paths = [
            os.path.join(project_dir, "https_fetcher", "target", "release", "obscura.exe"),
            os.path.join(project_dir, "https_fetcher", "target", "release", "obscura"),
            os.path.join(project_dir, "obscura", "target", "release", "obscura.exe"),
            os.path.join(project_dir, "obscura", "target", "release", "obscura"),
        ]
        for cp in candidate_paths:
            if os.path.isfile(cp):
                return cp
        return None

    def get_stealth_headers(self, referer: str = "https://www.google.com/") -> Dict[str, str]:
        """Generate full Obscura-grade browser headers with Client Hints and TLS profile."""
        profile = random.choice(CLIENT_HINTS_PROFILES)
        ua = random.choice(USER_AGENTS)
        headers = {
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": referer,
        }
        headers.update(profile)
        return headers

    def is_blocked(self, text: str) -> bool:
        """Recognize Cloudflare, DataDome, and anti-bot challenge walls."""
        if not text:
            return False
        sample = text[:4096].lower()
        return any(p in sample for p in ANTIBOT_PATTERNS)

    def decode_cloudflare_email(self, cf_hex: str) -> str:
        """De-obfuscate Cloudflare data-cfemail hex string to cleartext email."""
        try:
            if not cf_hex or len(cf_hex) < 4:
                return ""
            r = int(cf_hex[:2], 16)
            return "".join([chr(int(cf_hex[i:i+2], 16) ^ r) for i in range(2, len(cf_hex), 2)])
        except Exception:
            return ""

    def fetch_stealth_with_status(self, url: str, timeout: float = 4.0) -> Tuple[str, str]:
        """
        Fetches webpage text using Obscura stealth protocol and reports honest status:
        - "ok": HTML fetched cleanly
        - "blocked_by_waf": site returned 403/429/503 or an anti-bot challenge page
        - "unreachable": empty response, non-200 error, or network timeout
        """
        if not url or not url.startswith("http"):
            return "", "unreachable"

        # 1. Native Obscura binary execution if built
        if self._obscura_bin:
            try:
                proc = subprocess.run(
                    [self._obscura_bin, "--stealth", "fetch", url, "--dump", "text", "--timeout", str(max(1, int(round(timeout))))],
                    capture_output=True,
                    text=True,
                    timeout=timeout + 2,
                )
                if proc.returncode == 0 and proc.stdout:
                    if self.is_blocked(proc.stdout):
                        return "", "blocked_by_waf"
                    if len(proc.stdout.strip()) >= 100:
                        return proc.stdout, "ok"
                    return "", "unreachable"
            except Exception:
                pass

        # 2. Obscura Stealth Headers Emulation
        headers = self.get_stealth_headers()
        try:
            r = self._session.get(url, headers=headers, timeout=timeout, verify=False, allow_redirects=True)
            if r.status_code in (403, 429, 503):
                return "", "blocked_by_waf"
            if r.status_code == 200 and r.text:
                if self.is_blocked(r.text):
                    return "", "blocked_by_waf"
                if len(r.text.strip()) >= 100:
                    return r.text, "ok"
                return "", "unreachable"
        except Exception:
            pass

        return "", "unreachable"

    def fetch_stealth(self, url: str, timeout: float = 4.0) -> str:
        """
        Fetches webpage text using Obscura stealth protocol (returns "" if blocked/unreachable).
        """
        html, _ = self.fetch_stealth_with_status(url, timeout=timeout)
        return html


# Global singleton instance
GLOBAL_OBSCURA = ObscuraStealthEngine()
