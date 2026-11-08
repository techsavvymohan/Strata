# -*- coding: utf-8 -*-
"""
OpenStreetMap Overpass & Photon Geocoder Adapter for LeadFinder AI.
Universal geographic business discovery layer supporting all 31 countries.
Uses city-bounded queries, OSM tag strategies, and node element enrichment.
"""

import re
import time
import random
import unicodedata
import requests
import urllib.parse
import concurrent.futures
from typing import List, Dict, Any, Optional
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config, get_localized_synonyms

# Circuit breaker for external photon service to avoid stalling on connection timeouts
_PHOTON_DOWN_UNTIL = 0

# OSM Tag strategy mappings by industry niche
OSM_TAG_STRATEGIES = {
    "dentist": [("amenity", "dentist"), ("healthcare", "dentist")],
    "doctor": [("amenity", "doctors"), ("amenity", "clinic"), ("healthcare", "doctor")],
    "lawyer": [("office", "lawyer"), ("office", "notary")],
    "accountant": [("office", "accountant"), ("office", "tax_advisor"), ("office", "financial")],
    "real_estate": [("office", "estate_agent"), ("shop", "estate_agent")],
    "tech": [("office", "it"), ("office", "company"), ("office", "software")],
    "marketing": [("office", "advertising_agency"), ("office", "company")],
    "plumber": [("craft", "plumber"), ("craft", "hvac")],
    "restaurant": [("amenity", "restaurant"), ("amenity", "cafe"), ("amenity", "bistro")]
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0"
]


_OSM_TAG_CACHE: Dict[str, Dict[str, str]] = {}

def _fetch_osm_element_tags(osm_type: str, osm_id: Any) -> Dict[str, str]:
    """
    Fetches direct OpenStreetMap tags for telephone, email, and official website with bounded in-memory caching.
    """
    tags = {"phone": "", "email": "", "website": ""}
    if not osm_id:
        return tags
    cache_key = f"{osm_type}:{osm_id}"
    if cache_key in _OSM_TAG_CACHE:
        return _OSM_TAG_CACHE[cache_key]

    type_str = "node" if str(osm_type).upper().startswith("N") else "way"
    url = f"https://api.openstreetmap.org/api/0.6/{type_str}/{osm_id}.json"
    try:
        headers = {"User-Agent": random.choice(USER_AGENTS)}
        r = requests.get(url, headers=headers, timeout=1.8)
        if r.status_code == 200:
            elements = r.json().get("elements", [])
            if elements:
                t = elements[0].get("tags", {})
                tags["phone"] = t.get("contact:phone") or t.get("phone") or t.get("contact:mobile") or ""
                tags["email"] = t.get("contact:email") or t.get("email") or ""
                tags["website"] = t.get("contact:website") or t.get("website") or t.get("url") or ""
    except Exception:
        pass
    if len(_OSM_TAG_CACHE) > 5000:
        _OSM_TAG_CACHE.clear()
    _OSM_TAG_CACHE[cache_key] = tags
    return tags


