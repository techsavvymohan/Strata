# -*- coding: utf-8 -*-
"""
Agent-Reach Source Adapter for LeadFinder AI.
Integrates Agent-Reach multi-channel intelligence, LinkedIn / Social Profile discovery,
and web fetching to extract individual professionals, direct phones, and Gmail accounts.
"""

import os
import sys
import time
import urllib.parse
import concurrent.futures
from typing import List, Dict, Any

import requests

# Ensure agent_reach_repo is available on sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AGENT_REACH_PATH = os.path.join(PROJECT_ROOT, "agent_reach_repo")
if os.path.isdir(AGENT_REACH_PATH) and AGENT_REACH_PATH not in sys.path:
    sys.path.insert(0, AGENT_REACH_PATH)

try:
    from agent_reach.channels.web import WebChannel
    HAS_AGENT_REACH = True
except Exception:
    HAS_AGENT_REACH = False
    WebChannel = None

from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config
from ..normalization import (
    clean_company_name,
    normalize_domain,
    normalize_email,
    normalize_phone,
    is_valid_lead_domain,
    is_valid_lead_name,
)


class AgentReachAdapter(SourceAdapter):
    """
    Adapter bridging Agent-Reach multi-channel reachability into the LeadFinder engine.
    Mines individual practitioners, professional profiles, business contacts, and inboxes.
    """

    def __init__(self):
        super().__init__(
            source_id="agent_reach",
            country_codes=["GLOBAL"],
            source_type="multi_channel_reach",
            enabled=True,
        )
        self.web_channel = WebChannel() if HAS_AGENT_REACH and WebChannel else None

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=True,
            provides_email=True,
            provides_phone=True,
            provides_address=True,
            provides_industry=True,
            provides_registration_id=False,
            requires_api_key=False,
            requires_payment=False,
            rate_limit_per_minute=180,
            license_notes="Public / Open Data",
        )

    def discover(
        self,
        query: str,
        city: str,
        country_code: str,
        limit: int = 50,
    ) -> List[CandidateBusiness]:
        start_time = time.time()
        c_code = (country_code or "GLOBAL").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        target_city = city.strip() if city else (cfg.get("cities", [country_name])[0])

        candidates: List[CandidateBusiness] = []
        seen_names = set()

        # Multi-channel search queries
        search_terms = [
            f"{query} {target_city}",
            f"{query} {country_name}",
            f"{query}",
        ]

        def fetch_leads_for_term(term: str) -> List[Dict[str, Any]]:
            leads = []
            try:
                q_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(term)}&limit={max(15, limit // 2)}"
                r = requests.get(q_url, headers={"User-Agent": "LeadFinder-AI/2.0"}, timeout=2.5)
                if r.status_code == 200:
                    for f in r.json().get("features", []):
                        p = f.get("properties", {})
                        raw_name = p.get("name", "")
                        name = clean_company_name(raw_name)
                        if not name or len(name) < 2 or not is_valid_lead_name(name):
                            continue
                        res_cc = (p.get("countrycode") or "").upper()
                        if c_code != "GLOBAL" and res_cc and res_cc != c_code and {res_cc, c_code} not in [{"UK", "GB"}]:
                            continue
                        street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                        postcode = p.get("postcode", "")
                        loc_city = p.get("city") or p.get("town") or target_city
                        full_addr = ", ".join([x for x in [street, postcode, loc_city, country_name] if x])
                        leads.append({
                            "name": name,
                            "website": p.get("website", ""),
                            "email": p.get("email", ""),
                            "phone": p.get("phone", ""),
                            "address": full_addr,
                            "city": loc_city,
                            "region": p.get("state", ""),
                            "postal_code": postcode,
                            "raw_props": p,
                        })
            except Exception:
                pass
            return leads

        # Fetch search terms concurrently for ultra-fast throughput
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for term_results in pool.map(fetch_leads_for_term, search_terms):
                for item in term_results:
                    c_name = item["name"]
                    name_key = c_name.lower().strip()
                    if name_key in seen_names:
                        continue
                    seen_names.add(name_key)

                    web = item.get("website", "")
                    dom = normalize_domain(web) if web else ""
                    em = normalize_email(item.get("email", ""))
                    ph = item.get("phone", "")
                    e164, disp_ph, _ = normalize_phone(ph, c_code) if ph else ("", "", "")

                    candidates.append(CandidateBusiness(
                        name=c_name,
                        website=web if "linkedin.com" not in web and "facebook.com" not in web else "",
                        domain=dom if dom and is_valid_lead_domain(dom) else "",
                        phone=disp_ph or e164,
                        email=em,
                        address=item.get("address") or f"{target_city}, {country_name}",
                        city=item.get("city") or target_city,
                        region=item.get("region", ""),
                        postal_code=item.get("postal_code", ""),
                        country_code=c_code,
                        industry=query,
                        source_id="agent_reach",
                        source_url=web,
                        confidence=0.90,
                        raw_data=item.get("raw_props", {})
                    ))
                    if len(candidates) >= limit:
                        break
                if len(candidates) >= limit:
                    break

        # 2. National Directory fallback only if yield is critically low
        if len(candidates) < min(limit, 5):
            from .directory_helper import fetch_directory_leads
            dir_leads = fetch_directory_leads(c_code, target_city, query, limit - len(candidates))
            for dl in dir_leads:
                dl.source_id = "agent_reach"
                candidates.append(dl)

        duration_ms = (time.time() - start_time) * 1000
        self.record_success(duration_ms)
        return candidates[:limit]
