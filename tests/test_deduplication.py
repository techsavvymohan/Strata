# -*- coding: utf-8 -*-
"""
Unit tests for multi-signal deduplication and record merging.
"""

import os
import sys
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import unittest
from engine.deduplication import DeduplicationPool, generate_fingerprints


class TestDeduplication(unittest.TestCase):
    def test_domain_fingerprint_dedup(self):
        pool = DeduplicationPool()
        
        lead1 = {
            "name": "Acme Dental",
            "domain": "acmedental.com",
            "phone": "+1 555 123 4567",
            "email": "",
            "address": "123 Main St, New York, US"
        }
        lead2 = {
            "name": "Acme Dental Care",
            "domain": "acmedental.com",
            "phone": "",
            "email": "info@acmedental.com",
            "address": "123 Main St, New York, US"
        }
        
        added1 = pool.add_or_merge(lead1)
        self.assertTrue(added1)
        
        added2 = pool.add_or_merge(lead2)
        self.assertFalse(added2)  # Merged
        
        leads = pool.get_leads()
        self.assertEqual(len(leads), 1)
        # Should contain merged fields
        self.assertEqual(leads[0]["email"], "info@acmedental.com")
        self.assertEqual(leads[0]["phone"], "+1 555 123 4567")

    def test_phone_and_email_dedup(self):
        pool = DeduplicationPool()
        lead1 = {
            "name": "Dr. Smith Office",
            "domain": "",
            "phone": "+44 20 7946 0123",
            "email": "drsmith@practice.co.uk",
            "address": "10 Baker St, London, UK"
        }
        lead2 = {
            "name": "Smith Medical Group",
            "domain": "smithmed.co.uk",
            "phone": "+44 20 7946 0123",
            "email": "",
            "address": "London, UK"
        }
        self.assertTrue(pool.add_or_merge(lead1))
        self.assertFalse(pool.add_or_merge(lead2))  # Merged by phone
        leads = pool.get_leads()
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0]["domain"], "smithmed.co.uk")
        self.assertEqual(leads[0]["email"], "drsmith@practice.co.uk")


if __name__ == "__main__":
    unittest.main()
