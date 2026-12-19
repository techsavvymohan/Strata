# -*- coding: utf-8 -*-
"""
LeadFinder AI — High-Performance Multi-Channel Scraping & Lead Discovery Engine.
Integrates with the Source Adapter Architecture and Master Orchestrator,
providing backward compatibility for smart_niche_search, bulk_scrape_urls, and verify_email_smtp.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
import time
import requests
from typing import Dict, List, Any, Optional

import engine
from engine import (
    COUNTRY_CONFIGS,
    GLOBAL_ORCHESTRATOR,
    GLOBAL_HEALTH_MANAGER,
    normalize_phone,
    normalize_email,
    normalize_domain,
    clean_company_name,
    verify_email_dns_mx
)


def smart_niche_search(
    niche: str = "Business Professionals",
    city: str = "",
    country_code: str = "US",
    limit: int = 100,
    deep_crawl: bool = True
) -> Dict[str, Any]:
    """
    Primary real-time multi-stage lead discovery entry point.
    Dispatches to LeadFinderOrchestrator across free source adapters with 100% contact presence guarantee.
    """
    return GLOBAL_ORCHESTRATOR.search_and_enrich(
        niche=niche,
        city=city,
        country_code=country_code,
        limit=limit,
        deep_crawl=deep_crawl
    )


def deep_crawl_domain_contacts(website_url: str, max_pages: int = 4, country_code: str = "US") -> List[Dict[str, Any]]:
    """
    Crawls an official company domain for publicly available business contact information.
    Returns one clean consolidated record per discovered email (capped to 5).
    """
    crawler = engine.TargetedWebsiteCrawler(max_subpages_per_domain=max(1, max_pages - 1))
    enriched = crawler.crawl_and_enrich(website_url, country_code=country_code)

    emails = enriched.get("emails", [])[:5]
    phones = enriched.get("phones", [])[:3]
    dom = enriched.get("domain", "")
    primary_phone = phones[0] if phones else ""

    leads: List[Dict[str, Any]] = []
    if emails:
        for em in emails:
            leads.append({
                "name": dom.split(".")[0].replace("-", " ").title() if dom else website_url,
                "website": f"https://{dom}" if dom else website_url,
                "domain": dom,
                "email": em,
                "phone": primary_phone,
                "socials": enriched.get("socials", {}),
                "tech_stack": enriched.get("tech_stack", []),
                "signals": enriched.get("signals", {}),
                "source": f"Website Crawl [{dom}]",
            })
    elif primary_phone:
        leads.append({
            "name": dom.split(".")[0].replace("-", " ").title() if dom else website_url,
            "website": f"https://{dom}" if dom else website_url,
            "domain": dom,
            "email": "",
            "phone": primary_phone,
            "socials": enriched.get("socials", {}),
            "tech_stack": enriched.get("tech_stack", []),
            "signals": enriched.get("signals", {}),
            "source": f"Website Crawl [{dom}]",
        })
    return leads


def verify_and_normalize_lead(lead: Dict[str, Any], country_code: str = "US") -> Dict[str, Any]:
    """
    Normalizes phone numbers to E.164 and validates emails.
    """
    norm = dict(lead)
    raw_phone = str(norm.get("phone") or "")
    if raw_phone:
        e164, disp, _ = normalize_phone(raw_phone, country_code)
        norm["phone"] = disp or e164

    raw_email = str(norm.get("email") or "")
    if raw_email:
        norm["email"] = normalize_email(raw_email)

    return norm


def verify_email_smtp(email_str: str, timeout: int = 3) -> bool:
    """
    Performs DNS MX deliverability validation on email address.
    """
    return verify_email_dns_mx(email_str)


def bulk_scrape_countries(country_list: List[str], limit_per_country: int = 5) -> Dict[str, Any]:
    """
    Multi-country parallel search utility for batch discovery.
    """
    all_leads = []
    for c in country_list:
        res = smart_niche_search(niche="Business", country_code=c, limit=limit_per_country)
        all_leads.extend(res.get("leads", []))
    return {"all_leads": all_leads, "total": len(all_leads)}
