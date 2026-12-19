# -*- coding: utf-8 -*-
"""
Multi-Signal Deduplication Engine for LeadFinder AI.
Generates unique composite fingerprints across canonical domain, registration ID,
E.164 phone, email, and normalized company name + city combinations.
Smartly merges fields keeping personal/direct emails, socials, and buying signals.
"""

import re
from typing import Dict, List, Any, Optional, Set

_SOCIAL_GENERIC_DOMAINS = {
    "", "facebook.com", "instagram.com", "linkedin.com", "twitter.com",
    "x.com", "google.com", "yelp.com", "yellowpages.com", "github.com",
}
_GENERIC_INBOX_PREFIXES = (
    "info@", "contact@", "admin@", "support@", "office@", "sales@", "hello@", "enquiries@",
)
_CATEGORY_TOKENS = ("lawyer", "dentist", "doctor", "plumber", "accountant", "clinic", "company")


def generate_fingerprints(lead: Dict[str, Any]) -> Set[str]:
    """Generates unique composite fingerprints to detect duplicates across sources."""
    fps: Set[str] = set()
    domain = (lead.get("domain") or "").strip().lower()
    reg_id = (lead.get("registration_id") or "").strip().lower()
    phone = (lead.get("phone") or "").strip()
    email = (lead.get("email") or "").strip().lower()
    name = (lead.get("name") or lead.get("company_name") or "").strip().lower()
    city = (lead.get("city") or "").strip().lower()
    country = (lead.get("country_code") or "").strip().upper()
    address = (lead.get("address") or lead.get("current_city") or "").strip().lower()

    name_clean = re.sub(r"[^a-z0-9]", "", name)
    city_clean = re.sub(r"[^a-z0-9]", "", city)
    street_clean = re.sub(r"[^a-z0-9]", "", address.split(",")[0] if "," in address else address)[:20]

    if domain and domain not in _SOCIAL_GENERIC_DOMAINS:
        fps.add(f"dom:{domain}")
    if reg_id:
        fps.add(f"reg:{country}:{reg_id}")
    if email and "@" in email:
        fps.add(f"em:{email}")
    phone_digits = re.sub(r"\D", "", phone)
    if len(phone_digits) >= 8:
        fps.add(f"ph:{re.sub(r'[^0-9+]', '', phone)}")
    if name_clean and len(name_clean) > 5 and city_clean:
        if any(cat in name_clean for cat in _CATEGORY_TOKENS) and len(street_clean) > 4:
            fps.add(f"nc:{country}:{name_clean}:{city_clean}:{street_clean}")
        else:
            fps.add(f"nc:{country}:{name_clean}:{city_clean}")
    return fps


def _is_better_email(current: str, candidate: str) -> bool:
    """Prefer any email over empty, and personal/direct inboxes over generic info@."""
    if not candidate:
        return False
    if not current:
        return True
    cur_generic = current.lower().startswith(_GENERIC_INBOX_PREFIXES)
    cand_generic = candidate.lower().startswith(_GENERIC_INBOX_PREFIXES)
    return cur_generic and not cand_generic


def merge_lead_records(existing: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    """Merges incoming lead into existing record, keeping the highest-value fields."""
    merged = dict(existing)

    # Prefer better email (personal > generic > empty)
    if _is_better_email(merged.get("email", ""), incoming.get("email", "")):
        merged["email"] = incoming["email"]

    for k in ("phone", "website", "domain", "address", "current_city", "registration_id", "industry", "postal_code", "region"):
        if not merged.get(k) and incoming.get(k):
            merged[k] = incoming[k]

    # Prefer longer/more complete address
    if incoming.get("address") and len(incoming["address"]) > len(merged.get("address", "")) + 6:
        merged["address"] = incoming["address"]
        merged["current_city"] = incoming["address"]

    # Merge socials dict
    if incoming.get("socials"):
        socials = dict(merged.get("socials") or {})
        for sk, sv in incoming["socials"].items():
            if sv and not socials.get(sk):
                socials[sk] = sv
        merged["socials"] = socials

    # Combine source IDs and URLs
    src_ids = list(dict.fromkeys((merged.get("source_ids") or []) + (incoming.get("source_ids") or [])))
    if incoming.get("source") and incoming["source"] not in src_ids:
        src_ids.append(incoming["source"])
    merged["source_ids"] = src_ids
    merged["source"] = ", ".join(src_ids[:3])

    src_urls = list(dict.fromkeys((merged.get("source_urls") or []) + (incoming.get("source_urls") or [])))
    merged["source_urls"] = src_urls

    merged["quality_score"] = max(merged.get("quality_score", 0), incoming.get("quality_score", 0))
    return merged


class DeduplicationPool:
    """In-memory deduplication pool managing composite fingerprints."""
    def __init__(self):
        self._fingerprints: Dict[str, int] = {}
        self._leads: List[Dict[str, Any]] = []

    def add_or_merge(self, lead: Dict[str, Any]) -> bool:
        """Adds new lead or merges into existing duplicate. Returns True if newly added."""
        fps = generate_fingerprints(lead)
        match_idx: Optional[int] = None
        for fp in fps:
            if fp in self._fingerprints:
                match_idx = self._fingerprints[fp]
                break

        if match_idx is not None and match_idx < len(self._leads):
            self._leads[match_idx] = merge_lead_records(self._leads[match_idx], lead)
            for fp in fps:
                self._fingerprints[fp] = match_idx
            return False

        new_idx = len(self._leads)
        self._leads.append(lead)
        for fp in fps:
            self._fingerprints[fp] = new_idx
        return True

    def get_leads(self) -> List[Dict[str, Any]]:
        return list(self._leads)

    def count(self) -> int:
        return len(self._leads)
