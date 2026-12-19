# -*- coding: utf-8 -*-
"""
Web Search Discovery Adapter for LeadFinder AI.
Uses shared single-flight cached Photon/Nominatim lookups + national directory fallback.
"""

import time
import random
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from .directory_helper import fetch_directory_leads
from ..country_intelligence import get_country_config
from ..http_client import photon_search, nominatim_search
from ..normalization import clean_company_name, normalize_domain


class WebDiscoveryAdapter(SourceAdapter):
    def __init__(self):
        super().__init__(
            source_id="web_discovery",
            country_codes=["GLOBAL"],
            source_type="web_discovery",
            enabled=True,
        )

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=True,
            provides_email=False,
            provides_phone=False,
            provides_address=True,
            provides_industry=True,
            license_notes="Public Web Discovery",
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        target_city = city.strip() if city else ("" if c_code == "GLOBAL" else random.choice(cfg.get("cities", ["New York"])))
        q_str = f"{query} {target_city}".strip()

        # 1. Shared cached Photon
        for f in photon_search(q_str, limit=min(limit, 50)):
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
                source_id="web_discovery",
                source_url=website,
                raw_data=p,
            ))

        # 2. Shared cached Nominatim fallback
        if len(candidates) < min(limit, 15):
            for pl in nominatim_search(q_str, country_code=c_code, limit=20):
                p_name = clean_company_name(pl.get("name") or pl.get("display_name", "").split(",")[0])
                if not p_name or len(p_name) < 2:
                    continue
                addr = pl.get("address", {}) or {}
                ext = pl.get("extratags", {}) or {}
                loc_city = addr.get("city") or addr.get("town") or addr.get("village") or target_city
                street = f"{addr.get('road', '')} {addr.get('house_number', '')}".strip()
                website = ext.get("website") or ext.get("contact:website") or ""
                candidates.append(CandidateBusiness(
                    name=p_name,
                    website=website,
                    domain=normalize_domain(website) if website else "",
                    phone=ext.get("phone") or ext.get("contact:phone") or "",
                    email=ext.get("email") or ext.get("contact:email") or "",
                    address=", ".join(filter(None, [street, addr.get("postcode", ""), loc_city, country_name])),
                    city=loc_city,
                    postal_code=addr.get("postcode", ""),
                    country_code=c_code,
                    industry=query,
                    source_id="web_discovery",
                    source_url=website,
                    raw_data=pl,
                ))

        # 3. National directory fallback
        if len(candidates) < min(limit, 10):
            for dl in fetch_directory_leads(c_code, target_city, query, limit - len(candidates)):
                dl.source_id = "web_discovery"
                candidates.append(dl)

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No results from web discovery sources")
        return candidates[:limit]
