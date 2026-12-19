# -*- coding: utf-8 -*-
"""
OpenStreetMap Overpass, Photon & Nominatim Adapter for LeadFinder AI.
Uses REAL Overpass QL city/tag queries (high phone/email/website density) plus
shared single-flight cached Photon & Nominatim lookups.
"""

import time
import random
import unicodedata
import urllib.parse
import concurrent.futures
from typing import List, Dict, Any, Tuple, Optional
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config, get_localized_synonyms
from ..http_client import photon_search, nominatim_search, overpass_query
from ..normalization import normalize_domain

# Instant zero-latency coordinates for major cities (avoids slow area["name"=...] lookups!)
_CITY_COORDS: Dict[str, Tuple[float, float]] = {
    "berlin": (52.5200, 13.4050), "munich": (48.1351, 11.5820), "hamburg": (53.5511, 9.9937),
    "frankfurt": (50.1109, 8.6821), "cologne": (50.9375, 6.9603), "stuttgart": (48.7758, 9.1829),
    "dusseldorf": (51.2277, 6.7735), "leipzig": (51.3397, 12.3731), "dresden": (51.0504, 13.7373),
    "london": (51.5074, -0.1278), "manchester": (53.4808, -2.2426), "birmingham": (52.4862, -1.8904),
    "leeds": (53.8008, -1.5491), "glasgow": (55.8642, -4.2518), "edinburgh": (55.9533, -3.1883),
    "bristol": (51.4545, -2.5879), "liverpool": (53.4084, -2.9916),
    "new york": (40.7128, -74.0060), "los angeles": (34.0522, -118.2437), "chicago": (41.8781, -87.6298),
    "houston": (29.7604, -95.3698), "miami": (25.7617, -80.1918), "san francisco": (37.7749, -122.4194),
    "dallas": (32.7767, -96.7970), "austin": (30.2672, -97.7431), "atlanta": (33.7490, -84.3880),
    "seattle": (47.6062, -122.3321), "boston": (42.3601, -71.0589), "denver": (39.7392, -104.9903),
    "toronto": (43.6532, -79.3832), "vancouver": (49.2827, -123.1207), "montreal": (45.5017, -73.5673),
    "sydney": (-33.8688, 151.2093), "melbourne": (-37.8136, 144.9631), "brisbane": (-27.4698, 153.0251),
    "auckland": (-36.8485, 174.7633), "wellington": (-41.2865, 174.7762), "christchurch": (-43.5321, 172.6362),
    "paris": (48.8566, 2.3522), "lyon": (45.7640, 4.8357), "marseille": (43.2965, 5.3698),
    "amsterdam": (52.3676, 4.9041), "rotterdam": (51.9244, 4.4777), "utrecht": (52.0907, 5.1214),
    "madrid": (40.4168, -3.7038), "barcelona": (41.3874, 2.1686), "rome": (41.9028, 12.4964),
    "milan": (45.4642, 9.1900), "vienna": (48.2082, 16.3738), "zurich": (47.3769, 8.5417),
    "brussels": (50.8503, 4.3517), "lisbon": (38.7223, -9.1393), "dublin": (53.3498, -6.2603),
    "mexico city": (19.4326, -99.1332), "guadalajara": (20.6597, -103.3496), "monterrey": (25.6866, -100.3161),
    "tokyo": (35.6762, 139.6503), "osaka": (34.6937, 135.5023), "singapore": (1.3521, 103.8198),
    "helsinki": (60.1699, 24.9384), "stockholm": (59.3293, 18.0686), "oslo": (59.9139, 10.7522),
    "copenhagen": (55.6761, 12.5683), "warsaw": (52.2297, 21.0122), "prague": (50.0755, 14.4378),
    "dubai": (25.2048, 55.2708), "sao paulo": (-23.5505, -46.6333), "buenos aires": (-34.6037, -58.3816),
    "mumbai": (19.0760, 72.8777), "bengaluru": (12.9716, 77.5946), "delhi": (28.6139, 77.2090),
    "johannesburg": (-26.2041, 28.0473), "cape town": (-33.9249, 18.4241),
}

OSM_TAG_STRATEGIES: Dict[str, List[Tuple[str, str]]] = {
    "dentist": [("amenity", "dentist"), ("healthcare", "dentist")],
    "doctor": [("amenity", "doctors"), ("amenity", "clinic"), ("healthcare", "doctor")],
    "lawyer": [("office", "lawyer"), ("office", "notary")],
    "accountant": [("office", "accountant"), ("office", "tax_advisor"), ("office", "financial")],
    "real_estate": [("office", "estate_agent"), ("shop", "estate_agent")],
    "tech": [("office", "it"), ("office", "software"), ("office", "company")],
    "software": [("office", "it"), ("office", "software"), ("office", "company")],
    "marketing": [("office", "advertising_agency"), ("office", "company")],
    "plumber": [("craft", "plumber"), ("craft", "hvac")],
    "electrician": [("craft", "electrician")],
    "restaurant": [("amenity", "restaurant"), ("amenity", "cafe"), ("amenity", "bistro")],
    "architect": [("office", "architect")],
    "consultant": [("office", "consulting"), ("office", "company")],
}


