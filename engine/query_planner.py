# -*- coding: utf-8 -*-
"""
Query Planner & Language Intelligence for LeadFinder AI.
Generates localized search variants, manages city rotation schedules,
and tracks query yield history to prioritize high-producing search variations.
"""

import hashlib
import time
import random
from typing import Dict, List, Any, Optional
from .country_intelligence import get_country_config, get_localized_synonyms


class QueryPlanner:
    """
    Intelligently generates search plans and manages city/query rotation.
    """
    def __init__(self):
        self._query_history: Dict[str, Dict[str, Any]] = {}
        self._city_coverage: Dict[str, List[str]] = {}

    def plan_queries(self, niche: str, target_city: str, country_code: str) -> Dict[str, Any]:
        """
        Creates an expanded search execution plan with localized keywords and target cities.
        """
        c_code = (country_code or "GLOBAL").upper()
        cfg = get_country_config(c_code)
        
        # 1. Localized synonyms expansion
        clean_niche = (niche or "").strip().lower()
        generic_markers = {
            "", "all", "all businesses", "all businesses & professionals",
            "business", "businesses", "people", "professionals",
            "people & business professionals", "leads", "contacts"
        }
        if not clean_niche or clean_niche in generic_markers:
            # Diverse set of professions, trades, and business leadership across all key industries
            cat_keys = ["lawyer", "plumber", "accountant", "doctor", "dentist", "real_estate", "tech", "consultant", "builder", "marketing"]
            synonyms = []
            syn_dict = cfg.get("synonyms", {})
            for cat in cat_keys:
                cat_syns = syn_dict.get(cat, [])
                for s in cat_syns:
                    if s not in synonyms:
                        synonyms.append(s)

            # Universal professional and trade fallbacks for high-volume bulk yields
            for extra in ["Architect", "Financial Advisor", "Electrician", "Veterinarian", "Surveyor", "Engineer", "Chiropractor", "Physiotherapist", "Insurance Broker", "Mortgage Broker", "Management Consultant", "Software Agency", "Web Design"]:
                if extra not in synonyms:
                    synonyms.append(extra)

            niche_label = "People & Business Professionals"
        else:
            synonyms = get_localized_synonyms(niche, c_code)
            niche_label = niche

        # 2. City selection & rotation
        configured_cities = cfg.get("cities", ["New York", "London", "Berlin", "Paris"])
        if target_city and target_city.lower() not in ["", "all", "all cities", "whole country"]:
            selected_cities = [target_city.strip()]
        else:
            # Anchor on all major hubs and regional centers
            selected_cities = configured_cities[:min(len(configured_cities), 15)]

        # 3. Build query matrix
        query_variants = list(synonyms)

        plan = {
            "niche": niche_label,
            "country_code": c_code,
            "country_name": cfg.get("name", c_code),
            "target_cities": selected_cities,
            "query_variants": query_variants,
            "contact_paths": cfg.get("contactPaths", ["/contact", "/about"])
        }
        return plan

    def record_query_yield(self, query: str, country_code: str, city: str, yield_count: int):
        q_hash = hashlib.md5(f"{query}:{country_code}:{city}".lower().encode("utf-8")).hexdigest()
        if q_hash not in self._query_history:
            self._query_history[q_hash] = {
                "query": query,
                "country": country_code,
                "city": city,
                "times_used": 0,
                "total_yield": 0,
                "last_used_at": 0
            }
        self._query_history[q_hash]["times_used"] += 1
        self._query_history[q_hash]["total_yield"] += yield_count
        self._query_history[q_hash]["last_used_at"] = time.time()
