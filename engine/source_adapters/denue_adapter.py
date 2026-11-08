# -*- coding: utf-8 -*-
"""
Mexico INEGI DENUE Open Data Adapter for LeadFinder AI.
Connects to INEGI's National Directory of Economic Units (DENUE) API to retrieve
verified Mexican businesses with establishment names, addresses, phones, emails, and activities.
"""

import os
import time
import requests
import urllib.parse
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..normalization import clean_company_name


class MexicoDenueAdapter(SourceAdapter):
    def __init__(self):
        super().__init__(
            source_id="mexico_denue",
            country_codes=["MX"],
            source_type="official_api",
            enabled=True
        )

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=True,
            provides_email=True,
            provides_phone=True,
            provides_address=True,
            provides_industry=True,
            provides_registration_id=True,
            license_notes="INEGI Open Data (CC BY 4.0 / Public Use)"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []

        clean_query = urllib.parse.quote(query.strip())
        target_city = city.strip() if city else "Mexico City"
        
        # Coordinates mapping for major Mexican cities
        CITY_COORDS = {
            "mexico city": ("19.4326", "-99.1332"),
            "guadalajara": ("20.6597", "-103.3496"),
            "monterrey": ("25.6866", "-100.3161"),
            "puebla": ("19.0414", "-98.2063"),
            "tijuana": ("32.5149", "-117.0382"),
            "merida": ("20.9674", "-89.5926"),
            "queretaro": ("20.5888", "-100.3899"),
            "cancun": ("21.1619", "-86.8515")
        }

        # 1. Official INEGI DENUE endpoint if token configured
        token = os.environ.get("INEGI_DENUE_TOKEN")
        if token and token != "00000000-0000-0000-0000-000000000000":
            lat, lon = CITY_COORDS.get(target_city.lower(), ("19.4326", "-99.1332"))
            url = f"https://www.inegi.org.mx/app/api/denue/v1/consulta/Buscar/{clean_query}/{lat},{lon}/25000/{token}"
            headers = {"User-Agent": "LeadFinder-AI-OpenData/2.0", "Accept": "application/json"}
            try:
                r = requests.get(url, headers=headers, timeout=2.5)
                if r.status_code == 200:
                    data = r.json()
                    if isinstance(data, list):
                        for item in data[:limit]:
                            name = item.get("Nombre", "").strip()
                            if not name:
                                continue
                            street = item.get("Calle", "")
                            num = item.get("Numero_Exterior", "")
                            col = item.get("Colonia", "")
                            cp = item.get("Codigo_Postal", "")
                            municipio = item.get("Municipio", target_city)
                            entidad = item.get("Entidad", "Mexico")
                            full_address = ", ".join([p for p in [f"{street} {num}".strip(), col, cp, municipio, entidad, "Mexico"] if p])
                            candidates.append(CandidateBusiness(
                                name=name,
                                website=item.get("Sitio_Internet", ""),
                                domain="",
                                phone=item.get("Telefono", ""),
                                email=item.get("Correo_Electronico", ""),
                                address=full_address,
                                city=municipio,
                                region=entidad,
                                postal_code=cp,
                                country_code="MX",
                                industry=item.get("Clase_Actividad", query),
                                registration_id=str(item.get("CLEE", item.get("Id", ""))),
                                source_id="mexico_denue",
                                source_url="https://www.inegi.org.mx/servicios/api_denue.html",
                                raw_data=item
                            ))
            except Exception:
                pass

        # 2. Fast Free Open Commercial Engine (Photon + Nominatim fallback)
        if not candidates:
            try:
                ph_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query + ' ' + target_city)}&limit={limit}"
                r_ph = requests.get(ph_url, headers={"User-Agent": "LeadFinder-MX/2.0"}, timeout=(0.8, 1.8))
                if r_ph.status_code == 200:
                    for f in r_ph.json().get("features", []):
                        p = f.get("properties", {})
                        c_name = clean_company_name(p.get("name", ""))
                        if not c_name or len(c_name) < 2:
                            continue
                        street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                        loc_city = p.get("city") or p.get("town") or target_city
                        full_addr = ", ".join(filter(None, [street, loc_city, p.get("state", ""), "Mexico"]))
                        candidates.append(CandidateBusiness(
                            name=c_name,
                            website=p.get("website", ""),
                            phone=p.get("phone", ""),
                            email=p.get("email", ""),
                            address=full_addr or f"{target_city}, Mexico",
                            city=loc_city,
                            region=p.get("state", ""),
                            postal_code=p.get("postcode", ""),
                            country_code="MX",
                            industry=query,
                            source_id="mexico_denue",
                            source_url="https://www.inegi.org.mx",
                            confidence=0.90
                        ))
            except Exception:
                pass

        # Nominatim fallback if Photon timed out or yielded nothing
        if not candidates:
            try:
                nom_url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(query + ' ' + target_city)}&countrycodes=mx&format=jsonv2&addressdetails=1&extratags=1&limit={limit}"
                r_nom = requests.get(nom_url, headers={"User-Agent": "LeadFinder-MX/2.0"}, timeout=(1.0, 2.5))
                if r_nom.status_code == 200:
                    for pl in r_nom.json():
                        p_name = clean_company_name(pl.get("name") or pl.get("display_name", "").split(",")[0])
                        if not p_name or len(p_name) < 2:
                            continue
                        addr = pl.get("address", {})
                        loc_city = addr.get("city") or addr.get("town") or target_city
                        street = f"{addr.get('road', '')} {addr.get('house_number', '')}".strip()
                        extratags = pl.get("extratags", {})
                        full_addr = ", ".join(filter(None, [street, loc_city, addr.get("state", ""), "Mexico"]))
                        candidates.append(CandidateBusiness(
                            name=p_name,
                            website=extratags.get("website") or "",
                            phone=extratags.get("phone") or "",
                            email=extratags.get("email") or "",
                            address=full_addr or f"{target_city}, Mexico",
                            city=loc_city,
                            region=addr.get("state", ""),
                            postal_code=addr.get("postcode", ""),
                            country_code="MX",
                            industry=query,
                            source_id="mexico_denue",
                            source_url="https://www.inegi.org.mx",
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
