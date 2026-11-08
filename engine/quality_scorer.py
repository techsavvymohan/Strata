# -*- coding: utf-8 -*-
"""
Transparent Quality Scoring Engine for LeadFinder AI.
Evaluates leads on a 0-100 scale based on contact availability, website verification,
country confidence, address completeness, and source reliability.
"""

from typing import Dict, Any, Tuple


def calculate_lead_quality(lead: Dict[str, Any], country_confidence: float = 1.0) -> Tuple[int, str, Dict[str, int]]:
    """
    Computes a transparent 0-100 quality score and tier for a lead.
    Returns: (score, tier, breakdown_dict)
    """
    score = 0
    breakdown = {}

    # 1. Official Website Confirmed (+20 pts)
    website = (lead.get("website") or lead.get("domain") or "").strip()
    if website:
        score += 20
        breakdown["official_website"] = 20

    # 2. Country Confidently Validated (+15 pts)
    if country_confidence >= 0.7:
        score += 15
        breakdown["country_validated"] = 15
    elif country_confidence >= 0.3:
        score += 10
        breakdown["country_validated"] = 10

    # 3. Public Business Email Found (+20 pts)
    email = (lead.get("email") or "").strip()
    if email and "@" in email:
        score += 20
        breakdown["business_email"] = 20

    # 4. Public Business Phone Found (+15 pts)
    phone = (lead.get("phone") or "").strip()
    if phone:
        score += 15
        breakdown["business_phone"] = 15

    # 5. Address Confirmed (+10 pts)
    address = (lead.get("address") or lead.get("current_city") or "").strip()
    if len(address) > 10:
        score += 10
        breakdown["address_complete"] = 10
    elif address:
        score += 5
        breakdown["address_partial"] = 5

    # 6. Source Reliability (+10 pts)
    source = str(lead.get("source") or lead.get("source_id") or "").lower()
    if any(s in source for s in ["denue", "ytj", "companies_house", "corporate_number"]):
        score += 10
        breakdown["official_registry_bonus"] = 10
    elif "osm" in source or "overpass" in source:
        score += 10
        breakdown["osm_directory_bonus"] = 10
    else:
        score += 5
        breakdown["web_discovery_bonus"] = 5

    # 7. Registration ID Present (+10 pts)
    reg_id = (lead.get("registration_id") or "").strip()
    if reg_id:
        score += 10
        breakdown["official_registration_id"] = 10

    final_score = min(100, score)

    # Assign Quality Tier
    if final_score >= 85 and email and phone:
        tier = "Platinum"
    elif final_score >= 70:
        tier = "Gold"
    elif final_score >= 50:
        tier = "Silver"
    else:
        tier = "Bronze"

    return final_score, tier, breakdown
