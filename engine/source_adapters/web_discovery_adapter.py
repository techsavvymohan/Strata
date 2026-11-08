# -*- coding: utf-8 -*-
"""
Web Search Discovery Adapter for LeadFinder AI.
Discovers official candidate business domains and profiles using permitted search
and DuckDuckGo HTML parsing across localized country query templates.
"""

import re
import time
import random
import requests
import urllib.parse
import concurrent.futures
from bs4 import BeautifulSoup
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config, get_market_code
from ..normalization import normalize_domain, clean_company_name, is_valid_lead_domain

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
]

_PHOTON_DOWN_UNTIL = 0


class WebDiscoveryAdapter(SourceAdapter):
    def __init__(self):
        super().__init__(
            source_id="web_discovery",
            country_codes=["GLOBAL"],
            source_type="web_discovery",
            enabled=True
        )

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=True,
            provides_email=False,
            provides_phone=False,
            provides_address=True,
            provides_industry=True,
            license_notes="Public Web Discovery"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        target_city = city.strip() if city else random.choice(cfg.get("cities", ["New York"]))

        # 1. Photon Geocoder (with circuit breaker)
        global _PHOTON_DOWN_UNTIL
        if time.time() > _PHOTON_DOWN_UNTIL:
            try:
                q_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query + ' ' + target_city)}&limit={min(limit, 60)}"
                r = requests.get(q_url, headers={"User-Agent": "LeadFinder-AI/2.0"}, timeout=(0.8, 1.8))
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
                            source_id="web_discovery",
                            source_url="",
                            raw_data=p
                        ))
                elif r.status_code in (429, 500, 502, 503, 504):
                    _PHOTON_DOWN_UNTIL = time.time() + 90.0
            except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError, requests.exceptions.Timeout):
                _PHOTON_DOWN_UNTIL = time.time() + 90.0
            except Exception:
                pass

        # 2. Nominatim Fallback if yield is low
        if len(candidates) < min(limit, 20):
            try:
                nom_url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(query + ' ' + target_city)}&countrycodes={c_code.lower()}&format=jsonv2&addressdetails=1&limit=20"
                r_nom = requests.get(nom_url, headers={"User-Agent": "LeadFinder-AI/2.0"}, timeout=2.5)
                if r_nom.status_code == 200:
                    for pl in r_nom.json():
                        p_name = pl.get("name") or pl.get("display_name", "").split(",")[0]
                        p_name = clean_company_name(p_name)
                        if not p_name or len(p_name) < 2:
                            continue
                        addr = pl.get("address", {})
                        loc_city = addr.get("city") or addr.get("town") or addr.get("village") or target_city
                        street = f"{addr.get('road', '')} {addr.get('house_number', '')}".strip()
                        postcode = addr.get("postcode", "")
                        full_addr = ", ".join(filter(None, [street, postcode, loc_city, country_name]))
                        candidates.append(CandidateBusiness(
                            name=p_name,
                            website="",
                            domain="",
                            phone="",
                            email="",
                            address=full_addr,
                            city=loc_city,
                            postal_code=postcode,
                            country_code=c_code,
                            industry=query,
                            source_id="web_discovery",
                            source_url="",
                            raw_data=pl
                        ))
            except Exception:
                pass

        # 3. National Directory Fallback
        if len(candidates) < min(limit, 20):
            from .directory_helper import fetch_directory_leads
            dir_leads = fetch_directory_leads(c_code, target_city, query, limit - len(candidates))
            for dl in dir_leads:
                dl.source_id = "web_discovery"
                candidates.append(dl)

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No results from web discovery sources")

        return candidates[:limit]
