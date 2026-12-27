# -*- coding: utf-8 -*-
"""
MegaScraperAdapter — Clean, Zero-Bug, High-Yield Multi-Source Discovery Engine.
Mines real public B2B directories & open data sources concurrently via shared pooled HTTP:
  - Localized Bing HTML (with email/phone snippet extraction & domain capture)
  - OSM Overpass QL real business amenities (phone/email/website tags)
  - National B2B directories (YellowPages, GelbeSeiten, Yell UK, Canada411, Goudengids NL, etc.)
  - Cylex, Hotfrog, Europages B2B listings
  - NZBN (New Zealand official register)
  - Shared cached Photon & Nominatim fallback
Zero paid APIs. Zero duplicate/dead functions. Zero junk forums.
"""

import re
import time
import base64
import random
import hashlib
import urllib.parse
import concurrent.futures
from bs4 import BeautifulSoup
from typing import List, Dict, Any

from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from .directory_helper import fetch_directory_leads
from ..country_intelligence import get_country_config
from ..http_client import get_text, get_json, overpass_query, photon_search, nominatim_search
from ..normalization import (
    normalize_domain,
    clean_company_name,
    normalize_phone,
    normalize_email,
    is_valid_lead_domain,
)

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,7}\b")
PHONE_RE = re.compile(r"(?:\+\d{1,3}[\s\-\.]?)?\(?\d{2,4}\)?[\s\-\.]?\d{3,5}[\s\-\.]?\d{3,5}")

_JUNK_SITE_PATTERNS = (
    "wikipedia", "youtube", "facebook", "instagram", "linkedin", "twitter", "x.com",
    "amazon", "reddit", "quora", "geeksforgeeks", "tutorialspoint",
    "investing.com", "forexfactory.com", "tradingview.com", "babypips.com",
    "investopedia.com", "fxstreet.com", "dailyfx.com", "myfxbook.com",
    "marketwatch.com", "bloomberg.com", "reuters.com", "cnbc.com", "forbes.com",
    "nerdwallet.com", "bankrate.com", "forex.com",
)


def _decode_bing_href(href: str) -> str:
    if "/ck/a?!" in href and "&u=" in href:
        try:
            u_val = href.split("&u=")[1].split("&")[0]
            b64 = u_val[2:] if u_val.startswith("a1") else u_val
            b64 += "=" * (-len(b64) % 4)
            return base64.b64decode(b64).decode("utf-8", errors="ignore")
        except Exception:
            pass
    return href


def _extract_cards(html: str, source_name: str, target_city: str, country_name: str, limit: int, exclude_domain: str = "") -> List[dict]:
    if not html:
        return []
    results: List[dict] = []
    soup = BeautifulSoup(html, "lxml")
    cards = soup.find_all(["div", "article", "li"], class_=re.compile(r"company-result|company-card|businessCapsule|listing|result-item|business|result"))
    for card in cards[: limit * 2]:
        name_tag = card.find(["h2", "h3", "a"], class_=re.compile(r"company|business-name|name|title")) or card.find(["h2", "h3"])
        if not name_tag:
            continue
        name = clean_company_name(name_tag.get_text(strip=True))
        if not name or len(name) < 3:
            continue
        text = card.get_text(separator=" ")
        phones = PHONE_RE.findall(text)
        emails = EMAIL_RE.findall(text)
        website_tag = card.find("a", class_=re.compile(r"website|track-visit")) or card.find("a", href=re.compile(r"^https?://"))
        website_val = website_tag.get("href", "") if website_tag else ""
        if exclude_domain and exclude_domain in website_val.lower():
            website_val = ""
        dom = normalize_domain(website_val) if website_val else ""
        if dom and not is_valid_lead_domain(dom):
            website_val, dom = "", ""
        addr_tag = card.find(class_=re.compile(r"address|street-address|location"))
        addr_text = addr_tag.get_text(separator=" ", strip=True) if addr_tag else f"{target_city}, {country_name}"
        results.append({
            "name": name,
            "website": website_val,
            "domain": dom,
            "phone": phones[0] if phones else "",
            "email": emails[0] if emails else "",
            "address": addr_text,
            "city": target_city,
            "registration_id": "",
            "source": source_name,
        })
        if len(results) >= limit:
            break
    return results


