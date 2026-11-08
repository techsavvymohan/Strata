# -*- coding: utf-8 -*-
"""
Unit tests for source adapter capabilities, health status, and country support.
"""

import os
import sys
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import unittest
from engine.source_adapters import GLOBAL_HEALTH_MANAGER


class TestSourceAdapters(unittest.TestCase):
    def test_registered_adapters_health(self):
        reports = GLOBAL_HEALTH_MANAGER.get_all_health_reports()
        expected_adapters = [
            "mexico_denue",
            "finland_ytj",
            "uk_companies_house",
            "japan_corporate_number",
            "france_entreprises",
            "sec_edgar",
            "osm_overpass",
            "web_discovery",
            "public_directory",
            "tech_github",
            "local_commercial_index",
            "agent_reach",
            "mega_scraper"
        ]
        for adapter_id in expected_adapters:
            self.assertIn(adapter_id, reports, f"Missing registered adapter: {adapter_id}")

    def test_zero_paid_guarantee(self):
        reports = GLOBAL_HEALTH_MANAGER.get_all_health_reports()
        for s_id, rep in reports.items():
            caps = rep.get("capabilities", {})
            self.assertFalse(caps.get("requires_payment", False), f"Source {s_id} requires payment!")


if __name__ == "__main__":
    unittest.main()
