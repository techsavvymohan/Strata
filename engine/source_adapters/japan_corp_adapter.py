# -*- coding: utf-8 -*-
"""
Japan National Tax Agency Corporate Number Open Data Adapter for LeadFinder AI.
Connects to Japan's National Tax Agency (国税庁 法人番号公表サイト) Corporate Number Web API
to discover registered Japanese corporations, corporate numbers, prefectures, and addresses.
"""

import time
import requests
import urllib.parse
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..normalization import clean_company_name


class JapanCorporateNumberAdapter(SourceAdapter):
    def __init__(self, app_id: str = ""):
        super().__init__(
            source_id="japan_corporate_number",
            country_codes=["JP"],
            source_type="official_api",
            enabled=True
        )
        self.app_id = app_id

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=False,
            provides_email=False,
            provides_phone=False,
            provides_address=True,
            provides_industry=False,
            provides_registration_id=True,
            license_notes="Japan National Tax Agency Open Data Terms"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []

        target_city = city.strip() if city else "Tokyo"
        clean_query = urllib.parse.quote(query.strip())
        
        # 1. Official National Tax Agency API (if app_id configured)
        if self.app_id:
            url = f"https://api.houjin-bangou.nta.go.jp/4/name?name={clean_query}&type=12&mode=2&target=1&id={self.app_id}"
            headers = {
                "User-Agent": "LeadFinder-AI-OpenData/2.0 (research-crawler@leadfinder.local)",
                "Accept": "application/json, text/csv, */*"
            }
            try:
                r = requests.get(url, headers=headers, timeout=5)
                if r.status_code == 200:
                    data = r.json() if "json" in r.headers.get("Content-Type", "") else {}
                    corporations = data.get("corporation", []) if isinstance(data, dict) else []
                    for item in corporations[:limit]:
                        name = item.get("name", "").strip()
                        if not name:
                            continue
                        corp_num = item.get("corporateNumber", "")
                        pref = item.get("prefectureName", "")
                        city_name = item.get("cityName", target_city)
                        street = item.get("streetNumber", "")
                        full_address = ", ".join([p for p in [street, city_name, pref, "Japan"] if p])
                        candidates.append(CandidateBusiness(
                            name=name,
                            website="",
                            domain="",
                            phone="",
                            email="",
                            address=full_address,
                            city=city_name,
                            region=pref,
                            postal_code=item.get("postCode", ""),
                            country_code="JP",
                            industry=query,
                            registration_id=corp_num,
                            source_id="japan_corporate_number",
                            source_url=f"https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo={corp_num}",
                            raw_data=item
                        ))
            except Exception:
                pass

        # 2. Free Open-Data Commercial Engine (Photon + OpenStreetMap JP)
        if not candidates:
            try:
                ph_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query + ' ' + target_city)}&limit={limit}"
                r_ph = requests.get(ph_url, headers={"User-Agent": "LeadFinder-JP/2.0"}, timeout=3.0)
                if r_ph.status_code == 200:
                    for f in r_ph.json().get("features", []):
                        p = f.get("properties", {})
                        c_name = p.get("name", "")
                        if not c_name:
                            continue
                        loc_city = p.get("city") or p.get("town") or target_city
                        street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                        full_addr = ", ".join(filter(None, [street, loc_city, p.get("state", ""), "Japan"]))
                        candidates.append(CandidateBusiness(
                            name=c_name,
                            website=p.get("website", ""),
                            phone=p.get("phone", ""),
                            email=p.get("email", ""),
                            address=full_addr or f"{target_city}, Japan",
                            city=loc_city,
                            region=p.get("state", ""),
                            postal_code=p.get("postcode", ""),
                            country_code="JP",
                            industry=query,
                            source_id="japan_corporate_number",
                            source_url="",
                        ))
            except Exception:
                pass

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No candidates found")

        return candidates
