# -*- coding: utf-8 -*-
import unittest
from unittest.mock import MagicMock, patch

from engine.obscura_bridge import ObscuraStealthEngine
from engine.website_crawler import TargetedWebsiteCrawler


class TestCrawlStatusHonestFallback(unittest.TestCase):
    def test_fetch_stealth_with_status_detects_403_waf(self):
        eng = ObscuraStealthEngine()
        eng._obscura_bin = None
        mock_resp = MagicMock(status_code=403, text="Forbidden")
        with patch.object(eng._session, "get", return_value=mock_resp):
            html, status = eng.fetch_stealth_with_status("https://protected-example.com")
        self.assertEqual(html, "")
        self.assertEqual(status, "blocked_by_waf")

    def test_fetch_stealth_with_status_detects_challenge_html(self):
        eng = ObscuraStealthEngine()
        eng._obscura_bin = None
        challenge = "<html><title>Just a moment...</title><body>Cloudflare Ray ID: abc123" + ("x" * 200) + "</body></html>"
        mock_resp = MagicMock(status_code=200, text=challenge)
        with patch.object(eng._session, "get", return_value=mock_resp):
            html, status = eng.fetch_stealth_with_status("https://cf-example.com")
        self.assertEqual(html, "")
        self.assertEqual(status, "blocked_by_waf")

    def test_crawler_respects_waf_block_without_retrying_subpages(self):
        crawler = TargetedWebsiteCrawler()
        with patch("engine.website_crawler.GLOBAL_OBSCURA.fetch_stealth_with_status", return_value=("", "blocked_by_waf")) as mock_fetch, \
             patch("engine.website_crawler.GLOBAL_BLOOD_BROWSER.render_for_lead_enrichment") as mock_bb, \
             patch("engine.website_crawler.verify_email_dns_mx", return_value=True) as mock_mx:
            res = crawler.crawl_and_enrich("https://walled-corp.example", "US")

        self.assertEqual(res["crawl_status"], "blocked_by_waf")
        self.assertTrue(res["signals"].get("blocked_by_waf"))
        self.assertTrue(res["dns_has_mx"])
        self.assertFalse(res["rendered_by_blood_browser"])
        self.assertEqual(mock_fetch.call_count, 1)
        mock_bb.assert_not_called()
        mock_mx.assert_called_once_with("info@walled-corp.example")

    def test_crawler_marks_skipped_social_domain(self):
        crawler = TargetedWebsiteCrawler()
        res = crawler.crawl_and_enrich("https://www.linkedin.com/company/acme", "US")
        self.assertEqual(res["crawl_status"], "skipped_domain")

    def test_crawler_marks_ok_on_normal_site(self):
        crawler = TargetedWebsiteCrawler()
        sample_html = (
            "<html><head><title>Acme Dental</title></head>"
            "<body><a href='mailto:hello@acmedental.example'>hello@acmedental.example</a>"
            "<a href='tel:+14155551234'>+1 415 555 1234</a>" + (" Contact us today." * 12) + "</body></html>"
        )
        with patch("engine.website_crawler.GLOBAL_OBSCURA.fetch_stealth_with_status", return_value=(sample_html, "ok")):
            res = crawler.crawl_and_enrich("https://acmedental.example", "US")

        self.assertEqual(res["crawl_status"], "ok")
        self.assertIn("hello@acmedental.example", res["emails"])

    def test_short_html_not_misclassified_as_waf_block(self):
        eng = ObscuraStealthEngine()
        eng._obscura_bin = None
        tiny_html = "<html><body><h1>Hi</h1></body></html>"
        mock_resp = MagicMock(status_code=200, text=tiny_html)
        with patch.object(eng._session, "get", return_value=mock_resp):
            html, status = eng.fetch_stealth_with_status("https://tiny-site.example")
        self.assertEqual(html, "")
        self.assertEqual(status, "unreachable")

    def test_unreachable_does_not_double_fetch_obscura(self):
        crawler = TargetedWebsiteCrawler()
        with patch("engine.website_crawler.GLOBAL_OBSCURA.fetch_stealth_with_status", return_value=("", "unreachable")) as mock_with_status, \
             patch("engine.website_crawler.GLOBAL_OBSCURA.fetch_stealth", return_value="") as mock_plain, \
             patch("engine.website_crawler.GLOBAL_BLOOD_BROWSER.is_available", return_value=False), \
             patch("engine.website_crawler.read_url_jina_markdown", return_value=""):
            crawler.crawl_and_enrich("https://dead-site.example", "US")

        mock_with_status.assert_called_once_with("https://dead-site.example", timeout=3.5)
        called_urls = [c.args[0] for c in mock_plain.call_args_list]
        self.assertNotIn("https://dead-site.example", called_urls)

    def test_blood_browser_runtime_signals_map_to_scorer_keys(self):
        crawler = TargetedWebsiteCrawler()
        fake_bb = {
            "html": "<html><head><title>App</title></head><body><div id='root'></div></body></html>",
            "markdown": "",
            "data": {
                "runtime": {
                    "fb_pixel": True,
                    "google_tag": True,
                    "calendly": True,
                    "has_viewport": True,
                },
                "mailto": ["owner@spa-site.example"],
                "tel": [],
                "socials": {},
                "contact_links": [],
                "hiring_links": [],
            },
        }
        with patch("engine.website_crawler.GLOBAL_OBSCURA.fetch_stealth_with_status", return_value=("", "unreachable")), \
             patch("engine.website_crawler.GLOBAL_BLOOD_BROWSER.is_available", return_value=True), \
             patch("engine.website_crawler.GLOBAL_BLOOD_BROWSER.render_for_lead_enrichment", return_value=fake_bb), \
             patch("engine.website_crawler.read_url_jina_markdown", return_value=""):
            res = crawler.crawl_and_enrich("https://spa-site.example", "US")

        sig = res["signals"]
        self.assertTrue(sig.get("has_pixel"))
        self.assertTrue(sig.get("has_booking"))
        self.assertTrue(sig.get("has_viewport"))


if __name__ == "__main__":
    unittest.main()