def _discover_bing(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Localized or Worldwide Bing HTML search — extracts official websites + snippet phones/emails."""
    cc_upper = (country_code or "US").upper()
    is_global = cc_upper in ("GLOBAL", "ALL", "")
    cfg = get_country_config(cc_upper)
    country_name = "Worldwide" if is_global else cfg.get("name", cc_upper)
    target_city = (city or "").strip()

    if is_global:
        if target_city:
            queries = [
                f'{query} {target_city} company contact email',
                f'{query} {target_city} firm contact phone',
            ]
        else:
            queries = [
                f'{query} company contact email',
                f'{query} broker firm agency contact',
                f'{query} official website email phone',
            ]
        cc_param = ""
    else:
        q_city = target_city or random.choice(cfg.get("cities", [country_name]))
        queries = [f'"{query}" "{q_city}" contact email phone']
        cc_lower = "gb" if cc_upper == "UK" else cc_upper.lower()
        cc_param = f"&cc={cc_lower}"

    results: List[dict] = []
    seen_doms = set()
    for search_query in queries:
        url = f"https://www.bing.com/search?q={urllib.parse.quote(search_query)}&count=20{cc_param}"
        html = get_text(url, timeout=(1.5, 3.5), host_cooldown=25.0)
        if not html:
            continue
        soup = BeautifulSoup(html, "lxml")
        for li in soup.find_all("li", class_="b_algo")[: min(limit, 20)]:
            h2 = li.find("h2")
            a = h2.find("a") if h2 else None
            if not a:
                continue
            raw_title = a.get_text(strip=True)
            name = clean_company_name(raw_title.split(" - ")[0].split(" | ")[0].split(" – ")[0].strip())
            if not name or len(name) < 3:
                continue
            actual_href = _decode_bing_href(a.get("href", ""))
            domain = normalize_domain(actual_href)
            if not domain or not is_valid_lead_domain(domain) or domain in seen_doms:
                continue
            if any(domain == j or domain.endswith("." + j) or (j in domain and "." not in j) for j in _JUNK_SITE_PATTERNS):
                continue
            # Reject completely off-topic Bing results & blog guides (not real business sites)
            _BLOG_NOISE = ("how to ", "how todo", "beginner's guide", "beginners guide", "what is ", "definition", "tutorial")
            title_low = raw_title.lower()
            if any(bn in title_low for bn in _BLOG_NOISE):
                continue
            q_tokens = [w.lower() for w in (query or "").split() if len(w) >= 3]
            if q_tokens:
                haystack = f"{title_low} {domain}".lower()
                if not any(tok in haystack for tok in q_tokens):
                    continue
            seen_doms.add(domain)
            caption_tag = li.find("div", class_="b_caption") or li.find("p")
            snippet_text = caption_tag.get_text(separator=" ", strip=True) if caption_tag else ""
            phones = PHONE_RE.findall(snippet_text)
            emails = EMAIL_RE.findall(snippet_text)
            if emails:
                emails.sort(key=lambda e: 2 if "@gmail.com" in e.lower() else 0, reverse=True)
            results.append({
                "name": name,
                "website": actual_href,
                "domain": domain,
                "phone": phones[0] if phones else "",
                "email": emails[0] if emails else "",
                "address": f"{target_city}, {country_name}" if target_city else country_name,
                "city": target_city,
                "registration_id": "",
                "source": "bing",
            })
            if len(results) >= limit:
                return results
    return results


def _decode_ddg_href(href: str) -> str:
    """Extract target URL from DuckDuckGo HTML/Lite redirect links (/l/?uddg=...)."""
    if not href:
        return ""
    if "uddg=" in href:
        try:
            parsed = urllib.parse.urlparse(href if href.startswith("http") else f"https:{href}")
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get("uddg"):
                return qs["uddg"][0]
        except Exception:
            pass
    return href


def _discover_duckduckgo(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Zero-API-key DuckDuckGo Lite / HTML fallback for online & digital niches alongside Bing."""
    cc_upper = (country_code or "US").upper()
    is_global = cc_upper in ("GLOBAL", "ALL", "")
    cfg = get_country_config(cc_upper)
    country_name = "Worldwide" if is_global else cfg.get("name", cc_upper)
    target_city = (city or "").strip()
    q_loc = target_city if target_city else ("" if is_global else country_name)
    search_queries = [
        f'{query} {q_loc} company contact email'.strip(),
        f'{query} {q_loc} agency store official website'.strip(),
    ]
    _BLOG_NOISE = ("how to ", "beginner's guide", "beginners guide", "what is ", "definition", "tutorial", "top 10 ", "best ")
    q_tokens = [w.lower() for w in (query or "").split() if len(w) >= 3]
    results: List[dict] = []
    seen_doms = set()

    for sq in search_queries:
        url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(sq)}"
        html = get_text(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            },
            timeout=(1.5, 3.5),
            host_cooldown=30.0,
        )
        if not html:
            continue
        soup = BeautifulSoup(html, "lxml")
        for res_div in soup.find_all("div", class_=re.compile(r"\bresult\b"))[: min(limit, 25)]:
            a = res_div.find("a", class_=re.compile(r"result__a"))
            if not a:
                continue
            raw_title = a.get_text(strip=True)
            title_low = raw_title.lower()
            if any(bn in title_low for bn in _BLOG_NOISE):
                continue
            name = clean_company_name(raw_title.split(" - ")[0].split(" | ")[0].split(" – ")[0].strip())
            if not name or len(name) < 3:
                continue
            actual_href = _decode_ddg_href(str(a.get("href") or ""))
            if not actual_href.startswith("http"):
                continue
            domain = normalize_domain(actual_href)
            if not domain or not is_valid_lead_domain(domain) or domain in seen_doms:
                continue
            if any(domain == j or domain.endswith("." + j) or (j in domain and "." not in j) for j in _JUNK_SITE_PATTERNS):
                continue
            snip_tag = res_div.find(class_=re.compile(r"result__snippet"))
            snippet_text = snip_tag.get_text(separator=" ", strip=True) if snip_tag else ""
            if q_tokens:
                haystack = f"{title_low} {domain} {snippet_text.lower()}"
                if not any(tok in haystack for tok in q_tokens):
                    continue
            seen_doms.add(domain)
            phones = PHONE_RE.findall(snippet_text)
            emails = EMAIL_RE.findall(snippet_text)
            if emails:
                emails.sort(key=lambda e: 2 if "@gmail.com" in e.lower() else 0, reverse=True)
            results.append({
                "name": name,
                "website": actual_href,
                "domain": domain,
                "phone": phones[0] if phones else "",
                "email": emails[0] if emails else "",
                "address": f"{target_city}, {country_name}" if target_city else country_name,
                "city": target_city,
                "registration_id": "",
                "source": "duckduckgo",
            })
            if len(results) >= limit:
                return results
    return results


