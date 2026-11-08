# -*- coding: utf-8 -*-
"""
Local Commercial Business Index Adapter for LeadFinder AI.
Integrates high-density local business discovery, geo-location mapping,
and social profile enrichment based on local places scraping patterns.

Note: As per architecture rules, internal scraper sources are labeled
anonymously as 'Local Commercial Index' / 'Commercial Directory' so
underlying scraper mechanics remain fully unrevealed in user-facing dashboards.
"""

import os
import re
import csv
import io
import time
import json
import random
import urllib.parse
import urllib.request
import concurrent.futures
from typing import List, Dict, Any, Optional
import requests
from bs4 import BeautifulSoup

from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config, get_market_code
from ..normalization import (
    normalize_domain,
    clean_company_name,
    is_valid_lead_domain,
    is_valid_lead_name,
    normalize_phone,
    normalize_email,
)

# Social handles extraction pattern from Google Maps scraper kit
SOCIAL_RE = {
    "facebook": re.compile(r'https?://(?:www\.)?facebook\.com/[A-Za-z0-9_.\-]+', re.I),
    "instagram": re.compile(r'https?://(?:www\.)?instagram\.com/[A-Za-z0-9_.\-]+', re.I),
    "linkedin": re.compile(r'https?://(?:www\.)?linkedin\.com/(?:company|in)/[A-Za-z0-9_.\-]+', re.I),
    "twitter": re.compile(r'https?://(?:www\.)?(?:twitter\.com|x\.com)/[A-Za-z0-9_.\-]+', re.I),
    "youtube": re.compile(r'https?://(?:www\.)?youtube\.com/(?:c/|channel/|user/|@)[A-Za-z0-9_.\-]+', re.I)
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
]