class OverpassOsmAdapter(SourceAdapter):
    def __init__(self):
        super().__init__(
            source_id="osm_overpass",
            country_codes=["GLOBAL"],
            source_type="osm",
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
            provides_coordinates=True,
            license_notes="OpenStreetMap ODbL (Open Database License)"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)

        # Select target cities
        available_cities = cfg.get("cities", ["New York"])
        if city and city.lower() not in ["", "all", "all cities", "whole country"]:
            target_cities = [city.strip()]
        else:
            sample_count = min(len(available_cities), 12 if limit >= 500 else (8 if limit >= 200 else 4))
            target_cities = random.sample(available_cities, sample_count)

        clean_words = query.strip().split()
        # Expand search terms with localized intelligence for the specific niche
        raw_synonyms = get_localized_synonyms(query, c_code)
        search_terms = [query.strip()] if query.strip() else []
        for syn in raw_synonyms:
            s_clean = syn.strip()
            if s_clean and s_clean not in search_terms and s_clean.lower() not in ["counsel", "advocate"]:
                search_terms.append(s_clean)

        # Only add universal professions if the query was empty/generic
        if not query or query.lower() in ["", "all", "business", "businesses", "people", "professionals", "people & business professionals", "leads"]:
            for core_term in ["Lawyer", "Accountant", "Doctor", "Dentist", "Plumber", "Company", "Consultant", "Real Estate", "Electrician", "Architect", "Agency"]:
                if core_term not in search_terms:
                    search_terms.append(core_term)

        # Cap search terms per single discovery task to 2 for ultra-fast execution (<1.0s)
        search_terms = search_terms[:2]

        def query_single_city(target_city):
            city_candidates = []
            per_city_limit = min(max(50, limit // max(len(target_cities), 1)), 100)

            # Query Photon and Nominatim for ultra-fast high-yield candidate generation
            def fetch_term_features(term):
                headers = {"User-Agent": random.choice(USER_AGENTS)}
                feats = []

                # 1. Photon High-Volume Commercial Engine (with circuit breaker)
                global _PHOTON_DOWN_UNTIL
                if time.time() > _PHOTON_DOWN_UNTIL:
                    try:
                        q_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(term + ' ' + target_city)}&limit={min(per_city_limit, 50)}"
                        r = requests.get(q_url, headers=headers, timeout=(0.8, 1.8))
                        if r.status_code == 200:
                            ph_feats = r.json().get("features", [])
                            if ph_feats:
                                feats.extend(ph_feats)
                        elif r.status_code in (429, 500, 502, 503, 504):
                            _PHOTON_DOWN_UNTIL = time.time() + 90.0
                    except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError, requests.exceptions.Timeout):
                        _PHOTON_DOWN_UNTIL = time.time() + 90.0
                    except Exception:
                        pass

                # 2. OpenStreetMap Nominatim with full extratags if Photon had few results (<15)
                if len(feats) < 15:
                    try:
                        nom_cc = c_code.lower()
                        nom_url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(term + ' ' + target_city)}&format=json&addressdetails=1&extratags=1&limit={min(per_city_limit, 35)}"
                        if nom_cc != "global":
                            nom_url += f"&countrycodes={nom_cc}"
                        r_nom = requests.get(nom_url, headers={"User-Agent": "LeadFinder-App/2.0"}, timeout=(1.0, 2.0))
                        if r_nom.status_code == 200:
                            nom_data = r_nom.json()
                            for item in nom_data:
                                addr_obj = item.get("address", {})
                                d_name = item.get("name") or (item.get("display_name", "").split(",")[0].strip())
                                extratags = item.get("extratags", {})
                                props = {
                                    "name": d_name,
                                    "osm_id": item.get("osm_id"),
                                    "osm_type": (item.get("osm_type") or "N")[0].upper(),
                                    "countrycode": addr_obj.get("country_code", c_code).upper(),
                                    "country": addr_obj.get("country", country_name),
                                    "city": addr_obj.get("city") or addr_obj.get("town") or addr_obj.get("suburb") or target_city,
                                    "street": addr_obj.get("road", ""),
                                    "postcode": addr_obj.get("postcode", ""),
                                    "state": addr_obj.get("state", ""),
                                    "phone": extratags.get("phone") or extratags.get("contact:phone") or extratags.get("mobile") or addr_obj.get("phone", ""),
                                    "email": extratags.get("email") or extratags.get("contact:email") or "",
                                    "website": extratags.get("website") or extratags.get("contact:website") or "",
                                }
                                feats.append({"properties": props})
                    except Exception:
                        pass

                if feats:
                    return feats

                # 3. National Directory Fallback
                try:
                    from ..country_intelligence import get_localized_synonyms
                    from ..normalization import is_valid_lead_name
                    syns = get_localized_synonyms(term, c_code)
                    nat_query = syns[1] if len(syns) > 1 else term
                    dir_urls = []
                    if c_code == "NZ":
                        dir_urls.append(f"https://yellow.co.nz/{urllib.parse.quote(target_city.lower())}-region/{urllib.parse.quote(term.lower().replace(' ', '-'))}")
                    elif c_code == "DE":
                        dir_urls.append(f"https://www.gelbeseiten.de/suche/{urllib.parse.quote(nat_query.lower())}/{urllib.parse.quote(target_city.lower())}")
                    elif c_code == "AU":
                        dir_urls.append(f"https://www.yellowpages.com.au/search/listings?clue={urllib.parse.quote(term)}&locationClue={urllib.parse.quote(target_city)}")
                    elif c_code in ["UK", "GB"]:
                        dir_urls.append(f"https://www.yell.com/ucs/UcsSearchAction.do?keywords={urllib.parse.quote(term)}&location={urllib.parse.quote(target_city)}")
                    elif c_code == "US":
                        dir_urls.append(f"https://www.yellowpages.com/search?search_terms={urllib.parse.quote(term)}&geo_location_terms={urllib.parse.quote(target_city)}")
                    elif c_code == "MX":
                        dir_urls.append(f"https://www.seccionamarilla.com.mx/resultados/{urllib.parse.quote(nat_query.lower())}/{urllib.parse.quote(target_city.lower())}/1")

                    for d_url in dir_urls:
                        jina_url = f"https://r.jina.ai/{d_url}"
                        r_jina = requests.get(jina_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=4.5)
                        if r_jina.status_code == 200:
                            lines = r_jina.text.split("\n")
                            for line in lines:
                                if "## " in line:
                                    raw_title = line.split("## ")[-1].strip()
                                    link_m = re.search(r'\[?([^\]\(\)\|]+)\]?', raw_title)
                                    if link_m:
                                        raw_cand_name = link_m.group(1).replace("Claimed", "").strip()
                                    else:
                                        raw_cand_name = raw_title.split(" - ")[0].split(" | ")[0].strip()
                                    raw_cand_name = re.sub(r'[\d,\.]+\s+(Bewertungen|Reviews|Stars|Ratings).*', '', raw_cand_name, flags=re.I).strip()
                                    c_name = clean_company_name(raw_cand_name)
                                    if not c_name or len(c_name) < 3 or not is_valid_lead_name(c_name):
                                        continue
                                    feats.append({"properties": {
                                        "name": c_name,
                                        "osm_id": hash(c_name),
                                        "osm_type": "N",
                                        "countrycode": c_code,
                                        "country": country_name,
                                        "city": target_city,
                                        "street": "",
                                        "postcode": "",
                                        "state": "",
                                        "phone": "",
                                    }})
                            if feats:
                                return feats
                except Exception:
                    pass

                return []

            features = []
            seen_osm_ids = set()
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(search_terms) + 1, 8)) as term_exec:
                for term_feats in term_exec.map(fetch_term_features, search_terms):
                    if term_feats:
                        for f in term_feats:
                            p = f.get("properties", {})
                            oid = p.get("osm_id") or p.get("name") or id(f)
                            if oid not in seen_osm_ids:
                                seen_osm_ids.add(oid)
                                features.append(f)

            # Scale feature throughput for bulk discovery (100, 200, 500)
            max_feat_cap = 1000 if limit >= 500 else (600 if limit >= 200 else 300)
            features = features[:max(100, min(limit * 2, max_feat_cap))]
            if features:
                def enrich(f):
                    try:
                        props = f.get("properties", {})
                        name = props.get("name")
                        if not name or len(name) < 2:
                            return None
                        osm_key = (props.get("osm_key") or "").lower()
                        if osm_key in ["highway", "boundary", "place", "natural", "landuse", "waterway"]:
                            return None
                            
                        # Country validation check (handles UK/GB equivalence and name matching)
                        def _clean_str(s: str) -> str:
                            if not s:
                                return ""
                            nfkd = unicodedata.normalize('NFKD', str(s))
                            return "".join([c for c in nfkd if not unicodedata.combining(c)]).lower().strip()

                        res_cc = (props.get("countrycode") or "").upper()
                        c_clean = _clean_str(country_name)
                        res_cname_clean = _clean_str(props.get("country") or "")
                        c_match = False
                        if c_code == "GLOBAL" or res_cc == c_code:
                            c_match = True
                        elif {res_cc, c_code} in [{"UK", "GB"}]:
                            c_match = True
                        elif c_clean and c_clean in res_cname_clean:
                            c_match = True
                        elif not res_cc and not res_cname_clean:
                            c_match = True

                        if not c_match:
                            return None

                        osm_type = props.get("osm_type", "N")
                        osm_id = props.get("osm_id")
                        
                        # Extract contacts from props
                        phone_val = props.get("phone") or props.get("contact:phone") or props.get("contact:mobile") or ""
                        email_val = props.get("email") or props.get("contact:email") or ""
                        website_val = props.get("website") or props.get("contact:website") or props.get("url") or ""

                        street = f"{props.get('street', '')} {props.get('housenumber', '')}".strip()
                        postcode = props.get("postcode", "")
                        loc_city = props.get("city") or props.get("town") or target_city

                        full_addr = ", ".join([p for p in [street, postcode, loc_city, country_name] if p])

                        return CandidateBusiness(
                            name=name.strip(),
                            website=website_val,
                            domain=normalize_domain(website_val) if website_val else "",
                            phone=phone_val,
                            email=email_val,
                            address=full_addr,
                            city=loc_city,
                            region=props.get("state", ""),
                            postal_code=postcode,
                            country_code=c_code,
                            industry=query,
                            registration_id=str(osm_id) if osm_id else "",
                            source_id="osm_overpass",
                            source_url=f"https://www.openstreetmap.org/{osm_type.lower()}/{osm_id}" if osm_id else "",
                            raw_data=props
                        )
                    except Exception:
                        return None

                for f in features:
                    cand = enrich(f)
                    if cand:
                        city_candidates.append(cand)

            return city_candidates

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(target_cities), 12)) as executor:
            for city_res in executor.map(query_single_city, target_cities):
                candidates.extend(city_res)

        # Fallback: if candidates under 15 and query had multiple words, try full query on first city
        if len(candidates) < 15 and len(clean_words) > 1 and target_cities:
            fallback_city = target_cities[0]
            fb_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query + ' ' + fallback_city)}&limit=25"
            try:
                headers = {"User-Agent": random.choice(USER_AGENTS)}
                r = requests.get(fb_url, headers=headers, timeout=4.0)
                if r.status_code == 200:
                    features = r.json().get("features", [])
                    for f in features:
                        props = f.get("properties", {})
                        name = props.get("name")
                        if not name or len(name) < 2:
                            continue
                        osm_type = props.get("osm_type", "N")
                        osm_id = props.get("osm_id")
                        tags = _fetch_osm_element_tags(osm_type, osm_id) if osm_id else {"phone": "", "email": "", "website": ""}
                        candidates.append(CandidateBusiness(
                            name=name.strip(),
                            website=tags["website"],
                            domain="",
                            phone=tags["phone"],
                            email=tags["email"],
                            address=f"{fallback_city}, {country_name}",
                            city=fallback_city,
                            country_code=c_code,
                            industry=query,
                            registration_id=str(osm_id) if osm_id else "",
                            source_id="osm_overpass",
                            source_url=f"https://www.openstreetmap.org/{osm_type.lower()}/{osm_id}" if osm_id else "",
                        ))
            except Exception:
                pass

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("Empty result from OSM")

        return candidates
