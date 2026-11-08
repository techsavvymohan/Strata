# -*- coding: utf-8 -*-
"""
Shared National Directory Scraper Utility.
Consolidates public directory queries (411.ca, OzBargain, YellowPages, GelbeSeiten)
into a single lightweight helper to avoid code duplication across adapters.
"""

import re
import urllib.parse
from typing import List
import requests

from .base import CandidateBusiness
from ..country_intelligence import get_country_config, get_localized_synonyms
from ..normalization import (
    clean_company_name,
    is_valid_lead_name,
    normalize_domain,
    normalize_phone,
)

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"


def fetch_directory_leads(country_code: str, city: str, query: str, limit: int = 20) -> List[CandidateBusiness]:
    """
    Unified extractor for national business directories across supported regions.
    """
    candidates: List[CandidateBusiness] = []
    c_code = (country_code or "US").upper()
    cfg = get_country_config(c_code)
    country_name = cfg.get("name", c_code)
    target_city = city.strip() if city else (cfg.get("cities", [""])[0] if cfg.get("cities") else "")

    syns = get_localized_synonyms(query, c_code)
    nat_query = syns[1] if len(syns) > 1 else query
    dir_urls = []

    if c_code == "NZ":
        dir_urls.append(f"https://yellow.co.nz/{urllib.parse.quote(target_city.lower())}-region/{urllib.parse.quote(query.lower().replace(' ', '-'))}")
    elif c_code == "DE":
        dir_urls.append(f"https://www.gelbeseiten.de/suche/{urllib.parse.quote(nat_query.lower())}/{urllib.parse.quote(target_city.lower())}")
    elif c_code == "AU":
        clean_tag = query.lower().replace(" ", "-")
        dir_urls.append(f"https://www.ozbargain.com.au/tag/{urllib.parse.quote(clean_tag)}")
        dir_urls.append(f"https://www.yellowpages.com.au/search/listings?clue={urllib.parse.quote(query)}&locationClue={urllib.parse.quote(target_city)}")
    elif c_code == "CA":
        dir_urls.append(f"https://www.canada411.ca/search/?stype=sb&what={urllib.parse.quote(query)}&where={urllib.parse.quote(target_city)}")
    elif c_code in ["UK", "GB"]:
        dir_urls.append(f"https://www.yell.com/ucs/UcsSearchAction.do?keywords={urllib.parse.quote(query)}&location={urllib.parse.quote(target_city)}")
    elif c_code == "US":
        dir_urls.append(f"https://ezlocal.com/ca/{urllib.parse.quote(target_city.lower().replace(' ', '-'))}/{urllib.parse.quote(query.lower().replace(' ', '-'))}/")
    elif c_code == "MX":
        dir_urls.append(f"https://www.seccionamarilla.com.mx/resultados/{urllib.parse.quote(nat_query.lower())}/{urllib.parse.quote(target_city.lower())}/1")

    for d_url in dir_urls:
        try:
            jina_url = f"https://r.jina.ai/{d_url}"
            r_jina = requests.get(jina_url, headers={"User-Agent": USER_AGENT}, timeout=5.0)
            if r_jina.status_code == 200:
                lines = [l.strip() for l in r_jina.text.split("\n")]
                for i, line in enumerate(lines):
                    m = re.search(r'#{2,4}\s*(?:\d+\.\s*)?\[([^\]]+)\]\(([^)]+)\)', line)
                    if m:
                        raw_name = m.group(1).strip()
                        c_name = clean_company_name(raw_name)
                        if not c_name or not is_valid_lead_name(c_name) or any(bad in c_name.lower() for bad in ["large map", "canada411"]):
                            continue
                        c_url = m.group(2).strip()
                        phone, address = "", ""
                        for nxt in lines[i+1:i+10]:
                            if not nxt:
                                continue
                            if not phone:
                                ph_m = re.findall(r'\(?\d{2,4}\)?[\s.-]?\d{3,4}[\s.-]?\d{3,4}', nxt)
                                if ph_m and len(re.sub(r'\D', '', ph_m[0])) >= 7:
                                    phone = ph_m[0]
                            elif not address and any(k in nxt for k in ["Street", "St", "Boulevard", "Blvd", "Avenue", "Ave", "Road", "Rd", "Suite", "Ste", "Weg", "Straße", "Str.", target_city]):
                                address = nxt

                        e164, disp_ph, _ = normalize_phone(phone, c_code) if phone else ("", "", "")
                        dom = normalize_domain(c_url)
                        candidates.append(CandidateBusiness(
                            name=c_name,
                            website=c_url,
                            domain=dom,
                            phone=disp_ph or phone,
                            email="",
                            address=address or f"{target_city}, {country_name}",
                            city=target_city,
                            country_code=c_code,
                            industry=query,
                            source_id="public_directory",
                            source_url=c_url,
                            confidence=0.88,
                            raw_data={"jina_line": line}
                        ))
                        if len(candidates) >= limit:
                            return candidates
        except Exception:
            pass

    return candidates