def _clean_str(s: str) -> str:
    if not s:
        return ""
    nfkd = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


_CITY_OSM_ALIASES: Dict[str, str] = {
    "mexico city": "Ciudad de México",
    "munich": "München",
    "cologne": "Köln",
    "nuremberg": "Nürnberg",
    "hanover": "Hannover",
    "dusseldorf": "Düsseldorf",
    "vienna": "Wien",
    "zurich": "Zürich",
    "geneva": "Genève",
    "rome": "Roma",
    "milan": "Milano",
    "naples": "Napoli",
    "florence": "Firenze",
    "venice": "Venezia",
    "turin": "Torino",
    "brussels": "Bruxelles",
    "antwerp": "Antwerpen",
    "lisbon": "Lisboa",
    "copenhagen": "København",
    "prague": "Praha",
    "warsaw": "Warszawa",
    "seville": "Sevilla",
}


def _match_osm_tags(query: str) -> List[Tuple[str, str]]:
    ql = (query or "").lower()
    if "restaur" in ql or "cafe" in ql or "bistro" in ql:
        return OSM_TAG_STRATEGIES["restaurant"]
    for key, tags in OSM_TAG_STRATEGIES.items():
        if key in ql:
            return tags
    return []


def _resolve_city_coords(target_city: str, c_code: str) -> Optional[Tuple[float, float]]:
    key = _clean_str(target_city)
    if key in _CITY_COORDS:
        return _CITY_COORDS[key]
    hits = nominatim_search(target_city, country_code=c_code, limit=1, extratags=False)
    if hits:
        try:
            coords = (float(hits[0]["lat"]), float(hits[0]["lon"]))
            _CITY_COORDS[key] = coords
            return coords
        except Exception:
            pass
    return None


def _query_overpass_city(target_city: str, query: str, c_code: str, country_name: str, limit: int) -> List[CandidateBusiness]:
    """
    Direct Overpass QL query using fast around(radius,lat,lon) spatial index
    and multi-mirror failover + persistent SQLite cache.
    """
    tag_pairs = _match_osm_tags(query)
    if not tag_pairs:
        return []
    coords = _resolve_city_coords(target_city, c_code)
    raw_city = target_city.replace('"', "").strip()
    safe_city = _CITY_OSM_ALIASES.get(raw_city.lower(), raw_city)
    if coords:
        lat, lon = coords
        clauses = "\n".join(
            f'node["{k}"="{v}"](around:8000,{lat:.4f},{lon:.4f});'
            for k, v in tag_pairs[:1]
        )
        op_query = f'[out:json][timeout:5];({clauses});out {min(limit, 40)};'
    else:
        clauses = "\n".join(
            f'node["{k}"="{v}"](area.city);way["{k}"="{v}"](area.city);'
            for k, v in tag_pairs[:2]
        )
        op_query = f'[out:json][timeout:6];area["name"="{safe_city}"]->.city;({clauses});out center {min(limit, 50)};'

    data = overpass_query(
        op_query,
        cache_key=f"op_city:{c_code}:{safe_city.lower()}:{tag_pairs[0][0]}={tag_pairs[0][1]}",
        cache_ttl=86400.0,
        timeout=(1.5, 4.0),
    )
    out: List[CandidateBusiness] = []
    for el in (data.get("elements", []) if isinstance(data, dict) else []):
        tags = el.get("tags", {}) or {}
        name = (tags.get("name") or "").strip()
        if not name or len(name) < 2:
            continue
        phone = tags.get("contact:phone") or tags.get("phone") or tags.get("contact:mobile") or ""
        email = tags.get("contact:email") or tags.get("email") or ""
        website = tags.get("contact:website") or tags.get("website") or tags.get("url") or ""
        street = f"{tags.get('addr:street', '')} {tags.get('addr:housenumber', '')}".strip()
        postcode = tags.get("addr:postcode", "")
        loc_city = tags.get("addr:city") or tags.get("addr:town") or target_city
        full_addr = ", ".join(p for p in (street, postcode, loc_city, country_name) if p)
        osm_id = el.get("id")
        osm_type = (el.get("type") or "node").lower()
        out.append(CandidateBusiness(
            name=name,
            website=website,
            domain=normalize_domain(website) if website else "",
            phone=phone,
            email=email,
            address=full_addr,
            city=loc_city,
            postal_code=postcode,
            country_code=c_code,
            industry=query,
            registration_id=str(osm_id) if osm_id else "",
            source_id="osm_overpass",
            source_url=f"https://www.openstreetmap.org/{osm_type}/{osm_id}" if osm_id else "",
            raw_data=tags,
        ))
    return out


