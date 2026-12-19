# -*- coding: utf-8 -*-
"""
Public Directory Discovery Adapter for LeadFinder AI.
Harvests local businesses from national public B2B directories (YellowPages,
GelbeSeiten, Yell, Canada411, Goudengids, Seccion Amarilla) + shared geo cache.
"""

import time
import random
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from .directory_helper import fetch_directory_leads
from ..country_intelligence import get_country_config
from ..http_client import photon_search
from ..normalization import clean_company_name, normalize_domain


class PublicDirectoryAdapter(SourceAdapter):
    def __init__(self):
        super().__init__(
            source_id="public_directory",
            country_codes=["GLOBAL"],
            source_type="open_data",
            enabled=True,
        )

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=True,
            provides_email=False,
            provides_phone=True,
            provides_address=True,
            provides_industry=True,
            provides_registration_id=False,
            requires_api_key=False,
            requires_payment=False,
            license_notes="Public Commercial Directories (Permitted Web Discovery)",
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        target_city = city.strip() if city else random.choice(cfg.get("cities", ["New York"]))

        # 1. National B2B directories first (real phone numbers & websites!)
        candidates.extend(fetch_directory_leads(c_code, target_city, query, min(limit, 25)))

        # 2. Shared cached Photon supplement if yield is low
        if len(candidates) < min(limit, 15):
            for f in photon_search(f"{query} {target_city}", limit=min(limit, 40)):
                p = f.get("properties", {}) or {}
                name = clean_company_name(p.get("name", ""))
                if not name or len(name) < 2:
                    continue
                res_cc = (p.get("countrycode") or "").upper()
                if c_code != "GLOBAL" and res_cc and res_cc != c_code and {res_cc, c_code} != {"UK", "GB"}:
                    continue
                street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                postcode = p.get("postcode", "")
                loc_city = p.get("city") or p.get("town") or target_city
                website = p.get("website") or p.get("contact:website") or ""
                candidates.append(CandidateBusiness(
                    name=name,
                    website=website,
                    domain=normalize_domain(website) if website else "",
                    phone=p.get("phone") or p.get("contact:phone") or "",
                    email=p.get("email") or p.get("contact:email") or "",
                    address=", ".join(x for x in (street, postcode, loc_city, country_name) if x),
                    city=loc_city,
                    region=p.get("state", ""),
                    postal_code=postcode,
                    country_code=c_code,
                    industry=query,
                    source_id="public_directory",
                    source_url=website,
                    raw_data=p,
                ))

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No results from directory sources")
        return candidates[:limit]