def _discover_cylex(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    tld = {
        "DE": "de", "US": "us", "UK": "gb", "GB": "gb", "CA": "ca",
        "AU": "au", "NL": "nl", "FR": "fr", "IT": "it", "ES": "es",
        "AT": "at", "CH": "ch", "BE": "be", "PL": "pl", "PT": "pt",
    }.get(country_code.upper())
    if not tld:
        return []
    url = f"https://www.cylex.{tld}/company/{urllib.parse.quote(query.lower().replace(' ', '-'))}.html"
    return _extract_cards(get_text(url, timeout=(1.0, 2.5), host_cooldown=90.0), "cylex", target_city, country_name, limit, "cylex.")


def _discover_hotfrog(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    tld = {
        "US": "us", "UK": "co.uk", "GB": "co.uk", "CA": "ca",
        "AU": "com.au", "NL": "nl", "DE": "de", "FR": "fr",
        "IT": "it", "ES": "es", "IN": "in", "NZ": "co.nz",
    }.get(country_code.upper())
    if not tld:
        return []
    url = (
        f"https://www.hotfrog.{tld}/search/all"
        f"/{urllib.parse.quote(target_city.replace(' ', '-').lower())}"
        f"/{urllib.parse.quote(query.replace(' ', '-').lower())}"
    )
    return _extract_cards(get_text(url, timeout=(1.0, 2.5), host_cooldown=90.0), "hotfrog", target_city, country_name, limit, "hotfrog.")


def _discover_europages(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    cc_upper = "GB" if country_code.upper() == "UK" else country_code.upper()
    if cc_upper not in ("DE", "FR", "IT", "ES", "NL", "BE", "AT", "CH", "PL", "PT", "SE", "NO", "DK", "FI", "GB", "IE", "CZ"):
        return []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    url = f"https://www.europages.co.uk/en/search?cserpname={urllib.parse.quote(query)}&country={cc_upper}"
    return _extract_cards(get_text(url, timeout=(1.0, 2.8), host_cooldown=90.0), "europages", target_city, country_name, limit, "europages.")


def _discover_nzbn(country_code: str, query: str, limit: int) -> List[dict]:
    if country_code.upper() != "NZ":
        return []
    url = f"https://api.business.govt.nz/services/v1/nzbn/entities?search-term={urllib.parse.quote(query)}&entity-status=50&page-size={min(limit, 25)}"
    data = get_json(url, headers={"Authorization": "Bearer anonymous"}, timeout=(1.0, 3.0), cache_ttl=300.0, host_cooldown=90.0)
    results: List[dict] = []
    for item in (data.get("items", []) if isinstance(data, dict) else []):
        name = clean_company_name(item.get("entityName", ""))
        if not name or len(name) < 3:
            continue
        addr_list = item.get("addresses", {}).get("addressList", [])
        address = ""
        if addr_list:
            a = addr_list[0]
            address = ", ".join(filter(None, [a.get("address1", ""), a.get("address2", ""), a.get("address3", ""), a.get("postCode", ""), "New Zealand"]))
        results.append({
            "name": name, "website": "", "domain": "", "phone": "", "email": "",
            "address": address or "New Zealand", "city": "", "registration_id": item.get("nzbn", ""), "source": "nzbn",
        })
    return results


def _discover_national_directory(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    raw = fetch_directory_leads(country_code, city, query, limit)
    return [
        {
            "name": c.name, "website": c.website, "domain": c.domain,
            "phone": c.phone, "email": c.email, "address": c.address,
            "city": c.city, "registration_id": c.registration_id, "source": "national_directory",
        }
        for c in raw
    ]


def _discover_overpass_bulk(country_code: str, query: str, limit: int) -> List[dict]:
    cc = "GB" if country_code.upper() == "UK" else country_code.upper()
    if cc == "GLOBAL":
        return []
    q_low = (query or "").strip().lower()
    if not q_low or q_low in ("all", "business", "people & business professionals"):
        return []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    n = min(limit, 35)

    # Match Overpass tags strictly to the requested niche instead of dumping random clinics/lawyers
    _MED = ("doctor", "dentist", "dental", "clinic", "hospital", "medical", "arzt", "zahnarzt", "klinik", "clinica", "medecin", "médecin", "health")
    _PROF = ("lawyer", "attorney", "solicitor", "law firm", "legal", "accountant", "accounting", "cpa", "tax", "architect", "anwalt", "rechtsanwalt", "steuerberater", "avocat", "abogado")
    _FOOD = ("restaurant", "cafe", "coffee", "bakery", "pizza", "restaurante", "bistro", "bar")
    _AUTO = ("mechanic", "auto", "car repair", "garage", "dealer", "autohaus")
    _BEAUTY = ("salon", "barber", "hair", "spa", "beauty", "gym", "fitness")

    if any(k in q_low for k in _MED):
        tag_filter = 'node["amenity"~"doctors|dentist|clinic"]["phone"](area.c);'
        bucket = "med"
    elif any(k in q_low for k in _PROF):
        tag_filter = 'node["office"~"lawyer|accountant|architect"]["phone"](area.c);'
        bucket = "prof"
    elif any(k in q_low for k in _FOOD):
        tag_filter = 'node["amenity"~"restaurant|cafe|bakery|fast_food"]["phone"](area.c);'
        bucket = "food"
    elif any(k in q_low for k in _AUTO):
        tag_filter = 'node["shop"~"car|car_repair"]["phone"](area.c);'
        bucket = "auto"
    elif any(k in q_low for k in _BEAUTY):
        tag_filter = 'node["shop"~"hairdresser|beauty"]["phone"](area.c);node["leisure"~"fitness_centre|sports_centre"]["phone"](area.c);'
        bucket = "beauty"
    else:
        tokens = [re.escape(t) for t in re.findall(r"[a-z0-9]{3,}", q_low) if t not in ("the", "and", "for", "company", "services", "service", "agency", "india", "usa")]
        if not tokens:
            return []
        rx = "|".join(tokens[:3])
        tag_filter = (
            f'node["name"~"{rx}",i]["phone"](area.c);'
            f'node["office"~"{rx}",i]["phone"](area.c);'
            f'node["shop"~"{rx}",i]["phone"](area.c);'
        )
        bucket = rx

    op_query = (
        f'[out:json][timeout:4];'
        f'area["ISO3166-1"="{cc}"]->.c;'
        f'({tag_filter});'
        f'out center {n};'
    )
    cache_id = hashlib.md5(f"{cc}:{bucket}:{n}".encode("utf-8")).hexdigest()[:12]
    data = overpass_query(
        op_query,
        cache_key=f"op_bulk:{cc}:{cache_id}",
        cache_ttl=86400.0,
        timeout=(1.5, 4.0),
    )
    results: List[dict] = []
    for el in (data.get("elements", []) if isinstance(data, dict) else []):
        tags = el.get("tags", {})
        el_name = (tags.get("name") or "").strip()
        if not el_name:
            continue
        el_city = tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village") or ""
        el_street = f"{tags.get('addr:street', '')} {tags.get('addr:housenumber', '')}".strip()
        results.append({
            "name": el_name,
            "website": tags.get("contact:website") or tags.get("website") or tags.get("url") or "",
            "phone": tags.get("contact:phone") or tags.get("phone") or tags.get("contact:mobile") or "",
            "email": tags.get("contact:email") or tags.get("email") or "",
            "address": ", ".join(filter(None, [el_street, tags.get("addr:postcode", ""), el_city, country_name])),
            "city": el_city,
            "registration_id": str(el.get("id", "")),
            "source": "overpass_bulk",
        })
    return results


def _discover_geo_fallback(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    cfg = get_country_config(country_code)
    country_name = "Worldwide" if country_code.upper() == "GLOBAL" else cfg.get("name", country_code)
    target_city = city.strip() if city else ("" if country_code.upper() == "GLOBAL" else cfg.get("cities", [country_name])[0])
    q_geo = f"{query} {target_city}".strip()
    geo_candidates = [q_geo]
    if " " in (query or "").strip():
        words = [w for w in query.strip().split() if len(w) >= 4]
        if words:
            geo_candidates.append(f"{words[0]} {target_city}".strip())
    results: List[dict] = []
    for gq in geo_candidates:
        for f in photon_search(gq, limit=min(limit, 30)):
            p = f.get("properties", {})
            if (p.get("osm_key") or "").lower() in ("highway", "boundary", "place", "natural", "landuse", "waterway"):
                continue
            name = clean_company_name(p.get("name", ""))
            if not name or len(name) < 2:
                continue
            res_cc = (p.get("countrycode") or "").upper()
            if country_code.upper() != "GLOBAL" and res_cc and res_cc != country_code.upper() and {res_cc, country_code.upper()} != {"UK", "GB"}:
                continue
            street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
            loc_city = p.get("city") or p.get("town") or target_city
            results.append({
                "name": name,
                "website": p.get("website", ""),
                "phone": p.get("phone", ""),
                "email": p.get("email", ""),
                "address": ", ".join(filter(None, [street, p.get("postcode", ""), loc_city, country_name])),
                "city": loc_city,
                "registration_id": "",
                "source": "photon",
            })
        if results:
            break
    if not results:
        for gq in geo_candidates:
            for pl in nominatim_search(gq, country_code=country_code, limit=min(limit, 20)):
                name = clean_company_name(pl.get("name") or pl.get("display_name", "").split(",")[0])
                if not name or len(name) < 2:
                    continue
                addr = pl.get("address", {})
                ext = pl.get("extratags", {}) or {}
                loc_city = addr.get("city") or addr.get("town") or target_city
                street = f"{addr.get('road', '')} {addr.get('house_number', '')}".strip()
                results.append({
                    "name": name,
                    "website": ext.get("website") or ext.get("contact:website") or "",
                    "phone": ext.get("phone") or ext.get("contact:phone") or "",
                    "email": ext.get("email") or ext.get("contact:email") or "",
                    "address": ", ".join(filter(None, [street, addr.get("postcode", ""), loc_city, country_name])),
                    "city": loc_city,
                    "registration_id": "",
                    "source": "nominatim",
                })
            if results:
                break
    return results


class MegaScraperAdapter(SourceAdapter):
    """Unified lean multi-source adapter querying active B2B directories & web discovery concurrently."""

    def __init__(self):
        super().__init__(
            source_id="mega_scraper",
            country_codes=["GLOBAL"],
            source_type="web_scraper",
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
            provides_registration_id=True,
            requires_api_key=False,
            requires_payment=False,
            license_notes="Public web discovery — OSM (ODbL), NZBN, public B2B directories",
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 100) -> List[CandidateBusiness]:
        start_time = time.time()
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        per_src = max(15, min(limit, 30))

        tasks = {
            "bing": lambda: _discover_bing(c_code, city, query, per_src),
            "duckduckgo": lambda: _discover_duckduckgo(c_code, city, query, per_src),
            "national_directory": lambda: _discover_national_directory(c_code, city, query, per_src),
            "overpass_bulk": lambda: _discover_overpass_bulk(c_code, query, per_src),
            "geo_fallback": lambda: _discover_geo_fallback(c_code, city, query, per_src),
            "cylex": lambda: _discover_cylex(c_code, city, query, per_src),
            "hotfrog": lambda: _discover_hotfrog(c_code, city, query, per_src),
            "europages": lambda: _discover_europages(c_code, city, query, per_src),
            "nzbn": lambda: _discover_nzbn(c_code, query, per_src),
        }
        if c_code == "GLOBAL":
            # Worldwide mode: drop country-specific directory stubs so Bing + DDG + global geo get full budget
            tasks = {
                "bing": lambda: _discover_bing("GLOBAL", city, query, max(per_src, 30)),
                "duckduckgo": lambda: _discover_duckduckgo("GLOBAL", city, query, max(per_src, 25)),
                "geo_fallback": lambda: _discover_geo_fallback("GLOBAL", city, query, per_src),
                "cylex_uk": lambda: _discover_cylex("UK", city, query, 15),
                "cylex_us": lambda: _discover_cylex("US", city, query, 15),
            }

        raw_results: List[dict] = []
        target_raw = max(limit, 25)
        ex = concurrent.futures.ThreadPoolExecutor(max_workers=len(tasks))
        try:
            future_map = {ex.submit(fn): name for name, fn in tasks.items()}
            try:
                for fut in concurrent.futures.as_completed(future_map.keys(), timeout=3.2):
                    try:
                        res = fut.result()
                        if res:
                            raw_results.extend(res)
                            if len(raw_results) >= target_raw:
                                break
                    except Exception:
                        pass
            except (concurrent.futures.TimeoutError, TimeoutError):
                pass
        finally:
            ex.shutdown(wait=False, cancel_futures=True)

        seen_hashes = set()
        candidates: List[CandidateBusiness] = []
        for r in raw_results:
            name = clean_company_name(r.get("name", ""))
            if not name or len(name) < 3:
                continue
            name_hash = hashlib.md5(name.lower().strip().encode("utf-8")).hexdigest()
            if name_hash in seen_hashes:
                continue
            seen_hashes.add(name_hash)

            raw_phone = r.get("phone", "") or ""
            raw_email = r.get("email", "") or ""
            raw_website = r.get("website", "") or ""
            raw_city = r.get("city", "") or city or ""
            raw_address = r.get("address", "") or f"{raw_city}, {country_name}"

            e164, disp_ph, _ = normalize_phone(raw_phone, c_code) if raw_phone else ("", "", "")
            norm_em = normalize_email(raw_email) if raw_email else ""
            domain = r.get("domain") or normalize_domain(raw_website)

            candidates.append(CandidateBusiness(
                name=name,
                website=raw_website,
                domain=domain or "",
                phone=disp_ph or e164 or "",
                email=norm_em or "",
                address=raw_address,
                city=raw_city,
                country_code=c_code,
                industry=query,
                registration_id=r.get("registration_id", ""),
                source_id="mega_scraper",
                source_url=raw_website or "",
                raw_data={"source": r.get("source", "unknown")},
            ))

        duration_ms = (time.time() - start_time) * 1000
        if candidates:
            self.record_success(duration_ms)
        else:
            self.record_failure("No results from mega-scraper sources")
        return candidates
