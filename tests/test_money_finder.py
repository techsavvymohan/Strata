# -*- coding: utf-8 -*-
"""
Unit tests for the Money-Finder opportunity scorer, website signal detector,
shared HTTP circuit breaker, and TechChannel concurrent import fix.
"""

import os
import sys
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import unittest
from engine.quality_scorer import analyze_money_opportunity
from engine.website_crawler import extract_money_signals
from engine.http_client import is_host_available, mark_host_down, reset_host_breaker
from engine.deduplication import merge_lead_records
from engine.source_adapters import GLOBAL_HEALTH_MANAGER


class TestMoneyFinder(unittest.TestCase):
    def test_no_website_hot_opportunity(self):
        lead = {
            "name": "Bright Smile Dental",
            "employer": "Bright Smile Dental",
            "city": "Berlin",
            "industry": "Dentist",
            "phone": "+49 30 5551234",
            "email": "dr.mueller@gmail.com",
            "website": "",
            "domain": "",
        }
        info = analyze_money_opportunity(lead)
        self.assertEqual(info["money_tier"], "Hot Money")
        self.assertGreaterEqual(info["opportunity_score"], 65)
        self.assertFalse(info["has_website"])
        self.assertTrue(info["is_decision_maker"])
        self.assertTrue(info["whatsapp_url"].startswith("https://wa.me/49305551234"))
        self.assertIn("website", info["pitch_angle"].lower())

    def test_hiring_and_missing_pixel_signals(self):
        html = """
        <html><head><title>Acme Dental</title></head>
        <body><h1>We are hiring dentists!</h1><a href="/careers">Careers</a>
        <script src="/wp-content/themes/x/app.js"></script></body></html>
        """
        out = extract_money_signals(html, "http://acmedental.example")
        sig = out["signals"]
        self.assertTrue(sig["crawled"])
        self.assertFalse(sig["has_ssl"])
        self.assertFalse(sig["has_viewport"])
        self.assertFalse(sig["has_pixel"])
        self.assertFalse(sig["has_booking"])
        self.assertTrue(sig["is_hiring"])
        self.assertIn("WordPress", out["tech_stack"])

        lead = {
            "name": "Acme Dental",
            "industry": "Dentist",
            "phone": "+1 512 555 0100",
            "email": "info@acmedental.example",
            "website": "http://acmedental.example",
            "domain": "acmedental.example",
            "signals": sig,
            "tech_stack": out["tech_stack"],
        }
        opp = analyze_money_opportunity(lead)
        self.assertEqual(opp["money_tier"], "Hot Money")
        self.assertTrue(opp["is_hiring"])
        self.assertGreaterEqual(len(opp["pain_points"]), 3)

    def test_http_circuit_breaker(self):
        host = "unit-test-offline.invalid"
        reset_host_breaker(host)
        self.assertTrue(is_host_available(f"https://{host}/api"))
        mark_host_down(f"https://{host}/api", cooldown_seconds=30.0)
        self.assertFalse(is_host_available(f"https://{host}/other"))
        reset_host_breaker(host)
        self.assertTrue(is_host_available(f"https://{host}/other"))

    def test_dedup_prefers_personal_email_and_merges_socials(self):
        existing = {"name": "Foo Co", "domain": "foo.com", "email": "info@foo.com", "socials": {"instagram": "https://instagram.com/foo"}}
        incoming = {"name": "Foo Co", "domain": "foo.com", "email": "founder@foo.com", "socials": {"linkedin": "https://linkedin.com/company/foo"}}
        merged = merge_lead_records(existing, incoming)
        self.assertEqual(merged["email"], "founder@foo.com")
        self.assertEqual(merged["socials"]["instagram"], "https://instagram.com/foo")
        self.assertEqual(merged["socials"]["linkedin"], "https://linkedin.com/company/foo")

    def test_healthy_sources_count_structure(self):
        reports = GLOBAL_HEALTH_MANAGER.get_all_health_reports()
        self.assertGreaterEqual(len(reports), 13)
        healthy = sum(1 for r in reports.values() if r.get("status") == "healthy")
        self.assertGreater(healthy, 0)

    def test_mega_scraper_no_duplicate_defs(self):
        import ast
        path = os.path.join(PROJECT_DIR, "engine", "source_adapters", "mega_scraper_adapter.py")
        with open(path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=path)
        funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        self.assertEqual(len(funcs), len(set(funcs)), f"Duplicate top-level functions in mega_scraper_adapter.py: {funcs}")

    def test_junk_email_and_domain_rejection(self):
        from engine.normalization import normalize_email, is_valid_lead_domain, clean_company_name, extract_person_name_from_email
        # Image filenames, hex bug-reports, trailing dots, placeholders
        self.assertEqual(normalize_email("dsc-4979@359w.webp"), "")
        self.assertEqual(normalize_email("325506e3332d487999567a7bc91d151d@bug-reporting-xalgha6.m-w.com"), "")
        self.assertEqual(normalize_email("empty.@system.io"), "")
        self.assertEqual(normalize_email("info@endopraxis.berlin"), "info@endopraxis.berlin")
        # Dictionary/Q&A/directory domains blocked
        for bad_dom in ("merriam-webster.com", "stackoverflow.com", "britannica.com", "zhidao.baidu.com", "gelbeseiten.de"):
            self.assertFalse(is_valid_lead_domain(bad_dom), bad_dom)
        # Bare category names & article titles rejected
        self.assertEqual(clean_company_name("Restaurante"), "")
        self.assertEqual(clean_company_name("Certified Public Accountant"), "")
        self.assertEqual(clean_company_name("Software| Definition, Types, & Facts"), "")
        self.assertEqual(clean_company_name("David A. Fusco Certified Public Accountant"), "David A. Fusco Certified Public Accountant")
        # Multi-language generic & city prefixes not treated as person names
        self.assertEqual(extract_person_name_from_email("kontakt@zahnarzt.de"), "")
        self.assertEqual(extract_person_name_from_email("dahlem@mvzmedeco.berlin"), "")

    def test_custom_domain_email_not_flagged_no_website(self):
        lead = {
            "name": "Endopraxis Berlin",
            "city": "Berlin",
            "industry": "Dentist",
            "phone": "+49 30 5090606",
            "email": "info@endopraxis.berlin",
            "website": "",
            "domain": "",
        }
        info = analyze_money_opportunity(lead)
        self.assertTrue(info["has_website"])
        self.assertFalse(any("no website" in p.lower() for p in info["pain_points"]))
        self.assertFalse(info["is_decision_maker"])

    def test_german_kontakt_not_decision_maker(self):
        lead = {
            "name": "Zahnarztpraxis Kantstrasse",
            "city": "Berlin",
            "industry": "Dentist",
            "phone": "+49 30 3138579",
            "email": "kontakt@zahnarzt-kantstr.de",
            "website": "https://zahnarzt-kantstr.de",
            "domain": "zahnarzt-kantstr.de",
        }
        info = analyze_money_opportunity(lead)
        self.assertFalse(info["is_decision_maker"])

    def test_persistent_cache_and_stale_fallback(self):
        from engine import http_client
        key = "unit:stale-test-key"
        sample = {"elements": [{"id": 1, "tags": {"name": "Cached Real Biz"}}]}
        http_client._disk_set(key, sample, ttl_seconds=60.0)
        http_client._RESPONSE_CACHE.pop(key, None)
        # Fresh disk hit works even after L1 memory eviction
        hit, val = http_client._cache_lookup(key)
        self.assertTrue(hit)
        self.assertEqual(val["elements"][0]["tags"]["name"], "Cached Real Biz")
        # Stale fallback serves real cached data when fresh TTL has expired
        http_client._disk_set(key, sample, ttl_seconds=-10.0)
        http_client._RESPONSE_CACHE.pop(key, None)
        shit, sval = http_client._stale_lookup(key)
        self.assertTrue(shit)
        self.assertEqual(sval["elements"][0]["id"], 1)
        # Clean up test row from persistent cache
        conn = http_client._get_db()
        if conn is not None:
            with http_client._DB_LOCK:
                conn.execute("DELETE FROM api_cache WHERE key IN (?, ?)", (key, "overpass:unit_failover_test"))
                conn.commit()
        http_client._RESPONSE_CACHE.pop(key, None)

    def test_overpass_mirror_failover(self):
        from unittest.mock import patch
        from engine import http_client
        calls = []
        def fake_post(url, **kwargs):
            calls.append(url)
            if len(calls) == 1:
                return None  # Simulate first mirror 502/HTML error
            return {"elements": [{"id": 42, "tags": {"name": "Backup Mirror Clinic"}}]}
        http_client._RESPONSE_CACHE.pop("overpass:unit_failover_test", None)
        for m in http_client.OVERPASS_MIRRORS:
            http_client.reset_host_breaker(m)
        with patch.object(http_client, "post_json", side_effect=fake_post):
            res = http_client.overpass_query("[out:json];out;", cache_key="unit_failover_test", cache_ttl=10.0)
        self.assertIsNotNone(res)
        self.assertEqual(len(calls), 2)
        self.assertEqual(res["elements"][0]["tags"]["name"], "Backup Mirror Clinic")
        http_client._RESPONSE_CACHE.pop("overpass:unit_failover_test", None)

    def test_global_all_countries_support(self):
        from engine.normalization import normalize_phone, is_valid_lead_domain
        from engine.source_adapters.tech_channel_adapter import _TECH_TRIGGERS
        # International numbers parse properly in GLOBAL mode
        self.assertEqual(normalize_phone("+44 20 7946 0958", "GLOBAL")[0], "+442079460958")
        self.assertEqual(normalize_phone("+49 30 5348695", "GLOBAL")[0], "+49305348695")
        self.assertEqual(normalize_phone("+971 4 321 9876", "GLOBAL")[0], "+97143219876")
        # Media/forum portals blocked, while legitimate forex companies pass (no substring bug)
        self.assertFalse(is_valid_lead_domain("forexfactory.com"))
        self.assertFalse(is_valid_lead_domain("tradingview.com"))
        self.assertFalse(is_valid_lead_domain("forex.com"))
        self.assertTrue(is_valid_lead_domain("bookmyforex.com"))
        # Niche triggers include forex/trading
        self.assertIn("forex", _TECH_TRIGGERS)
        self.assertIn("trader", _TECH_TRIGGERS)


if __name__ == "__main__":
    unittest.main()
