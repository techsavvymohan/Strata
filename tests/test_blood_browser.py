# -*- coding: utf-8 -*-
"""Unit & endpoint tests for Blood Browser integration in Strata."""

import os
import sys
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from engine.blood_browser_bridge import BloodBrowserBridge, looks_like_spa_or_thin, GLOBAL_BLOOD_BROWSER
from run_dashboard import RealTimeLeadFinderHandler


class TestBloodBrowserBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), RealTimeLeadFinderHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_looks_like_spa_or_thin(self):
        self.assertTrue(looks_like_spa_or_thin(""))
        self.assertTrue(looks_like_spa_or_thin("<html><body>short</body></html>"))
        spa_shell = "<html><body>" + (" " * 2500) + '<div id="__next"></div><script>/* app */</script></body></html>'
        self.assertTrue(looks_like_spa_or_thin(spa_shell))
        rich_html = "<html><body>" + ("Real business content. " * 120) + "</body></html>"
        self.assertFalse(looks_like_spa_or_thin(rich_html))

    def test_cli_render_envelope_parsing(self):
        bridge = BloodBrowserBridge()
        bridge._binary = "fake-blood-browser.exe"
        bridge._server_url = ""
        fake_stdout = json.dumps({
            "url": "https://acme.example/",
            "status": 200,
            "title": "Acme Corp",
            "data": {
                "html": "<html><body><a href='mailto:hello@acme.example'>Email</a></body></html>",
                "markdown": "# Acme Corp",
                "data": json.dumps({"mailto": ["hello@acme.example"], "runtime": {"fb_pixel": True}}),
            },
            "timings": {"total": 420000},
        })
        with patch.object(bridge, "_run_cli", return_value=(0, fake_stdout, "")):
            res = bridge.render_for_lead_enrichment("https://acme.example")
        self.assertIsNotNone(res)
        self.assertEqual(res["title"], "Acme Corp")
        self.assertEqual(res["markdown"], "# Acme Corp")
        self.assertEqual(res["data"]["mailto"], ["hello@acme.example"])
        self.assertTrue(res["data"]["runtime"]["fb_pixel"])

    def test_status_endpoint(self):
        with urlopen(Request(f"{self.base_url}/api/blood-browser/status")) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertIn("mode", data["blood_browser"])
        self.assertIn("available", data["blood_browser"])

    def test_screenshot_and_render_ssrf_blocked(self):
        for path in ("/api/blood-browser/screenshot", "/api/blood-browser/render"):
            req = Request(
                f"{self.base_url}{path}",
                data=json.dumps({"url": "http://127.0.0.1:8080/dashboard.html"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(HTTPError) as ctx:
                urlopen(req)
            self.assertEqual(ctx.exception.code, 400)

    def test_stats_includes_blood_browser_telemetry(self):
        with urlopen(Request(f"{self.base_url}/api/stats")) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        self.assertIn("blood_browser", data)
        self.assertIn("renders", data["blood_browser"])
        self.assertIn("screenshots", data["blood_browser"])


if __name__ == "__main__":
    unittest.main()
