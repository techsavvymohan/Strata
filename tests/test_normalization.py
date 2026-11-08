# -*- coding: utf-8 -*-
"""
Unit tests for data normalization and phone formatting.
"""

import os
import sys
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import unittest
from engine.normalization import (
    normalize_phone,
    normalize_email,
    normalize_domain,
    clean_company_name,
    extract_person_name_from_email,
    is_individual_person_name,
)


class TestNormalization(unittest.TestCase):
    def test_domain_normalization(self):
        self.assertEqual(normalize_domain("https://www.example.com/contact/page?q=1"), "example.com")
        self.assertEqual(normalize_domain("http://sub.domain.co.uk:8080/"), "sub.domain.co.uk")
        self.assertEqual(normalize_domain("rechtsanwalt-berlin.de"), "rechtsanwalt-berlin.de")

    def test_email_normalization(self):
        self.assertEqual(normalize_email("  Contact@AcmeCorp.COM  "), "contact@acmecorp.com")
        self.assertEqual(normalize_email("<info@dentist.de>"), "info@dentist.de")
        self.assertEqual(normalize_email("noreply@duckduckgo.com"), "")  # Junk filter
        self.assertEqual(normalize_email("not-an-email"), "")

    def test_phone_normalization(self):
        e164_de, disp_de, type_de = normalize_phone("030 1234567", "DE")
        self.assertTrue(e164_de.startswith("+49") or disp_de.startswith("+49"))

        e164_nl, disp_nl, type_nl = normalize_phone("020 1234567", "NL")
        self.assertTrue(e164_nl.startswith("+31") or disp_nl.startswith("+31"))

    def test_company_name_cleaning(self):
        self.assertEqual(clean_company_name("1. Dr. Smith Dental Practice | Official Website"), "Dr. Smith Dental Practice")
        self.assertEqual(clean_company_name("Acme Law Firm - Home"), "Acme Law Firm")

    def test_person_name_from_email(self):
        self.assertEqual(extract_person_name_from_email("john.smith@lawfirm.co.uk"), "John Smith")
        self.assertEqual(extract_person_name_from_email("sarah_connor@gmail.com"), "Sarah Connor")
        self.assertEqual(extract_person_name_from_email("info@lawfirm.co.uk"), "")  # Generic prefix
        self.assertEqual(extract_person_name_from_email("admin@company.com"), "")

    def test_is_individual_person_name(self):
        self.assertTrue(is_individual_person_name("Dr. Marcus Welby"))
        self.assertTrue(is_individual_person_name("Attorney David Miller"))
        self.assertTrue(is_individual_person_name("John Smith"))
        self.assertFalse(is_individual_person_name("Acme Dental Practice Ltd"))
        self.assertFalse(is_individual_person_name("National Healthcare Solutions Inc"))


if __name__ == "__main__":
    unittest.main()
