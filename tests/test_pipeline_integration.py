# -*- coding: utf-8 -*-
"""
Integration test for the LeadFinder AI multi-stage pipeline.
"""

import os
import sys
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import unittest
from engine import GLOBAL_ORCHESTRATOR


class TestPipelineIntegration(unittest.TestCase):
    def test_germany_search(self):
        res = GLOBAL_ORCHESTRATOR.search_and_enrich(
            niche="Dentist",
            city="Berlin",
            country_code="DE",
            limit=5,
            deep_crawl=False
        )
        self.assertTrue(res.get("success"))
        leads = res.get("leads", [])
        self.assertGreater(len(leads), 0, "Germany search returned zero leads!")
        for l in leads:
            self.assertTrue(bool(l.get("email")) or bool(l.get("phone")) or bool(l.get("address")), "Lead missing contact details!")
            self.assertEqual(l.get("country_code"), "DE")

    def test_mexico_search(self):
        res = GLOBAL_ORCHESTRATOR.search_and_enrich(
            niche="Restaurante",
            city="Mexico City",
            country_code="MX",
            limit=5,
            deep_crawl=False
        )
        self.assertTrue(res.get("success"))
        leads = res.get("leads", [])
        self.assertGreater(len(leads), 0, "Mexico search returned zero leads!")
        for l in leads:
            self.assertTrue(bool(l.get("email")) or bool(l.get("phone")) or bool(l.get("address")))
            self.assertEqual(l.get("country_code"), "MX")


if __name__ == "__main__":
    unittest.main()
