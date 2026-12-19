# -*- coding: utf-8 -*-
"""
Shared National Directory Scraper Utility.
Consolidates real public B2B directory queries (YellowPages, GelbeSeiten, Yell,
Canada411, Seccion Amarilla, Yellow.co.nz) using the shared pooled HTTP client.
"""

import re
import urllib.parse
from typing import List

from .base import CandidateBusiness
from ..country_intelligence import get_country_config, get_localized_synonyms
from ..http_client import get_text
from ..normalization import (
    clean_company_name,
    is_valid_lead_name,
    normalize_domain,
    normalize_phone,
)

_BAD_DIR_NAMES = ("large map", "canada411", "yellow pages", "gelbe seiten", "yell.com", "seccion amarilla")


def fetch_directory_leads(country_code: str, city: str, query: str, limit: int = 20) -> List[CandidateBusiness]:
    """Unified extractor for real national business directories across supported regions."""
    candidates: List[CandidateBusiness] = []
    c_code = (country_code or "US").upper()
    cfg = get_country_config(c_code)
    country_name = cfg.get("name", c_code)
    target_city = city.strip() if city else (cfg.get("cities", [""])[0] if cfg.get("cities") else "")

    syns = get_localized_synonyms(query, c_code)
    nat_query = syns[1] if len(syns) > 1 else query
    q_slug = urllib.parse.quote(query.lower().replace(" ", "-"))
    city_slug = urllib.parse.quote(target_city.lower().replace(" ", "-"))
    dir_urls: List[str] = []

    if c_code == "NZ":
        dir_urls.append(f"https://yellow.co.nz/{city_slug}-region/{q_slug}")
    elif c_code == "DE":
        dir_urls.append(f"https://www.gelbeseiten.de/suche/{urllib.parse.quote(nat_query.lower())}/{urllib.parse.quote(target_city.lower())}")
    elif c_code == "AU":
        dir_urls.append(f"https://www.yellowpages.com.au/search/listings?clue={urllib.parse.quote(query)}&locationClue={urllib.parse.quote(target_city)}")
    elif c_code == "CA":
        dir_urls.append(f"https://www.canada411.ca/search/?stype=sb&what={urllib.parse.quote(query)}&where={urllib.parse.quote(target_city)}")
    elif c_code in ("UK", "GB"):
        dir_urls.append(f"https://www.yell.com/ucs/UcsSearchAction.do?keywords={urllib.parse.quote(query)}&location={urllib.parse.quote(target_city)}")
    elif c_code == "US":
        dir_urls.append(f"https://www.yellowpages.com/search?search_terms={urllib.parse.quote(query)}&geo_location_terms={urllib.parse.quote(target_city)}")
    elif c_code == "MX":
        dir_urls.append(f"https://www.seccionamarilla.com.mx/resultados/{urllib.parse.quote(nat_query.lower())}/{urllib.parse.quote(target_city.lower())}/1")
    elif c_code == "NL":
        dir_urls.append(f"https://www.goudengids.nl/zoeken/{q_slug}/{city_slug}/")
    elif c_code == "FR":
        dir_urls.append(f"https://www.pagesjaunes.fr/annuaire/{city_slug}/{q_slug}")

    for d_url in dir_urls:
        jina_url = f"https://r.jina.ai/{d_url}"
        text = get_text(jina_url, timeout=(1.2, 4.0), host_cooldown=90.0)
        if not text:
            continue
        lines = [l.strip() for l in text.split("\n")]
        for i, line in enumerate(lines):
            m = re.search(r"#{2,4}\s*(?:\d+\.\s*)?\[([^\]]+)\]\(([^)]+)\)", line)
            if not m:
                continue
            raw_name = m.group(1).strip()
            c_name = clean_company_name(raw_name)
            if not c_name or not is_valid_lead_name(c_name) or any(bad in c_name.lower() for bad in _BAD_DIR_NAMES):
                continue
            c_url = m.group(2).strip()
            phone, address = "", ""
            for nxt in lines[i + 1 : i + 10]:
                if not nxt:
                    continue
                # Skip markdown image/link URLs (UUIDs/IDs in URLs cause false phone matches!)
                if "http://" in nxt or "https://" in nxt or "![" in nxt:
                    continue
                clean_line = re.sub(r"\([^)]*\)", " ", nxt)
                if not phone:
                    for cand_ph in re.findall(r"(?:\+\d{1,3}[\s.-]?)?\(?\d{2,5}\)?[\s.-]\d{2,5}(?:[\s.-]\d{2,5})?", clean_line):
                        e164_chk, disp_chk, _ = normalize_phone(cand_ph, c_code)
                        if e164_chk:
                            phone = disp_chk or e164_chk
                            break
                if not address and any(k in clean_line for k in ("Street", "St", "Boulevard", "Blvd", "Avenue", "Ave", "Road", "Rd", "Suite", "Ste", "Weg", "Straße", "Str.", target_city)):
                    address = clean_line.strip(" *|")

            e164, disp_ph, _ = normalize_phone(phone, c_code) if phone else ("", "", "")
            dom = normalize_domain(c_url)
            candidates.append(CandidateBusiness(
                name=c_name,
                website=c_url,
                domain=dom,
                phone=disp_ph or e164,
                email="",
                address=address or f"{target_city}, {country_name}",
                city=target_city,
                country_code=c_code,
                industry=query,
                source_id="public_directory",
                source_url=c_url,
                confidence=0.88,
            ))
            if len(candidates) >= limit:
                return candidates

    return candidates
