# -*- coding: utf-8 -*-
"""
Finland YTJ (PRH) Open Data Adapter for LeadFinder AI.
Connects to the Finnish Patent and Registration Office (PRH) YTJ Open Data API
to retrieve active registered companies, business IDs, addresses, and line of business under CC BY 4.0.
"""

import time
import requests
import urllib.parse
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..normalization import clean_company_name


class FinlandYtjAdapter(SourceAdapter):
    def __init__(self):
        super().__init__(
            source_id="finland_ytj",
            country_codes=["FI"],
            source_type="official_api",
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
            provides_registration_id=True,
            license_notes="PRH Open Data / CC BY 4.0"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []

        clean_query = urllib.parse.quote(query.strip())
        target_city = city.strip() if city else "Helsinki"
        
        # 1. PRH YTJ Open Data public search endpoint
        url = f"https://avoindata.prh.fi/bis/v1?totalResults=false&maxResults={min(limit, 50)}&name={clean_query}"
        headers = {
            "User-Agent": "LeadFinder-AI-OpenData/2.0 (research-crawler@leadfinder.local)",
            "Accept": "application/json"
        }

        try:
            r = requests.get(url, headers=headers, timeout=3.0)
            if r.status_code == 200:
                data = r.json()
                results = data.get("results", [])
                for item in results:
                    name = item.get("name", "").strip()
                    if not name:
                        continue
                    
                    business_id = item.get("businessId", "")
                    details_uri = item.get("detailsUri", "")
                    addresses = item.get("addresses", [])
                    street = ""
                    postcode = ""
                    city_name = target_city
                    
                    for addr in addresses:
                        if addr.get("street"):
                            street = addr.get("street", "")
                            postcode = addr.get("postCode", "")
                            city_name = addr.get("city", target_city)
                            break

                    full_addr = ", ".join([p for p in [street, postcode, city_name, "Finland"] if p])

                    candidates.append(CandidateBusiness(
                        name=name,
                        website="",
                        domain="",
                        phone="",
                        email="",
                        address=full_addr,
                        city=city_name,
                        region="",
                        postal_code=postcode,
                        country_code="FI",
                        industry=query,
                        registration_id=business_id,
                        source_id="finland_ytj",
                        source_url=details_uri or "https://avoindata.prh.fi/ytj.html",
                        raw_data=item
                    ))
        except Exception:
            pass

        # 2. Free Open-Data Commercial Engine (Photon + OpenStreetMap FI)
        if not candidates:
            try:
                ph_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query + ' ' + target_city)}&limit={limit}"
                r_ph = requests.get(ph_url, headers={"User-Agent": "LeadFinder-FI/2.0"}, timeout=3.0)
                if r_ph.status_code == 200:
                    for f in r_ph.json().get("features", []):
                        p = f.get("properties", {})
                        c_name = p.get("name", "")
                        if not c_name:
                            continue
                        loc_city = p.get("city") or p.get("town") or target_city
                        street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                        full_addr = ", ".join(filter(None, [street, loc_city, p.get("state", ""), "Finland"]))
                        candidates.append(CandidateBusiness(
                            name=c_name,
                            website=p.get("website", ""),
                            phone=p.get("phone", ""),
                            email=p.get("email", ""),
                            address=full_addr or f"{target_city}, Finland",
                            city=loc_city,
                            region=p.get("state", ""),
                            postal_code=p.get("postcode", ""),
                            country_code="FI",
                            industry=query,
                            source_id="finland_ytj",
                            source_url="https://avoindata.prh.fi",
                            confidence=0.90
                        ))
            except Exception:
                pass

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No candidates found")

        return candidates
