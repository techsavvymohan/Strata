# -*- coding: utf-8 -*-
"""
Deep Diagnostics & Live Verification Script for all LeadFinder AI sources & adapters.
"""

import os
import sys
import time
import json

# Force UTF-8 on Windows console
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from engine.source_adapters import (
    GLOBAL_HEALTH_MANAGER,
    MexicoDenueAdapter,
    FinlandYtjAdapter,
    UkCompaniesHouseAdapter,
    JapanCorporateNumberAdapter,
    FranceEntreprisesAdapter,
    SecEdgarAdapter,
    OverpassOsmAdapter,
    WebDiscoveryAdapter,
    PublicDirectoryAdapter,
    TechChannelAdapter,
    LocalCommercialIndexAdapter,
    AgentReachAdapter,
    MegaScraperAdapter,
)
from engine.website_crawler import TargetedWebsiteCrawler, verify_email_dns_mx

def test_adapter(name: str, adapter, query: str, city: str, country: str, limit: int = 5):
    t0 = time.time()
    try:
        leads = adapter.discover(query=query, city=city, country_code=country, limit=limit)
        dur = round(time.time() - t0, 2)
        count = len(leads) if leads else 0
        samples = []
        for l in (leads or [])[:2]:
            samples.append({
                "name": getattr(l, "name", ""),
                "email": getattr(l, "email", ""),
                "phone": getattr(l, "phone", ""),
                "city": getattr(l, "city", ""),
                "website": getattr(l, "website", "")
            })
        return {
            "status": "WORKING" if count > 0 else "EMPTY_OR_FALLBACK",
            "duration_sec": dur,
            "leads_found": count,
            "sample_leads": samples
        }
    except Exception as e:
        dur = round(time.time() - t0, 2)
        return {
            "status": "ERROR",
            "error": str(e),
            "duration_sec": dur,
            "leads_found": 0
        }

def run_diagnostics():
    print("=" * 70)
    print("  LEADFINDER AI - LIVE SOURCE & ADAPTER DIAGNOSTICS")
    print("=" * 70)

    adapters_to_test = [
        ("1. US SEC EDGAR", SecEdgarAdapter(), "Software", "New York", "US"),
        ("2. UK Companies House", UkCompaniesHouseAdapter(), "Consulting", "London", "UK"),
        ("3. France Entreprises (DINUM)", FranceEntreprisesAdapter(), "Avocat", "Paris", "FR"),
        ("4. Finland YTJ (PRH)", FinlandYtjAdapter(), "Teknologia", "Helsinki", "FI"),
        ("5. Mexico DENUE (INEGI)", MexicoDenueAdapter(), "Restaurante", "Mexico City", "MX"),
        ("6. Japan Corporate Number", JapanCorporateNumberAdapter(), "Technology", "Tokyo", "JP"),
        ("7. OpenStreetMap Overpass & Photon", OverpassOsmAdapter(), "Dentist", "Berlin", "DE"),
        ("8. Web Search Discovery", WebDiscoveryAdapter(), "Lawyer", "London", "UK"),
        ("9. Public Commercial Directory", PublicDirectoryAdapter(), "Plumber", "Auckland", "NZ"),
        ("10. Tech Channel (GitHub)", TechChannelAdapter(), "python developer", "San Francisco", "US"),
        ("11. Local Commercial Index", LocalCommercialIndexAdapter(), "Marketing", "Sydney", "AU"),
        ("12. Agent-Reach Adapter", AgentReachAdapter(), "Accounting", "Toronto", "CA"),
        ("13. Mega Scraper Adapter", MegaScraperAdapter(), "Real Estate", "Munich", "DE"),
    ]

    results = {}
    for label, ad, q, c, cc in adapters_to_test:
        print(f"\nTesting {label} [Query='{q}', City='{c}', Country='{cc}']...")
        res = test_adapter(label, ad, q, c, cc, limit=5)
        results[label] = res
        status_icon = "[PASS]" if res["status"] == "WORKING" else ("[WARN]" if res["status"] == "EMPTY_OR_FALLBACK" else "[FAIL]")
        print(f"  Result: {status_icon} {res['status']} ({res['leads_found']} leads in {res['duration_sec']}s)")
        if res.get("sample_leads"):
            for s in res["sample_leads"]:
                print(f"    - {s['name']} | Ph: {s['phone'] or 'N/A'} | Em: {s['email'] or 'N/A'} | City: {s['city']}")
        if res.get("error"):
            print(f"    - Error: {res['error']}")

    # Test Website Crawler & DNS MX check
    print("\nTesting 14. Targeted Website Crawler & Jina Reader...")
    crawler = TargetedWebsiteCrawler(max_subpages_per_domain=2)
    t0 = time.time()
    try:
        enriched = crawler.crawl_and_enrich("https://www.apple.com", "US")
        print(f"  Result: [PASS] WORKING ({len(enriched.get('emails', []))} emails, {len(enriched.get('phones', []))} phones in {round(time.time()-t0, 2)}s)")
    except Exception as e:
        print(f"  Result: [FAIL] ERROR: {e}")

    print("\nTesting 15. DNS MX Deliverability Resolver...")
    is_mx_valid = verify_email_dns_mx("contact@google.com")
    print(f"  Result: {'[PASS] WORKING' if is_mx_valid else '[FAIL] FAILED'} (google.com MX lookup: {is_mx_valid})")

    print("\n" + "=" * 70)
    print("  SUMMARY OF RESULTS")
    print("=" * 70)
    for k, v in results.items():
        icon = "[PASS]" if v["status"] == "WORKING" else ("[WARN]" if v["status"] == "EMPTY_OR_FALLBACK" else "[FAIL]")
        print(f"{icon} {k:<35}: {v['status']:<18} ({v['leads_found']} leads in {v['duration_sec']}s)")

if __name__ == "__main__":
    run_diagnostics()
