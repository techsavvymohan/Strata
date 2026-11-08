# -*- coding: utf-8 -*-
"""
Unit tests for strict country validation and isolation.
"""

import os
import sys
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import unittest
from engine.country_validator import is_country_match, evaluate_country_confidence


class TestCountryValidator(unittest.TestCase):
    def test_germany_matching(self):
        lead_de = {
            "name": "Zahnarztpraxis Schmidt",
            "address": "Alexanderplatz 1, 10178 Berlin, Germany",
            "domain": "zahnarzt-schmidt.de",
            "phone": "+49 30 1234567",
            "source": "osm_overpass [Berlin, Germany]"
        }
        score, _ = evaluate_country_confidence(lead_de, "DE")
        self.assertGreaterEqual(score, 0.70)
        self.assertTrue(is_country_match(lead_de, "DE"))

    def test_country_mismatch_rejection(self):
        lead_nl = {
            "name": "Tandartspraktijk Amsterdam",
            "address": "Damrak 10, Amsterdam, Netherlands",
            "domain": "tandarts-amsterdam.nl",
            "phone": "+31 20 1234567",
            "source": "osm_overpass [Amsterdam, Netherlands]"
        }
        # A Dutch lead must be rejected when searching for Germany (DE)
        score_de, _ = evaluate_country_confidence(lead_nl, "DE")
        self.assertLess(score_de, 0.30)
        self.assertFalse(is_country_match(lead_nl, "DE"))


if __name__ == "__main__":
    unittest.main()
