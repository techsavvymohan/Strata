# -*- coding: utf-8 -*-
"""
GitHub Tech & Developer Channel Adapter for Strata.
Extracts verified software engineers, founders, orgs, and tech professionals directly from
GitHub public user search (multi-query + multi-page) and recent public commit events.
Setting GITHUB_TOKEN raises rate limits from 60/hr to 5,000/hr immediately.
"""

import os
import time
import random
import urllib.parse
import concurrent.futures
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config
from ..normalization import normalize_email, normalize_domain
from ..http_client import get_json

_TECH_TRIGGERS = (
    "software", "tech", "developer", "engineer", "data", "python", "ai", "founder",
    "cto", "web", "cloud", "saas", "app", "forex", "trader", "trading", "crypto",
    "quant", "fintech", "blockchain", "defi", "bot", "shopify", "wordpress",
    "designer", "marketer", "seo", "agency", "consultant", "startup", "ecommerce",
    "e-commerce", "marketplace", "dropshipping", "retail", "store", "digital",
)

_ORG_HINTS = ("ecommerce", "e-commerce", "saas", "agency", "seo", "fintech", "startup", "crypto", "forex", "software", "cloud", "ai")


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

        q_clean = query.strip()
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        is_global = (c_code == "GLOBAL" and not (city or "").strip())
        cfg_cities = cfg.get("cities", ["Berlin", "London", "San Francisco"])
        target_city = "" if is_global else (city.strip() if city else random.choice(cfg_cities))
        country_name = cfg.get("name", c_code)

        # Build multi-query list (country-wide + rotated cities + org query for digital business niches)
        search_queries: List[str] = []
        if is_global:
            search_queries.append(q_clean)
            if " " in q_clean:
                alt_q = " ".join(w[:-1] if len(w) > 4 and w.endswith("s") else w for w in q_clean.split())
                if alt_q != q_clean:
                    search_queries.append(alt_q)
            if any(h in q_low for h in _ORG_HINTS):
                search_queries.append(f"{q_clean} type:org")
        elif (city or "").strip():
            search_queries.append(f"location:{target_city} {q_clean}")
            if any(h in q_low for h in _ORG_HINTS):
                search_queries.append(f"location:{target_city} {q_clean} type:org")
        else:
            search_queries.append(f"location:{country_name} {q_clean}")
            if any(h in q_low for h in _ORG_HINTS):
                search_queries.append(f"location:{country_name} {q_clean} type:org")
            for extra_city in cfg_cities[:2]:
                search_queries.append(f"location:{extra_city} {q_clean}")

        headers = {"Accept": "application/vnd.github.v3+json"}
        if self.github_token:
            headers["Authorization"] = f"token {self.github_token}"

        per_page = min(max(limit, 15), 30)
        max_pages = 2 if (self.github_token and limit >= 25) else 1
        max_queries = 4 if self.github_token else 2
        max_users = min(limit, 30) if self.github_token else min(limit, 10)

        try:
            users: List[dict] = []
            seen_logins = set()
            for sq in search_queries[:max_queries]:
                for page in range(1, max_pages + 1):
                    url = (
                        f"https://api.github.com/search/users"
                        f"?q={urllib.parse.quote(sq)}&per_page={per_page}&page={page}"
                    )
                    data = get_json(url, headers=headers, timeout=(1.0, 2.8), cache_ttl=180.0, host_cooldown=120.0)
                    items = data.get("items", []) if isinstance(data, dict) else []
                    if not items:
                        break
                    for it in items:
                        login = it.get("login")
                        if login and login not in seen_logins:
                            seen_logins.add(login)
                            users.append(it)
                    if len(users) >= max_users + 5:
                        break
                if len(users) >= max_users + 5:
                    break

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
                raw_blog = (ud.get("blog") or "").strip()
                if raw_blog and not raw_blog.startswith(("http://", "https://")):
                    blog = "https://" + raw_blog
                else:
                    blog = raw_blog
                blog_dom = normalize_domain(blog) if blog else ""
                if blog_dom and "github.com" in blog_dom:
                    blog_dom = ""
                name = (ud.get("name") or username).strip()
                loc_str = (ud.get("location") or target_city or "").strip()
                addr_str = f"{loc_str}, {country_name}" if (loc_str and c_code != "GLOBAL") else (loc_str or country_name)
                return CandidateBusiness(
                    name=name,
                    website=blog or ud.get("html_url", ""),
                    domain=blog_dom or "",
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
                gh_workers = min(len(target_users), 10 if self.github_token else 6)
                with concurrent.futures.ThreadPoolExecutor(max_workers=gh_workers) as gh_exec:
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
