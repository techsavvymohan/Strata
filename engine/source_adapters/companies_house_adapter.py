# -*- coding: utf-8 -*-
"""
UK Companies House Public Data Adapter for LeadFinder AI.
Connects to the UK Government Companies House Public Data API
to discover active registered UK companies, company numbers, incorporation details, and SIC codes.
"""

import os
import time
import requests
import urllib.parse
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities


class UkCompaniesHouseAdapter(SourceAdapter):
    def __init__(self, api_key: str = ""):
        super().__init__(
            source_id="uk_companies_house",
            country_codes=["UK", "GB"],
            source_type="official_api",
            enabled=True
        )
        self.api_key = api_key or os.environ.get("COMPANIES_HOUSE_API_KEY", "")

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=False,
            provides_email=False,
            provides_phone=False,
            provides_address=True,
            provides_industry=True,
            provides_registration_id=True,
            requires_api_key=False,  # Has open public search or optional free key
            license_notes="UK Open Government Licence (OGL v3.0)"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []

        target_city = city.strip() if city else "London"
        search_term = f"{query} {target_city}".strip()
        encoded_query = urllib.parse.quote(search_term)

        # 1. If API key is configured, use official JSON API
        if self.api_key:
            url = f"https://api.company-information.service.gov.uk/search/companies?q={encoded_query}&items_per_page={min(limit, 50)}"
            headers = {
                "User-Agent": "LeadFinder-AI-OpenData/2.0 (research-crawler@leadfinder.local)",
                "Accept": "application/json"
            }
            auth = (self.api_key, "")
            try:
                r = requests.get(url, headers=headers, auth=auth, timeout=5)
                if r.status_code == 200:
                    data = r.json()
                    items = data.get("items", [])
                    for item in items:
                        status = item.get("company_status", "").lower()
                        if status and status != "active":
                            continue
                        name = item.get("title", "").strip()
                        if not name:
                            continue
                        company_num = item.get("company_number", "")
                        addr_snippet = item.get("address_snippet", "")
                        addr_obj = item.get("address", {})
                        postal_code = addr_obj.get("postal_code", "")
                        locality = addr_obj.get("locality", target_city)
                        premises = addr_obj.get("premises", "")
                        address_line_1 = addr_obj.get("address_line_1", "")
                        full_address = addr_snippet or ", ".join([p for p in [premises, address_line_1, locality, postal_code, "United Kingdom"] if p])

                        candidates.append(CandidateBusiness(
                            name=name.title(),
                            website="",
                            domain="",
                            phone="",
                            email="",
                            address=full_address,
                            city=locality,
                            region="",
                            postal_code=postal_code,
                            country_code="UK",
                            industry=query,
                            registration_id=company_num,
                            source_id="uk_companies_house",
                            source_url=f"https://find-and-update.company-information.service.gov.uk/company/{company_num}",
                            raw_data=item
                        ))
            except Exception:
                pass

        # 2. Free Public Web Search (Zero API Key Required)
        if not candidates:
            try:
                from bs4 import BeautifulSoup
                public_url = f"https://find-and-update.company-information.service.gov.uk/search/companies?q={encoded_query}"
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
                r_pub = requests.get(public_url, headers=headers, timeout=5)
                if r_pub.status_code == 200:
                    soup = BeautifulSoup(r_pub.text, "html.parser")
                    results = soup.find_all("li", class_="type-company")
                    for li in results[:limit]:
                        a_tag = li.find("a")
                        if not a_tag:
                            continue
                        name = a_tag.text.strip()
                        link = a_tag.get("href", "")
                        company_num = link.split("/")[-1] if "/" in link else ""
                        paragraphs = [p.text.strip() for p in li.find_all("p")]
                        
                        # Check status from snippet (e.g. 'Dissolved')
                        is_active = True
                        address = ""
                        for p in paragraphs:
                            if "Dissolved" in p or "Closed" in p:
                                is_active = False
                            elif any(loc in p for loc in ["London", "United Kingdom", "England", "Scotland", "Wales", target_city]) or len(p) > 10:
                                address = p

                        if not is_active:
                            continue
                        # Filter out unrelated fuzzy matches (e.g. "Yates Rail Ltd." for "forex traders",
                        # "London Seoul Limited" for "seo") using word-boundary checks.
                        import re as _re
                        name_low = name.lower()
                        q_words = [w.lower() for w in (query or "").split() if len(w) >= 3]
                        if q_words and not any(
                            _re.search(rf"\b{_re.escape(w)}\b" if len(w) <= 3 else rf"\b{_re.escape(w[:5])}", name_low)
                            for w in q_words
                        ):
                            continue

                        candidates.append(CandidateBusiness(
                            name=name.title(),
                            website="",
                            domain="",
                            phone="",
                            email="",
                            address=address or f"{target_city}, United Kingdom",
                            city=target_city,
                            country_code="UK",
                            industry=query,
                            registration_id=company_num,
                            source_id="uk_companies_house",
                            source_url=f"https://find-and-update.company-information.service.gov.uk{link}" if link else "",
                            confidence=0.95
                        ))
            except Exception:
                pass

        # 3. Geo-Discovery Fallback (shared cached Photon)
        if not candidates:
            from ..http_client import photon_search
            for f in photon_search(f"{query} {target_city}", limit=limit):
                p = f.get("properties", {}) or {}
                c_name = p.get("name", "")
                if not c_name:
                    continue
                candidates.append(CandidateBusiness(
                    name=c_name,
                    website=p.get("website", ""),
                    phone=p.get("phone", ""),
                    email=p.get("email", ""),
                    address=f"{p.get('street', '')} {p.get('city', target_city)}, United Kingdom".strip(),
                    city=p.get("city", target_city),
                    country_code="UK",
                    industry=query,
                    source_id="uk_companies_house",
                    source_url="",
                ))

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No candidates found")

        return candidates
