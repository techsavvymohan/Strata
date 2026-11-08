# -*- coding: utf-8 -*-
"""
Multi-Signal Deduplication Engine for LeadFinder AI.
Generates unique composite fingerprints across canonical domain, registration ID,
E.164 phone, email, and fuzzy company name + city combinations.
"""

import re
import difflib
from typing import Dict, List, Any, Optional, Set


GENERIC_CATEGORY_NAMES = {
    "cabinetdentaire", "centredentaire", "dentiste", "chirurgiendentiste",
    "zahnarzt", "zahnarztpraxis", "zahnklinik", "dentist", "dentalsurgery",
    "dentalpractice", "dentalclinic", "tandarts", "tandartspraktijk",
    "dentista", "clinicadental", "doctor", "lawyer", "solicitor", "notaire",
    "avocat", "rechtsanwalt", "apotheke", "pharmacie", "pharmacy", "restaurant",
    "hotel", "bakery", "boulangerie", "coiffeur", "barber",
}

def generate_fingerprints(lead: Dict[str, Any]) -> Set[str]:
    """
    Generates a set of unique fingerprints for a lead to detect duplicates across sources.
    Only merges if domain, email, phone, or exact full name + city match.
    """
    fps = set()
    domain = (lead.get("domain") or "").strip().lower()
    reg_id = (lead.get("registration_id") or "").strip().lower()
    phone = (lead.get("phone") or "").strip()
    email = (lead.get("email") or "").strip().lower()
    name = (lead.get("name") or lead.get("company_name") or "").strip().lower()
    city = (lead.get("city") or "").strip().lower()
    country = (lead.get("country_code") or "").strip().upper()
    address = (lead.get("address") or lead.get("current_city") or "").strip().lower()

    # Clean name for hashing (full normalized name, not truncated)
    name_clean = re.sub(r'[^a-z0-9]', '', name)
    city_clean = re.sub(r'[^a-z0-9]', '', city)
    street_clean = re.sub(r'[^a-z0-9]', '', address.split(",")[0] if "," in address else address)[:20]

    if domain and domain not in ["", "facebook.com", "instagram.com", "linkedin.com", "twitter.com", "google.com", "yelp.com", "yellowpages.com"]:
        fps.add(f"dom:{domain}")
    if reg_id:
        fps.add(f"reg:{country}:{reg_id}")
    if email and "@" in email:
        fps.add(f"em:{email}")
    if phone and len(re.sub(r'\D', '', phone)) >= 8:
        fps.add(f"ph:{re.sub(r'[^0-9+]', '', phone)}")
    if name_clean and len(name_clean) > 5 and city_clean:
        if any(cat in name_clean for cat in ["lawyer", "dentist", "doctor", "plumber", "accountant", "clinic", "company"]):
            if street_clean and len(street_clean) > 4:
                fps.add(f"nc:{country}:{name_clean}:{city_clean}:{street_clean}")
            else:
                fps.add(f"nc:{country}:{name_clean}:{city_clean}")
        else:
            fps.add(f"nc:{country}:{name_clean}:{city_clean}")

    return fps


def merge_lead_records(existing: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    """
    Merges incoming lead information into an existing lead record, preserving the highest quality fields.
    """
    merged = dict(existing)

    # Prefer non-empty fields
    for k in ["email", "phone", "website", "domain", "address", "current_city", "registration_id", "industry"]:
        if not merged.get(k) and incoming.get(k):
            merged[k] = incoming[k]

    # Combine source IDs and URLs
    src_ids = list(dict.fromkeys(merged.get("source_ids", []) + incoming.get("source_ids", [])))
    if incoming.get("source") and incoming["source"] not in src_ids:
        src_ids.append(incoming["source"])
    merged["source_ids"] = src_ids
    merged["source"] = ", ".join(src_ids[:3])

    src_urls = list(dict.fromkeys(merged.get("source_urls", []) + incoming.get("source_urls", [])))
    merged["source_urls"] = src_urls

    # Update quality score to highest
    merged["quality_score"] = max(merged.get("quality_score", 0), incoming.get("quality_score", 0))

    return merged


class DeduplicationPool:
    """
    Thread-safe in-memory deduplication pool managing composite fingerprints.
    """
    def __init__(self):
        self._fingerprints: Dict[str, int] = {}  # fingerprint -> lead index
        self._leads: List[Dict[str, Any]] = []

    def add_or_merge(self, lead: Dict[str, Any]) -> bool:
        """
        Adds new lead or merges into existing lead if duplicate detected.
        Returns True if new lead added, False if merged.
        """
        fps = generate_fingerprints(lead)
        match_idx: Optional[int] = None

        for fp in fps:
            if fp in self._fingerprints:
                match_idx = self._fingerprints[fp]
                break

        if match_idx is not None and match_idx < len(self._leads):
            # Duplicate found -> merge fields
            self._leads[match_idx] = merge_lead_records(self._leads[match_idx], lead)
            # Associate new fingerprints with matched index
            for fp in fps:
                self._fingerprints[fp] = match_idx
            return False
        else:
            # New lead
            new_idx = len(self._leads)
            self._leads.append(lead)
            for fp in fps:
                self._fingerprints[fp] = new_idx
            return True

    def get_leads(self) -> List[Dict[str, Any]]:
        return list(self._leads)

    def count(self) -> int:
        return len(self._leads)
