# -*- coding: utf-8 -*-
"""
Security, Endpoint Protection, and PDF Export Unit Tests for LeadFinder AI.
Verifies:
1. Static file whitelisting (prevents arbitrary file & source code disclosure)
2. PDF export generator and endpoint
3. SSRF validation on bulk scraper
4. Live telemetry stats
"""

import os
import sys
import json
import unittest
import io
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import threading
from http.server import ThreadingHTTPServer

# Prepend project root
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from run_dashboard import RealTimeLeadFinderHandler, _is_ssrf_safe_url
from engine.pdf_exporter import generate_leads_pdf


class TestSecurityAndExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Start a local test server on an ephemeral port
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), RealTimeLeadFinderHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_arbitrary_source_disclosure_blocked(self):
        """Verify that visitors CANNOT download Python backend files or logs."""
        blocked_paths = [
            "/run_dashboard.py",
            "/scraper_engine.py",
            "/engine/orchestrator.py",
            "/engine/website_crawler.py",
            "/tests/test_adapters.py",
            "/.git/config",
            "/dashboard_out.txt"
        ]
        for path in blocked_paths:
            req = Request(f"{self.base_url}{path}")
            with self.assertRaises(HTTPError, msg=f"Path {path} should be blocked!") as ctx:
                urlopen(req)
            self.assertIn(ctx.exception.code, [403, 404], f"Path {path} returned {ctx.exception.code} instead of 403/404!")

    def test_dashboard_html_served(self):
        """Verify that dashboard.html is served safely."""
        req = Request(f"{self.base_url}/dashboard.html")
        with urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("text/html", resp.headers.get("Content-Type", ""))
            content = resp.read().decode("utf-8")
            self.assertIn("Strata", content)

    def test_landing_page_served(self):
        """Verify that landing.html is served at / and /landing.html (GET & HEAD)."""
        for p in ("/", "/landing.html"):
            with urlopen(Request(f"{self.base_url}{p}")) as resp:
                self.assertEqual(resp.status, 200)
                content = resp.read().decode("utf-8")
                self.assertIn("Strata", content)
                self.assertIn("/dashboard.html", content)
            with urlopen(Request(f"{self.base_url}{p}", method="HEAD")) as resp:
                self.assertEqual(resp.status, 200)

    def test_stats_telemetry(self):
        """Verify that /api/stats returns active session telemetry."""
        req = Request(f"{self.base_url}/api/stats")
        with urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertIn("uptime_seconds", data)
            self.assertIn("total_searches", data)
            self.assertIn("healthy_sources_count", data)
            self.assertGreater(data["healthy_sources_count"], 0)

    def test_pdf_export_endpoint(self):
        """Verify that /api/export-pdf produces real binary PDF data."""
        payload = {
            "title": "Test Executive Report",
            "niche": "Software Engineers",
            "city": "London",
            "country": "United Kingdom",
            "leads": [
                {
                    "name": "Acme Tech Solutions Ltd",
                    "email": "contact@acmetech.co.uk",
                    "phone": "+44 20 7946 0912",
                    "domain": "acmetech.co.uk",
                    "address": "10 Downing St, London, UK",
                    "quality_tier": "Platinum",
                    "source": "Open Data [London]"
                }
            ]
        }
        body_bytes = json.dumps(payload).encode("utf-8")
        req = Request(
            f"{self.base_url}/api/export-pdf",
            data=body_bytes,
            headers={"Content-Type": "application/json"}
        )
        with urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Content-Type"), "application/pdf")
            self.assertIn("attachment", resp.headers.get("Content-Disposition", ""))
            pdf_bytes = resp.read()
            self.assertGreater(len(pdf_bytes), 1000)
            # Verify standard PDF magic header
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

    def test_pdf_export_empty_payload(self):
        """Verify that /api/export-pdf rejects empty lead arrays."""
        payload = {"title": "Empty Report", "leads": []}
        body_bytes = json.dumps(payload).encode("utf-8")
        req = Request(
            f"{self.base_url}/api/export-pdf",
            data=body_bytes,
            headers={"Content-Type": "application/json"}
        )
        with self.assertRaises(HTTPError) as ctx:
            urlopen(req)
        self.assertEqual(ctx.exception.code, 400)

    def test_head_request_whitelisting(self):
        """Verify that HEAD requests enforce the same static whitelist to prevent source code discovery."""
        req_blocked = Request(f"{self.base_url}/run_dashboard.py", method="HEAD")
        with self.assertRaises(HTTPError) as ctx:
            urlopen(req_blocked)
        self.assertEqual(ctx.exception.code, 404)

        req_allowed = Request(f"{self.base_url}/dashboard.html", method="HEAD")
        with urlopen(req_allowed) as resp:
            self.assertEqual(resp.status, 200)

    def test_pdf_export_with_special_characters(self):
        """Verify that lead records with XML/HTML special characters and unclosed tags render cleanly in PDF."""
        payload = {
            "title": "Executive Report & Analysis <v2.0>",
            "niche": "R&D & Engineering <AI>",
            "city": "Austin & Dallas",
            "country": "USA",
            "leads": [
                {
                    "name": "Tom & Jerry <broken tag",
                    "email": "tom&jerry@domain.com",
                    "phone": "+1 512 555 0199",
                    "domain": "tomandjerry.com",
                    "address": "100 Main St <Suite 4> & 2nd Ave",
                    "quality_tier": "Platinum",
                    "source": "Open Data & Registries"
                }
            ]
        }
        body_bytes = json.dumps(payload).encode("utf-8")
        req = Request(
            f"{self.base_url}/api/export-pdf",
            data=body_bytes,
            headers={"Content-Type": "application/json"}
        )
        with urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Content-Type"), "application/pdf")
            pdf_bytes = resp.read()
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

    def test_ssrf_validator(self):
        """Verify that SSRF target URLs are strictly rejected."""
        dangerous_urls = [
            "http://localhost:8080",
            "http://127.0.0.1:8080/api",
            "http://127.0.0.2:8080",
            "http://0.0.0.0:8080",
            "http://169.254.169.254/latest/meta-data/",
            "http://169.254.1.1/",
            "http://10.0.0.1/admin",
            "http://192.168.1.1/setup",
            "http://172.16.0.5",
            "http://[::1]:8080",
            "file:///etc/passwd",
            "ftp://files.local",
            "javascript:alert(1)"
        ]
        for u in dangerous_urls:
            self.assertFalse(_is_ssrf_safe_url(u), f"Dangerous URL {u} was not blocked!")

        safe_urls = [
            "https://example.com",
            "https://www.dr-weber-dental.de/kontakt",
            "http://local-bakery.fr"
        ]
        for u in safe_urls:
            self.assertTrue(_is_ssrf_safe_url(u), f"Safe URL {u} was incorrectly blocked!")


if __name__ == "__main__":
    unittest.main()
