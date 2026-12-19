# -*- coding: utf-8 -*-
"""
GitHub Tech & Developer Channel Adapter for LeadFinder AI.
Extracts verified software engineers, founders, and tech professionals directly from
GitHub public user search and recent public commit events (concurrent & pooled).
"""

import os
import time
import random
import urllib.parse
import concurrent.futures
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config
from ..normalization import normalize_email
from ..http_client import get_json

_TECH_TRIGGERS = (
    "software", "tech", "developer", "engineer", "data", "python", "ai", "founder",
    "cto", "web", "cloud", "saas", "app", "forex", "trader", "trading", "crypto",
    "quant", "fintech", "blockchain", "defi", "bot", "shopify", "wordpress",
    "designer", "marketer", "seo", "agency", "consultant", "startup", "ecommerce",
)


class TechChannelAdapter(SourceAdapter):
    def __init__(self, github_token: str = ""):
        super().__init__(
            source_id="tech_github",
            country_codes=["GLOBAL"],
            source_type="web_discovery",
            enabled=True,
        )
        self.github_token = github_token or os.environ.get("GITHUB_TOKEN", "")

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=False,
            provides_website=True,
            provides_email=True,
            provides_phone=False,
            provides_address=True,
            provides_industry=True,
            license_notes="GitHub Public API / Open Profiles",
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 30) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []

        # Only trigger for tech/software/developer related niches
        q_low = (query or "").lower()
        if not any(t in q_low for t in _TECH_TRIGGERS):
            return []

        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        is_global = (c_code == "GLOBAL" and not (city or "").strip())
        target_city = "" if is_global else (city.strip() if city else random.choice(cfg.get("cities", ["Berlin", "London", "San Francisco"])))
        country_name = cfg.get("name", c_code)

        search_q = query.strip() if is_global else f"location:{target_city} {query.strip()}"
        url = f"https://api.github.com/search/users?q={urllib.parse.quote(search_q)}&per_page={min(limit, 25)}"
        headers = {"Accept": "application/vnd.github.v3+json"}
        if self.github_token:
            headers["Authorization"] = f"token {self.github_token}"

        try:
            data = get_json(url, headers=headers, timeout=(1.0, 2.8), cache_ttl=180.0, host_cooldown=120.0)
            users = data.get("items", []) if isinstance(data, dict) else []
            if not users and is_global and " " in search_q:
                # Singularize trailing 's' on multi-word query (e.g. "forex traders" -> "forex trader")
                alt_q = " ".join(w[:-1] if len(w) > 4 and w.endswith("s") else w for w in search_q.split())
                if alt_q != search_q:
                    alt_url = f"https://api.github.com/search/users?q={urllib.parse.quote(alt_q)}&per_page={min(limit, 25)}"
                    alt_data = get_json(alt_url, headers=headers, timeout=(1.0, 2.8), cache_ttl=180.0, host_cooldown=120.0)
                    users = alt_data.get("items", []) if isinstance(alt_data, dict) else []
            max_users = min(limit, 20) if self.github_token else min(limit, 6)
            target_users = users[:max_users]

            def _fetch_user_lead(u: dict):
                username = u.get("login")
                if not username:
                    return None
                ud = get_json(f"https://api.github.com/users/{username}", headers=headers, timeout=(0.9, 2.2), cache_ttl=300.0, host_cooldown=30.0)
                if not isinstance(ud, dict):
                    return None
                raw_email = ud.get("email") or ""
                if not raw_email:
                    events = get_json(f"https://api.github.com/users/{username}/events/public", headers=headers, timeout=(0.9, 2.0), cache_ttl=300.0, host_cooldown=30.0)
                    if isinstance(events, list):
                        for ev in events:
                            if ev.get("type") == "PushEvent":
                                for c in ev.get("payload", {}).get("commits", []):
                                    author_email = c.get("author", {}).get("email", "")
                                    if author_email and "noreply" not in author_email:
                                        raw_email = author_email
                                        break
                            if raw_email:
                                break

                norm_email = normalize_email(raw_email)
                blog = ud.get("blog") or ""
                name = (ud.get("name") or username).strip()
                loc_str = (ud.get("location") or target_city or "").strip()
                addr_str = f"{loc_str}, {country_name}" if (loc_str and c_code != "GLOBAL") else (loc_str or country_name)
                return CandidateBusiness(
                    name=name,
                    website=blog or ud.get("html_url", ""),
                    domain="",
                    phone="",
                    email=norm_email,
                    address=addr_str,
                    city=loc_str or target_city,
                    country_code=c_code,
                    industry=f"{query} (Public Profile)",
                    source_id="tech_github",
                    source_url=ud.get("html_url", ""),
                    raw_data={"company": ud.get("company", ""), "bio": ud.get("bio", ""), "followers": ud.get("followers", 0)},
                )

            if target_users:
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(target_users), 6)) as gh_exec:
                    fetched = list(gh_exec.map(_fetch_user_lead, target_users))
                for u, cand in zip(target_users, fetched):
                    if cand:
                        candidates.append(cand)
                    elif u.get("login"):
                        # Unauthenticated /users/{login} is rate-limited (60 req/hr), but search/users
                        # still gave us a verified public profile handle & URL.
                        uname = u["login"]
                        candidates.append(CandidateBusiness(
                            name=uname,
                            website="",
                            domain="",
                            phone="",
                            email="",
                            address=target_city or country_name,
                            city=target_city,
                            country_code=c_code,
                            industry=f"{query} (Public Profile)",
                            source_id="tech_github",
                            source_url=u.get("html_url", f"https://github.com/{uname}"),
                            raw_data={"login": uname, "fallback_no_profile_detail": True},
                        ))

            duration_ms = (time.time() - start_time) * 1000
            if candidates:
                self.record_success(duration_ms)
            else:
                self.record_failure("No GitHub tech leads discovered")
        except Exception as e:
            self.record_failure(str(e))

        return candidates
