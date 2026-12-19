# -*- coding: utf-8 -*-
"""
Agent-Reach Source Adapter for LeadFinder AI.
Uses shared single-flight cached geo lookups and directory fallback.
"""

import time
import concurrent.futures
from typing import List, Dict, Any

from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from .directory_helper import fetch_directory_leads
from ..country_intelligence import get_country_config
from ..http_client import photon_search
from ..normalization import (
    clean_company_name,
    normalize_domain,
    normalize_email,
    normalize_phone,
    is_valid_lead_domain,
    is_valid_lead_name,
)


class AgentReachAdapter(SourceAdapter):
    def __init__(self):
        super().__init__(
            source_id="agent_reach",
            country_codes=["GLOBAL"],
            source_type="multi_channel_reach",
            enabled=True,
        )

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=True,
            provides_email=True,
            provides_phone=True,
            provides_address=True,
            provides_industry=True,
            provides_registration_id=False,
            requires_api_key=False,
            requires_payment=False,
            rate_limit_per_minute=180,
            license_notes="Public / Open Data",
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        c_code = (country_code or "GLOBAL").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        target_city = city.strip() if city else ("" if c_code == "GLOBAL" else cfg.get("cities", [country_name])[0])

        candidates: List[CandidateBusiness] = []
        seen_names = set()
        search_terms = [f"{query}"] if (c_code == "GLOBAL" and not target_city) else [f"{query} {target_city}".strip(), f"{query} {country_name}".strip()]

        def fetch_term(term: str) -> List[Dict[str, Any]]:
            leads: List[Dict[str, Any]] = []
            for f in photon_search(term, limit=max(15, limit // 2)):
                p = f.get("properties", {}) or {}
                name = clean_company_name(p.get("name", ""))
                if not name or len(name) < 2 or not is_valid_lead_name(name):
                    continue
                res_cc = (p.get("countrycode") or "").upper()
                if c_code != "GLOBAL" and res_cc and res_cc != c_code and {res_cc, c_code} != {"UK", "GB"}:
                    continue
                street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                postcode = p.get("postcode", "")
                loc_city = p.get("city") or p.get("town") or target_city
                leads.append({
                    "name": name,
                    "website": p.get("website") or p.get("contact:website") or "",
                    "email": p.get("email") or p.get("contact:email") or "",
                    "phone": p.get("phone") or p.get("contact:phone") or "",
                    "address": ", ".join(x for x in (street, postcode, loc_city, country_name) if x),
                    "city": loc_city,
                    "region": p.get("state", ""),
                    "postal_code": postcode,
                    "raw_props": p,
                })
            return leads

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            for term_results in pool.map(fetch_term, search_terms):
                for item in term_results:
                    name_key = item["name"].lower().strip()
                    if name_key in seen_names:
                        continue
                    seen_names.add(name_key)
                    web = item.get("website", "")
                    dom = normalize_domain(web) if web else ""
                    em = normalize_email(item.get("email", ""))
                    ph = item.get("phone", "")
                    e164, disp_ph, _ = normalize_phone(ph, c_code) if ph else ("", "", "")
                    candidates.append(CandidateBusiness(
                        name=item["name"],
                        website=web if "linkedin.com" not in web and "facebook.com" not in web else "",
                        domain=dom if dom and is_valid_lead_domain(dom) else "",
                        phone=disp_ph or e164,
                        email=em,
                        address=item["address"] or f"{target_city}, {country_name}",
                        city=item["city"] or target_city,
                        region=item["region"],
                        postal_code=item["postal_code"],
                        country_code=c_code,
                        industry=query,
                        source_id="agent_reach",
                        source_url=web,
                        confidence=0.90,
                        raw_data=item["raw_props"],
                    ))
                    if len(candidates) >= limit:
                        break
                if len(candidates) >= limit:
                    break

        if len(candidates) < min(limit, 5):
            for dl in fetch_directory_leads(c_code, target_city, query, limit - len(candidates)):
                dl.source_id = "agent_reach"
                candidates.append(dl)

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No candidates from agent_reach")
        return candidates[:limit]