class OverpassOsmAdapter(SourceAdapter):
    def __init__(self):
        super().__init__(
            source_id="osm_overpass",
            country_codes=["GLOBAL"],
            source_type="osm",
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
            provides_coordinates=True,
            license_notes="OpenStreetMap ODbL (Open Database License)",
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        c_clean = _clean_str(country_name)

        available_cities = cfg.get("cities", ["New York"])
        if city and city.lower() not in ("", "all", "all cities", "whole country"):
            target_cities = [city.strip()]
        else:
            if c_code == "GLOBAL":
                sample_count = min(len(available_cities), 12 if limit >= 100 else 8)
            else:
                sample_count = min(len(available_cities), 10 if limit >= 500 else (6 if limit >= 200 else 3))
            target_cities = random.sample(available_cities, sample_count)

        raw_synonyms = get_localized_synonyms(query, c_code)
        search_terms = [query.strip()] if query.strip() else []
        for syn in raw_synonyms:
            sc = syn.strip()
            if sc and sc not in search_terms and sc.lower() not in ("counsel", "advocate"):
                search_terms.append(sc)
        if not search_terms:
            search_terms = ["Lawyer", "Accountant", "Doctor", "Dentist"]
        search_terms = search_terms[:2]

        def query_single_city(target_city: str) -> List[CandidateBusiness]:
            per_city_limit = min(max(40, limit // max(len(target_cities), 1)), 80)
            city_candidates: List[CandidateBusiness] = []
            seen_ids = set()

            # 1. Try REAL Overpass QL first for rich phone/email/website tags
            for c in _query_overpass_city(target_city, query, c_code, country_name, per_city_limit):
                key = c.registration_id or c.name.lower()
                if key not in seen_ids:
                    seen_ids.add(key)
                    city_candidates.append(c)

            if len(city_candidates) >= min(limit, 25):
                return city_candidates

            # 2. Shared single-flight Photon & Nominatim fallback
            for term in search_terms:
                feats = photon_search(f"{term} {target_city}", limit=min(per_city_limit, 40))
                if len(feats) < 10:
                    for item in nominatim_search(f"{term} {target_city}", country_code=c_code, limit=min(per_city_limit, 30)):
                        addr_obj = item.get("address", {}) or {}
                        extratags = item.get("extratags", {}) or {}
                        d_name = item.get("name") or item.get("display_name", "").split(",")[0].strip()
                        feats.append({"properties": {
                            "name": d_name,
                            "osm_id": item.get("osm_id"),
                            "osm_type": (item.get("osm_type") or "N")[0].upper(),
                            "countrycode": (addr_obj.get("country_code") or c_code).upper(),
                            "country": addr_obj.get("country", country_name),
                            "city": addr_obj.get("city") or addr_obj.get("town") or addr_obj.get("suburb") or target_city,
                            "street": addr_obj.get("road", ""),
                            "postcode": addr_obj.get("postcode", ""),
                            "state": addr_obj.get("state", ""),
                            "phone": extratags.get("phone") or extratags.get("contact:phone") or extratags.get("mobile") or "",
                            "email": extratags.get("email") or extratags.get("contact:email") or "",
                            "website": extratags.get("website") or extratags.get("contact:website") or "",
                        }})

                for f in feats:
                    props = f.get("properties", {}) or {}
                    name = (props.get("name") or "").strip()
                    if not name or len(name) < 2:
                        continue
                    osm_key = (props.get("osm_key") or "").lower()
                    if osm_key in ("highway", "boundary", "place", "natural", "landuse", "waterway"):
                        continue
                    res_cc = (props.get("countrycode") or "").upper()
                    res_cname_clean = _clean_str(props.get("country") or "")
                    c_match = (
                        c_code == "GLOBAL"
                        or res_cc == c_code
                        or {res_cc, c_code} == {"UK", "GB"}
                        or (c_clean and c_clean in res_cname_clean)
                        or (not res_cc and not res_cname_clean)
                    )
                    if not c_match:
                        continue
                    osm_id = props.get("osm_id")
                    key = str(osm_id) if osm_id else name.lower()
                    if key in seen_ids:
                        continue
                    seen_ids.add(key)

                    osm_type = props.get("osm_type", "N")
                    website_val = props.get("website") or props.get("contact:website") or props.get("url") or ""
                    street = f"{props.get('street', '')} {props.get('housenumber', '')}".strip()
                    postcode = props.get("postcode", "")
                    loc_city = props.get("city") or props.get("town") or target_city
                    full_addr = ", ".join(p for p in (street, postcode, loc_city, country_name) if p)

                    city_candidates.append(CandidateBusiness(
                        name=name,
                        website=website_val,
                        domain=normalize_domain(website_val) if website_val else "",
                        phone=props.get("phone") or props.get("contact:phone") or props.get("contact:mobile") or "",
                        email=props.get("email") or props.get("contact:email") or "",
                        address=full_addr,
                        city=loc_city,
                        region=props.get("state", ""),
                        postal_code=postcode,
                        country_code=c_code,
                        industry=query,
                        registration_id=str(osm_id) if osm_id else "",
                        source_id="osm_overpass",
                        source_url=f"https://www.openstreetmap.org/{osm_type.lower()}/{osm_id}" if osm_id else "",
                        raw_data=props,
                    ))
            return city_candidates

        if len(target_cities) == 1:
            candidates.extend(query_single_city(target_cities[0]))
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(target_cities), 8)) as ex:
                for city_res in ex.map(query_single_city, target_cities):
                    candidates.extend(city_res)

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("Empty result from OSM")
        return candidates