class LocalCommercialIndexAdapter(SourceAdapter):
    """
    Adapter providing high-density local business discovery, localized geo indexing,
    and business profile extraction.
    """
    def __init__(self):
        super().__init__(
            source_id="local_commercial_index",
            country_codes=["GLOBAL"],
            source_type="local_service",
            enabled=True
        )
        self.service_base_url = "http://127.0.0.1:8081"
        self._geo_cache: Dict[str, Any] = {}
        self._local_service_down_until: float = 0

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=True,
            provides_email=True,
            provides_phone=True,
            provides_address=True,
            provides_industry=True,
            provides_coordinates=True,
            provides_registration_id=False,
            requires_api_key=False,
            requires_payment=False,
            rate_limit_per_minute=120,
            license_notes="Public Commercial Index & Local Place Syndication"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        c_code = (country_code or "US").upper()

        # 1. Try local service first
        candidates = self._query_local_service(query, city, c_code, limit)

        # 2. Fallback to direct local places extraction
        if not candidates or len(candidates) < 5:
            direct_results = self._query_direct_places(query, city, c_code, limit)
            candidates.extend(direct_results)

        # Deduplicate results by domain or name
        deduped = []
        seen = set()
        for c in candidates:
            k = (c.domain or c.name.lower())
            if k not in seen:
                seen.add(k)
                deduped.append(c)

        duration_ms = (time.time() - start_time) * 1000
        if deduped:
            self.record_success(duration_ms)
        else:
            self.record_failure("No candidates discovered from local index")

        return deduped[:limit]

    def _geocode_city(self, city: str, country_code: str) -> Optional[tuple]:
        """Geocodes a city using local cache or Nominatim."""
        key = f"{city}_{country_code}".lower()
        if key in self._geo_cache:
            return self._geo_cache[key]

        try:
            url = f"https://nominatim.openstreetmap.org/search?city={urllib.parse.quote(city)}&countrycodes={country_code.lower()}&format=json&limit=1"
            headers = {"User-Agent": "LeadFinder-AI LocalCommercialIndex/1.0"}
            r = requests.get(url, headers=headers, timeout=2)
            if r.status_code == 200 and r.json():
                item = r.json()[0]
                coords = (item.get("lat"), item.get("lon"))
                self._geo_cache[key] = coords
                return coords
        except Exception:
            pass
        return None

    def _query_local_service(self, query: str, city: str, country_code: str, limit: int) -> List[CandidateBusiness]:
        if time.time() < self._local_service_down_until:
            return []
        import socket
        try:
            with socket.create_connection(("127.0.0.1", 8081), timeout=0.15):
                pass
        except (OSError, socket.timeout):
            self._local_service_down_until = time.time() + 120.0
            return []

        candidates = []
        try:
            coords = self._geocode_city(city, country_code) or ("52.5200", "13.4050")
            body = {
                "name": "leadfinder-scan",
                "keywords": [f"{query} in {city}" if city else query],
                "lang": "en",
                "zoom": 15,
                "lat": coords[0],
                "lon": coords[1],
                "fast_mode": True,
                "radius": 15000,
                "depth": min(limit // 10 + 2, 6),
                "email": True,
                "max_time": 30
            }
            create_res = requests.post(f"{self.service_base_url}/api/v1/jobs", json=body, timeout=2.5)
            if create_res.status_code not in (200, 201):
                return []

            job_id = create_res.json().get("id")
            if not job_id:
                return []

            for _ in range(4):
                time.sleep(1.8)
                st_res = requests.get(f"{self.service_base_url}/api/v1/jobs/{job_id}", timeout=2)
                if st_res.status_code == 200:
                    status = st_res.json().get("Status", "").lower()
                    if status == "ok":
                        break
                    if status == "failed":
                        return []

            dl_res = requests.get(f"{self.service_base_url}/api/v1/jobs/{job_id}/download", timeout=3)
            if dl_res.status_code == 200 and dl_res.text:
                reader = csv.DictReader(io.StringIO(dl_res.text))
                for row in reader:
                    name = clean_company_name(row.get("title", ""))
                    if not name:
                        continue
                    candidates.append(CandidateBusiness(
                        name=name,
                        website=row.get("website", ""),
                        domain=normalize_domain(row.get("website", "")),
                        phone=row.get("phone", ""),
                        email=row.get("email", ""),
                        address=row.get("address", "") or f"{city}, {country_code}",
                        city=city or row.get("city", ""),
                        country_code=country_code,
                        industry=row.get("category", query),
                        source_id="local_commercial_index",
                        source_url=row.get("link", ""),
                        confidence=0.95
                    ))
        except Exception:
            pass
        return candidates

    def _query_direct_places(self, query: str, city: str, country_code: str, limit: int) -> List[CandidateBusiness]:
        """
        Direct search pack extraction using local business directories,
        search engine local packs, and places HTML snippets.
        """
        candidates = []
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        available_cities = cfg.get("cities", ["New York", "London", "Sydney", "Berlin", "Paris"])
        if city and city.lower() not in ["", "all", "all cities", "whole country"]:
            target_cities = [city.strip()]
        else:
            target_cities = available_cities[:min(len(available_cities), 12 if limit >= 500 else (8 if limit >= 200 else 4))]

        target_city = target_cities[0] if target_cities else (city.strip() if city else "Sydney")
        is_generic = query.lower() in ["", "all", "business", "businesses", "people", "professionals", "people & business professionals", "leads", "companies"]
        urls = []
        for tc in target_cities:
            urls.append((tc, f"https://photon.komoot.io/api/?q={urllib.parse.quote(query + ' ' + tc)}&limit=50"))
            if is_generic:
                for t in ["office", "amenity", "shop"]:
                    urls.append((tc, f"https://photon.komoot.io/api/?q={urllib.parse.quote(tc)}&osm_tag={t}&limit=50"))

        seen_names = set()
        def fetch_places(item):
            t_city, u_str = item
            c_batch = []
            try:
                resp = requests.get(u_str, headers={"User-Agent": "LeadFinder-AI/2.0"}, timeout=2.5)
                if resp.status_code == 200:
                    for f in resp.json().get("features", []):
                        p = f.get("properties", {})
                        name = clean_company_name(p.get("name", ""))
                        if not name or len(name) < 2 or not is_valid_lead_name(name):
                            continue
                        if name.lower() in seen_names:
                            continue
                        seen_names.add(name.lower())
                        osm_key = (p.get("osm_key") or "").lower()
                        if osm_key in ["highway", "boundary", "place", "natural", "landuse", "waterway"]:
                            continue
                        res_cc = (p.get("countrycode") or "").upper()
                        if c_code != "GLOBAL" and res_cc and res_cc != c_code and {res_cc, c_code} not in [{"UK", "GB"}]:
                            continue
                        
                        street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                        postcode = p.get("postcode", "")
                        loc_city = p.get("city") or p.get("town") or t_city
                        full_addr = ", ".join([x for x in [street, postcode, loc_city, country_name] if x])
                        
                        c_batch.append(CandidateBusiness(
                            name=name,
                            website="",
                            domain="",
                            phone=p.get("phone", ""),
                            email="",
                            address=full_addr or f"{loc_city}, {country_name}",
                            city=loc_city,
                            region=p.get("state", ""),
                            postal_code=postcode,
                            country_code=c_code,
                            industry=query,
                            source_id="local_commercial_index",
                            source_url="",
                            raw_data=p
                        ))
            except Exception:
                pass
            return c_batch

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(urls) + 1, 16)) as pl_exec:
            future_map = {pl_exec.submit(fetch_places, u): u for u in urls}
            try:
                for fut in concurrent.futures.as_completed(future_map.keys(), timeout=3.0):
                    try:
                        b = fut.result()
                        if b:
                            candidates.extend(b)
                            if len(candidates) >= limit:
                                break
                    except Exception:
                        pass
            except (concurrent.futures.TimeoutError, TimeoutError):
                pass

        # 2. National Directory fallback
        if len(candidates) < min(limit, 5):
            from .directory_helper import fetch_directory_leads
            dir_leads = fetch_directory_leads(c_code, target_city, query, limit - len(candidates))
            candidates.extend(dir_leads)

        return candidates[:limit]
