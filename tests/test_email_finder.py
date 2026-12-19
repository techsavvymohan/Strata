# -*- coding: utf-8 -*-
"""Unit & integration tests for the Open-Source Work Email Finder."""

import os
import sys
import unittest
from unittest.mock import patch

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from engine import email_finder


class TestEmailFinder(unittest.TestCase):
    def test_parse_linkedin_slug(self):
        self.assertEqual(
            email_finder.parse_linkedin_slug("https://www.linkedin.com/in/john-smith-4b2a19/"),
            ("John", "Smith"),
        )
        self.assertEqual(
            email_finder.parse_linkedin_slug("https://de.linkedin.com/in/mar%C3%ADa-garc%C3%ADa-mba-123456"),
            ("Maria", "Garcia"),
        )
        self.assertEqual(
            email_finder.parse_linkedin_slug("https://linkedin.com/in/patrick-collison/"),
            ("Patrick", "Collison"),
        )

    def test_detect_email_pattern_ignores_generic_roles(self):
        self.assertEqual(
            email_finder.detect_email_pattern(
                ["info@acme.com", "sales@acme.com", "sarah.jones@acme.com", "mike.lee@acme.com"],
                "acme.com",
            ),
            "first.last",
        )
        self.assertEqual(
            email_finder.detect_email_pattern(["j.smith@acme.com", "m.lee@acme.com"], "acme.com"),
            "f.last",
        )
        self.assertEqual(
            email_finder.detect_email_pattern(["info@acme.com", "support@acme.com"], "acme.com"),
            "",
        )

    def test_generate_permutations_ranks_preferred_pattern_first(self):
        perms = email_finder.generate_permutations("José", "Pérez", "acme.com", preferred_pattern="f.last")
        self.assertEqual(perms[0], ("j.perez@acme.com", "f.last"))
        emails = [e for e, _ in perms]
        self.assertIn("jose.perez@acme.com", emails)
        self.assertEqual(len(emails), len(set(emails)))

    def test_identify_mail_provider(self):
        self.assertEqual(email_finder.identify_mail_provider(["aspmx.l.google.com"]), "Google Workspace")
        self.assertEqual(email_finder.identify_mail_provider(["acme-com.mail.protection.outlook.com"]), "Microsoft 365")
        self.assertEqual(email_finder.identify_mail_provider(["mail.protonmail.ch"]), "Proton Mail")
        self.assertEqual(email_finder.identify_mail_provider([]), "None")

    def test_published_match_wins_immediately(self):
        with patch.object(email_finder, "lookup_mx_records", return_value=(["aspmx.l.google.com"], "Google Workspace")), \
             patch.object(email_finder._CRAWLER, "crawl_and_enrich", return_value={"emails": ["info@acme.com", "john.smith@acme.com"]}):
            res = email_finder.find_work_email(
                linkedin_url="https://www.linkedin.com/in/john-smith-98765/",
                domain="acme.com",
                smtp_probe=True,
                crawl_public=True,
            )
        self.assertTrue(res["success"])
        self.assertEqual(res["email"], "john.smith@acme.com")
        self.assertEqual(res["status"], "Published")
        self.assertEqual(res["confidence"], 99)

    def test_catch_all_honestly_labeled(self):
        with patch.object(email_finder, "lookup_mx_records", return_value=(["aspmx.l.google.com"], "Google Workspace")), \
             patch.object(email_finder._CRAWLER, "crawl_and_enrich", return_value={"emails": ["sarah.jones@acme.com"]}), \
             patch.object(email_finder, "_smtp_rcpt_probe", return_value={"reachable": True, "catch_all": True, "results": {}, "note": "catch-all"}):
            res = email_finder.find_work_email("John", "Smith", domain="acme.com")
        self.assertEqual(res["email"], "john.smith@acme.com")
        self.assertEqual(res["status"], "Pattern Match (Catch-All)")
        self.assertEqual(res["confidence"], 70)

    def test_smtp_verified_non_catch_all(self):
        with patch.object(email_finder, "lookup_mx_records", return_value=(["mx.acme.com"], "Custom / Self-Hosted")), \
             patch.object(email_finder._CRAWLER, "crawl_and_enrich", return_value={"emails": []}), \
             patch.object(email_finder, "_smtp_rcpt_probe", return_value={
                 "reachable": True,
                 "catch_all": False,
                 "results": {"john.smith@acme.com": 550, "jsmith@acme.com": 250},
                 "note": "ok",
             }):
            res = email_finder.find_work_email("John", "Smith", domain="acme.com")
        self.assertEqual(res["email"], "jsmith@acme.com")
        self.assertEqual(res["status"], "SMTP Verified")
        self.assertEqual(res["confidence"], 92)
        # Confirmed invalid (550) candidates must never be shown to the user
        self.assertNotIn("john.smith@acme.com", [c["email"] for c in res["candidates"]])

    def test_no_mx_returns_zero_confidence(self):
        with patch.object(email_finder, "lookup_mx_records", return_value=([], "None")):
            res = email_finder.find_work_email("John", "Smith", domain="nonexistent-xyz-12345.invalid")
        self.assertTrue(res["success"])
        self.assertEqual(res["email"], "")
        self.assertEqual(res["status"], "No MX / Invalid Domain")
        self.assertEqual(res["confidence"], 0)

    def test_blocked_domain_rejected(self):
        res = email_finder.find_work_email("John", "Smith", domain="linkedin.com")
        self.assertFalse(res["success"])
        self.assertEqual(res["status"], "Invalid Domain")

    def test_multiword_lastname_ranks_first_at_domain_first(self):
        perms = email_finder.generate_permutations("Mohan", "Singh Dhakarey", "gocoupon.io")
        emails = [e for e, _ in perms]
        self.assertEqual(emails[0], "mohan@gocoupon.io")
        self.assertIn("mohan.singh@gocoupon.io", emails)
        self.assertIn("mohan.dhakarey@gocoupon.io", emails)
        self.assertEqual(email_finder.identify_mail_provider(["mx1.hostinger.com"]), "Hostinger")

    def test_validate_email_states(self):
        self.assertEqual(email_finder.validate_email("bad-email")["verdict"], "Invalid Syntax")
        self.assertEqual(email_finder.validate_email("temp@mailinator.com")["verdict"], "Disposable Email")
        with patch.object(email_finder, "lookup_mx_records", return_value=(["mx1.hostinger.com"], "Hostinger")), \
             patch.object(email_finder, "lookup_dns_auth", return_value=(True, True)), \
             patch.object(email_finder, "_smtp_rcpt_probe", return_value={"reachable": True, "catch_all": None, "blocked_by_rbl": True, "results": {}, "note": "Spamhaus"}):
            res = email_finder.validate_email("mohan@gocoupon.io")
        self.assertEqual(res["verdict"], "MX Valid (SMTP IP Blocked)")
        self.assertEqual(res["mail_provider"], "Hostinger")
        self.assertTrue(res["has_spf"])
        self.assertTrue(res["has_dmarc"])
        self.assertEqual(res["score"], 75)

    def test_bulk_validator_filters_out_invalid_mails(self):
        def fake_val(em, smtp_probe=True):
            if em == "good@gocoupon.io":
                return {"email": em, "valid_syntax": True, "is_disposable": False, "mx_records": ["mx1.hostinger.com"], "score": 75, "verdict": "MX Valid"}
            return {"email": em, "valid_syntax": False, "is_disposable": False, "mx_records": [], "score": 0, "verdict": "Invalid Syntax"}

        with patch.object(email_finder, "validate_email", side_effect=fake_val):
            out = email_finder.validate_emails_bulk(["good@gocoupon.io", "bad-mail", "temp@mailinator.com"], keep_valid_only=True)
        self.assertEqual(len(out["results"]), 1)
        self.assertEqual(out["results"][0]["email"], "good@gocoupon.io")
        self.assertEqual(out["filtered_invalid_count"], 2)


if __name__ == "__main__":
    unittest.main()
