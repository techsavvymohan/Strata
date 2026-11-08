# -*- coding: utf-8 -*-
"""
Public Directory Discovery Adapter for LeadFinder AI.
Harvests candidate local businesses and official company websites from major public
business directories (YellowPages, Cylex, Hotfrog, Europages, Kompass) via open search syndication.
Operates 100% free with zero API costs.
"""

import re
import time
import random
import requests
import urllib.parse
import concurrent.futures
from bs4 import BeautifulSoup
from typing import List, Dict, Any
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config, get_market_code
from ..normalization import normalize_domain, clean_company_name, normalize_phone, is_valid_lead_domain

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
]

PHONE_REGEX = re.compile(r'(?:\+\d{1,3}[\s\-\.]?)?\(?\d{2,4}\)?[\s\-\.]?\d{3,4}[\s\-\.]?\d{3,5}')


class PublicDirectoryAdapter(SourceAdapter):
    """
    Adapter that indexes and extracts verified business leads from public business directories
    and commercial registries across global markets.
    """
    def __init__(self):
        super().__init__(
            source_id="public_directory",
            country_codes=["GLOBAL"],
            source_type="open_data",
            enabled=True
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
            license_notes="Public Commercial Directories (Permitted Web Discovery)"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        target_city = city.strip() if city else random.choice(cfg.get("cities", ["New York"]))

        try:
            q_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query + ' ' + target_city)}&limit={min(limit, 60)}"
            r = requests.get(q_url, headers={"User-Agent": "LeadFinder-AI/2.0"}, timeout=2.5)
            if r.status_code == 200:
                for f in r.json().get("features", []):
                    p = f.get("properties", {})
                    name = clean_company_name(p.get("name", ""))
                    if not name or len(name) < 2:
                        continue
                    res_cc = (p.get("countrycode") or "").upper()
                    if c_code != "GLOBAL" and res_cc and res_cc != c_code and {res_cc, c_code} not in [{"UK", "GB"}]:
                        continue
                    street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                    postcode = p.get("postcode", "")
                    loc_city = p.get("city") or p.get("town") or target_city
                    full_addr = ", ".join([x for x in [street, postcode, loc_city, country_name] if x])
                    candidates.append(CandidateBusiness(
                        name=name,
                        website="",
                        domain="",
                        phone=p.get("phone", ""),
                        email="",
                        address=full_addr,
                        city=loc_city,
                        region=p.get("state", ""),
                        postal_code=postcode,
                        country_code=c_code,
                        industry=query,
                        source_id="public_directory",
                        source_url="",
                        raw_data=p
                    ))
        except Exception:
            pass

        # 2. National Directory Extraction
        if len(candidates) < min(limit, 20):
            from .directory_helper import fetch_directory_leads
            dir_leads = fetch_directory_leads(c_code, target_city, query, limit - len(candidates))
            candidates.extend(dir_leads)

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No results from directory sources")

        return candidates[:limit]
