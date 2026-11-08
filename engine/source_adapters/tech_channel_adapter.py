# -*- coding: utf-8 -*-
"""
GitHub Tech & Developer Channel Adapter for LeadFinder AI.
Extracts verified software engineers, founders, and tech professionals directly from
GitHub public user search and recent public commit events.
"""

import os
import time
import random
import requests
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config
from ..normalization import normalize_email

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
]


class TechChannelAdapter(SourceAdapter):
    def __init__(self, github_token: str = ""):
        super().__init__(
            source_id="tech_github",
            country_codes=["GLOBAL"],
            source_type="web_discovery",
            enabled=True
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
            license_notes="GitHub Public API / Open Profiles"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 30) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        
        target_city = city.strip() if city else random.choice(cfg.get("cities", ["Berlin", "London", "San Francisco"]))
        country_name = cfg.get("name", c_code)

        # Only trigger for tech/software/developer related niches
        tech_triggers = ["software", "tech", "developer", "engineer", "data", "python", "ai", "founder", "cto", "web", "cloud"]
        if not any(t in query.lower() for t in tech_triggers):
            return []

        search_q = f"location:{target_city} {query}"
        url = f"https://api.github.com/search/users?q={requests.utils.quote(search_q)}&per_page={min(limit, 25)}"

        headers = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "application/vnd.github.v3+json"
        }
        if self.github_token:
            headers["Authorization"] = f"token {self.github_token}"

        try:
            r = requests.get(url, headers=headers, timeout=4)
            if r.status_code == 200:
                users = r.json().get("items", [])
                max_users = min(limit, 25) if self.github_token else min(limit, 5)
                target_users = users[:max_users]

                def _fetch_user_lead(u):
                    username = u.get("login")
                    if not username:
                        return None
                    try:
                        u_url = f"https://api.github.com/users/{username}"
                        ur = requests.get(u_url, headers=headers, timeout=2.5)
                        if ur.status_code == 200:
                            ud = ur.json()
                            raw_email = ud.get("email") or ""
                            if not raw_email:
                                try:
                                    er = requests.get(f"https://api.github.com/users/{username}/events/public", headers=headers, timeout=2.0)
                                    if er.status_code == 200:
                                        events = er.json()
                                        for ev in events:
                                            if ev.get("type") == "PushEvent":
                                                commits = ev.get("payload", {}).get("commits", [])
                                                for c in commits:
                                                    author_email = c.get("author", {}).get("email", "")
                                                    if author_email and "noreply" not in author_email:
                                                        raw_email = author_email
                                                        break
                                            if raw_email:
                                                break
                                except Exception:
                                    pass

                            norm_email = normalize_email(raw_email)
                            blog = ud.get("blog") or ""
                            name = ud.get("name") or username

                            return CandidateBusiness(
                                name=name.strip(),
                                website=blog or ud.get("html_url", ""),
                                domain="",
                                phone="",
                                email=norm_email,
                                address=f"{ud.get('location') or target_city}, {country_name}",
                                city=target_city,
                                country_code=c_code,
                                industry=f"Software & Tech ({query})",
                                source_id="tech_github",
                                source_url=ud.get("html_url", ""),
                                raw_data=ud
                            )
                    except Exception:
                        return None

                with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(target_users) + 1, 6)) as gh_exec:
                    for cand in gh_exec.map(_fetch_user_lead, target_users):
                        if cand:
                            candidates.append(cand)

            duration_ms = (time.time() - start_time) * 1000
            self.record_success(duration_ms)
        except Exception as e:
            self.record_failure(str(e))

        return candidates
