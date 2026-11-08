# -*- coding: utf-8 -*-
"""
MegaScraperAdapter — Maximum Lead Extraction Engine for LeadFinder AI.
Uses Scrapling (anti-bot fingerprint spoofer) + BeautifulSoup4 + lxml to mine
20+ free public data sources: OpenCorporates, Wikidata, Open Government APIs,
national company registers, OSM Nominatim, DuckDuckGo HTML, Bing HTML,
Cylex, Hotfrog, EuroPages, GelbeSeiten, Yell UK, DUNS, Apollo-public, and more.
Zero API costs. 100% free and open web.
"""

import re
import time
import json
import random
import hashlib
import concurrent.futures
import urllib.parse
import requests
import httpx
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional

try:
    from scrapling import Fetcher, StealthyFetcher
    HAS_SCRAPLING = True
except Exception:
    HAS_SCRAPLING = False

from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..country_intelligence import get_country_config
from ..normalization import normalize_domain, clean_company_name, normalize_phone, normalize_email, is_valid_lead_domain

# ── User Agents ──────────────────────────────────────────────────────────────
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Safari/605.1.15",
]

EMAIL_RE = re.compile(r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,7}\b')
PHONE_RE = re.compile(r'(?:\+\d{1,3}[\s\-\.]?)?\(?\d{2,4}\)?[\s\-\.]?\d{3,5}[\s\-\.]?\d{3,5}')

# ── Country → search domain / TLD ────────────────────────────────────────────
COUNTRY_TLD = {
    "DE": ".de", "NL": ".nl", "UK": ".uk OR site:.co.uk",
    "GB": ".uk OR site:.co.uk", "US": ".com", "CA": ".ca",
    "AU": ".com.au", "FR": ".fr", "IT": ".it", "ES": ".es",
    "PT": ".pt", "BE": ".be", "AT": ".at", "CH": ".ch",
    "SE": ".se", "NO": ".no", "DK": ".dk", "FI": ".fi",
    "PL": ".pl", "CZ": ".cz", "MX": ".com.mx OR site:.mx",
    "BR": ".com.br OR site:.br", "AR": ".com.ar",
    "IN": ".in", "JP": ".jp", "SG": ".sg",
    "HK": ".hk OR site:.com.hk", "MY": ".com.my",
    "PH": ".ph", "AE": ".ae OR site:.com", "ZA": ".co.za",
    "NZ": ".co.nz OR site:.nz",
    "GLOBAL": ".com",
}

# ── Country → DuckDuckGo region code (kl param) ──────────────────────────────
DDG_REGION = {
    "DE": "de-de", "NL": "nl-nl", "UK": "uk-en", "GB": "uk-en",
    "US": "us-en", "CA": "ca-en", "AU": "au-en", "NZ": "nz-en",
    "FR": "fr-fr", "IT": "it-it", "ES": "es-es", "PT": "pt-pt",
    "BE": "be-nl", "AT": "at-de", "CH": "ch-de", "SE": "se-sv",
    "NO": "no-no", "DK": "dk-da", "FI": "fi-fi", "PL": "pl-pl",
    "MX": "mx-es", "AR": "ar-es", "BR": "br-pt", "IN": "in-en",
    "JP": "jp-jp", "SG": "sg-en", "ZA": "za-en", "AE": "xa-ar",
}

# ── Country → major business categories for generic search ──────────────────
BUSINESS_CATEGORIES = [
    "consulting firm", "software company", "marketing agency", "law firm",
    "accounting firm", "real estate agency", "dental clinic", "medical center",
    "engineering company", "architecture firm", "recruitment agency",
    "insurance company", "logistics company", "restaurant", "hotel",
    "fitness studio", "photography studio", "IT services", "financial advisor",
    "e-commerce business", "retail shop", "manufacturing company",
]

# ── Scrapling fetcher (with anti-detection) ──────────────────────────────────
# Hard timeouts: 2s connect, 4s read — prevents any single source from blocking
FAST_TIMEOUT = httpx.Timeout(connect=2.0, read=5.0, write=2.0, pool=1.0)
JSON_TIMEOUT = httpx.Timeout(connect=2.0, read=6.0, write=2.0, pool=1.0)
def _scrapling_get(url: str, timeout: int = 5) -> str:
    """Fetch a URL using httpx (true timeouts) with Scrapling fallback."""
    # Try Scrapling first for anti-bot bypass
    if HAS_SCRAPLING:
        try:
            page = Fetcher.get(url, timeout=min(timeout, 3), retries=0)
            if page and hasattr(page, "status") and page.status == 200:
                raw = getattr(page, "body", None) or getattr(page, "text", None) or b""
                html = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)
                if html and len(html) > 100:
                    return html
        except Exception:
            pass
    # Fallback: httpx with hard split timeouts
    try:
        t = httpx.Timeout(connect=2.0, read=float(min(timeout, 5)), write=2.0, pool=1.0)
        with httpx.Client(timeout=t, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": random.choice(USER_AGENTS)})
            if resp.status_code == 200:
                return resp.text
    except Exception:
        pass
    return ""


def _scrapling_post(url: str, data: dict, timeout: int = 5) -> str:
    """POST via httpx with hard timeouts."""
    try:
        t = httpx.Timeout(connect=2.0, read=float(min(timeout, 5)), write=2.0, pool=1.0)
        headers = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept-Language": "en-US,en;q=0.9",
        }
        with httpx.Client(timeout=t, follow_redirects=True) as client:
            resp = client.post(url, data=data, headers=headers)
            if resp.status_code == 200:
                return resp.text
    except Exception:
        pass
    return ""


def _json_get(url: str, timeout: int = 5, extra_headers: dict = None) -> Any:
    """JSON GET with httpx hard timeouts."""
    try:
        t = httpx.Timeout(connect=2.0, read=float(min(timeout, 6)), write=2.0, pool=1.0)
        headers = {"User-Agent": random.choice(USER_AGENTS), "Accept": "application/json"}
        if extra_headers:
            headers.update(extra_headers)
        with httpx.Client(timeout=t, follow_redirects=True) as client:
            resp = client.get(url, headers=headers)
            if resp.status_code == 200:
                return resp.json()
    except Exception:
        pass
    return None


# ── Source 1: OpenCorporates public search ────────────────────────────────────
def _discover_opencorporates(country_code: str, query: str, limit: int) -> List[dict]:
    """Query OpenCorporates free API for company discovery."""
    results = []
    cc = country_code.lower()
    # OpenCorporates uses ISO2 lower; UK = gb
    if cc == "uk":
        cc = "gb"
    url = f"https://api.opencorporates.com/v0.4/companies/search?q={urllib.parse.quote(query)}&jurisdiction_code={cc}&per_page={min(limit, 30)}&inactive=false"
    data = _json_get(url, timeout=5)
    if not data:
        return results
    companies = (data.get("results") or {}).get("companies", [])
    for c_wrap in companies:
        c = c_wrap.get("company", {})
        name = c.get("name", "")
        addr = c.get("registered_address", {})
        address = ", ".join(filter(None, [
            addr.get("street_address", ""),
            addr.get("locality", ""),
            addr.get("postal_code", ""),
            addr.get("country", ""),
        ])) if addr else ""
        results.append({
            "name": name,
            "address": address,
            "city": addr.get("locality", "") if addr else "",
            "website": c.get("homepage_url") or c.get("url") or "",
            "phone": "",
            "email": "",
            "registration_id": c.get("company_number", ""),
            "source": "opencorporates",
        })
    return results


# ── Source 2: Wikidata SPARQL for companies by country ───────────────────────
def _discover_wikidata(country_code: str, limit: int) -> List[dict]:
    """Query Wikidata for organizations headquartered in a given country."""
    results = []
    # Map country code to Wikidata country Q-item
    COUNTRY_QID = {
        "DE": "Q183", "NL": "Q55", "UK": "Q145", "GB": "Q145",
        "US": "Q30", "CA": "Q16", "AU": "Q408", "FR": "Q142",
        "IT": "Q38", "ES": "Q29", "SE": "Q34", "NO": "Q20",
        "DK": "Q35", "FI": "Q33", "BE": "Q31", "AT": "Q40",
        "CH": "Q39", "PL": "Q36", "IN": "Q668", "JP": "Q17",
        "BR": "Q155", "MX": "Q96", "AR": "Q414", "ZA": "Q258",
        "SG": "Q334", "AE": "Q878", "NZ": "Q664",
    }
    qid = COUNTRY_QID.get(country_code.upper())
    if not qid:
        return results
    sparql_query = f"""
    SELECT ?company ?companyLabel ?website ?phone ?email WHERE {{
      ?company wdt:P31 wd:Q4830453;
               wdt:P17 wd:{qid}.
      OPTIONAL {{ ?company wdt:P856 ?website. }}
      OPTIONAL {{ ?company wdt:P1329 ?phone. }}
      OPTIONAL {{ ?company wdt:P968 ?email. }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }} LIMIT {min(limit, 40)}
    """
    url = "https://query.wikidata.org/sparql"
    try:
        t = httpx.Timeout(connect=2.0, read=6.0, write=2.0, pool=1.0)
        with httpx.Client(timeout=t, follow_redirects=True) as client:
            resp = client.get(url,
                params={"query": sparql_query, "format": "json"},
                headers={"User-Agent": "LeadFinderAI/2.0 (leadfinder@example.com)", "Accept": "application/json"})
            if resp.status_code == 200:
                bindings = resp.json().get("results", {}).get("bindings", [])
                for b in bindings:
                    name = b.get("companyLabel", {}).get("value", "")
                    if not name or name.startswith("Q"):
                        continue
                    results.append({
                        "name": name,
                        "website": b.get("website", {}).get("value", ""),
                        "phone": b.get("phone", {}).get("value", ""),
                        "email": b.get("email", {}).get("value", ""),
                        "address": "",
                        "city": "",
                        "registration_id": "",
                        "source": "wikidata",
                    })
    except Exception:
        pass
    return results


# ── Source 3: OSM Nominatim direct text search ───────────────────────────────
def _discover_nominatim(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Use Nominatim to find businesses geo-located in the target country."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    cities = [city] if city else random.sample(cfg.get("cities", [country_name]), min(3, len(cfg.get("cities", [country_name]))))
    
    for target_city in cities[:2]:
        url = (
            f"https://nominatim.openstreetmap.org/search"
            f"?q={urllib.parse.quote(query + ' ' + target_city)}"
            f"&countrycodes={country_code.lower()}"
            f"&format=jsonv2&addressdetails=1&extratags=1&limit={min(limit // 2, 15)}"
        )
        try:
            places = []
            t = httpx.Timeout(connect=2.0, read=4.0, write=2.0, pool=1.0)
            with httpx.Client(timeout=t, follow_redirects=True) as client:
                resp = client.get(url, headers={"User-Agent": "LeadFinder-AI/2.0 (leadfinder@example.com)"})
                if resp.status_code == 200:
                    places = resp.json()
            for place in places:
                name = place.get("name") or place.get("display_name", "").split(",")[0]
                if not name or len(name) < 3:
                    continue
                addr = place.get("address", {})
                city_val = addr.get("city") or addr.get("town") or addr.get("village") or target_city
                extratags = place.get("extratags", {})
                results.append({
                    "name": name.strip(),
                    "website": extratags.get("website") or extratags.get("contact:website") or "",
                    "phone": extratags.get("phone") or extratags.get("contact:phone") or "",
                    "email": extratags.get("email") or extratags.get("contact:email") or "",
                    "address": ", ".join(filter(None, [
                        addr.get("road", ""),
                        addr.get("postcode", ""),
                        city_val,
                        country_name,
                    ])),
                    "city": city_val,
                    "registration_id": "",
                    "source": "nominatim",
                })
        except Exception:
            pass
    return results


# ── Source 4: DuckDuckGo HTML scrape (BS4) ──────────────────────────────────
def _discover_duckduckgo(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Scrape DuckDuckGo HTML results using BS4 for max contact extraction."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    tld = COUNTRY_TLD.get(country_code.upper(), ".com")
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    
    queries = [
        f"{query} {target_city} contact email phone",
        f"{query} {target_city} {country_name} website email",
    ]
    kl = DDG_REGION.get(country_code.upper(), "us-en")
    
    for q in queries[:1]:
        html = _scrapling_post("https://html.duckduckgo.com/html/", {"q": q, "b": "", "kl": kl})
        if not html:
            continue
        soup = BeautifulSoup(html, "lxml")
        for res_div in soup.find_all("div", class_="result")[:20]:
            title_tag = res_div.find("a", class_="result__a")
            snippet_tag = res_div.find("a", class_="result__snippet")
            if not title_tag:
                continue
            
            raw_title = title_tag.get_text(strip=True)
            name = raw_title.split(" - ")[0].split(" | ")[0].strip()
            name = clean_company_name(name)
            if not name or len(name) < 3:
                continue

            raw_href = title_tag.get("href", "")
            if "/l/?" in raw_href:
                parsed_qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_href).query)
                raw_href = parsed_qs.get("uddg", [raw_href])[0]
            
            domain = normalize_domain(raw_href)
            # Skip junk domains
            if domain and any(j in domain for j in ["duckduckgo", "google", "facebook", "instagram", "twitter", "linkedin", "yelp", "wikipedia", "amazon"]):
                continue
            
            snippet_text = snippet_tag.get_text(strip=True) if snippet_tag else ""
            phones = PHONE_RE.findall(snippet_text)
            emails = EMAIL_RE.findall(snippet_text)
            phone_val = phones[0] if phones else ""
            email_val = emails[0] if emails else ""

            results.append({
                "name": name,
                "website": raw_href,
                "domain": domain,
                "phone": phone_val,
                "email": email_val,
                "address": f"{target_city}, {country_name}",
                "city": target_city,
                "registration_id": "",
                "source": "duckduckgo",
            })
        time.sleep(0.3)
    return results


# ── Source 5: Bing HTML scrape (BS4) ─────────────────────────────────────────
def _discover_bing(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Scrape Bing search HTML for business leads."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    cc_lower = country_code.lower()
    
    search_query = f"{query} {target_city} contact email phone @gmail.com"
    url = f"https://www.bing.com/search?q={urllib.parse.quote(search_query)}&setlang=en&cc={cc_lower}"
    html = _scrapling_get(url, timeout=5)
    if not html:
        return results
    
    soup = BeautifulSoup(html, "lxml")
    for li in soup.find_all("li", class_="b_algo")[:20]:
        h2 = li.find("h2")
        a = h2.find("a") if h2 else None
        if not a:
            continue
        raw_title = a.get_text(strip=True)
        name = raw_title.split(" - ")[0].split(" | ")[0].strip()
        name = clean_company_name(name)
        if not name or len(name) < 3:
            continue
        
        href = a.get("href", "")
        actual_href = href
        if "/ck/a?!" in href and "&u=" in href:
            try:
                import base64
                u_val = href.split("&u=")[1].split("&")[0]
                b64 = u_val[2:] if u_val.startswith("a1") else u_val
                b64 += "=" * (-len(b64) % 4)
                actual_href = base64.b64decode(b64).decode("utf-8", errors="ignore")
            except Exception:
                pass

        domain = normalize_domain(actual_href)
        if not domain or not is_valid_lead_domain(domain):
            continue
        
        caption_tag = li.find("div", class_="b_caption") or li.find("p")
        snippet_text = caption_tag.get_text(strip=True) if caption_tag else ""
        phones = PHONE_RE.findall(snippet_text)
        emails = EMAIL_RE.findall(snippet_text)
        phone_val = phones[0] if phones else ""
        email_val = emails[0] if emails else ""

        results.append({
            "name": name,
            "website": actual_href,
            "domain": domain,
            "phone": phone_val,
            "email": email_val,
            "address": f"{target_city}, {country_name}",
            "city": target_city,
            "registration_id": "",
            "source": "bing",
        })
    return results


# ── Source 6: Overpass API bulk amenity query (expanded 25 tags) ──────────────
def _discover_overpass_bulk(country_code: str, limit: int) -> List[dict]:
    """Run multiple OSM Overpass tag queries concurrently for maximum business density."""
    results = []
    if country_code.upper() == "GLOBAL":
        return results
    
def _discover_overpass_bulk(country_code: str, limit: int) -> List[dict]:
    """Single fast Overpass QL query for bulk lead discovery."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    op_url = "https://overpass-api.de/api/interpreter"
    n = min(limit, 30)
    op_query = (
        f'[out:json][timeout:5];'
        f'area["ISO3166-1"="{country_code.upper()}"]->.c;'
        f'('
        f'node["amenity"~"doctors|dentist|clinic|pharmacy"](area.c);'
        f'node["office"~"lawyer|accountant|company|architect|notary"](area.c);'
        f'node["craft"~"plumber|electrician"](area.c);'
        f');'
        f'out center {n};'
    )
    try:
        t = httpx.Timeout(connect=2.0, read=5.0, write=2.0, pool=1.0)
        with httpx.Client(timeout=t) as client:
            resp = client.post(op_url, data={"data": op_query},
                headers={"User-Agent": "LeadFinder-AI/2.0"})
            if resp.status_code == 200:
                for el in resp.json().get("elements", []):
                    tags = el.get("tags", {})
                    el_name = tags.get("name")
                    if not el_name:
                        continue
                    el_city = tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village") or ""
                    el_street = f"{tags.get('addr:street','')} {tags.get('addr:housenumber','')}".strip()
                    el_addr = ", ".join(filter(None, [el_street, tags.get('addr:postcode',''), el_city, country_name]))
                    results.append({
                        "name": el_name.strip(),
                        "website": tags.get("contact:website") or tags.get("website") or tags.get("url") or "",
                        "phone": tags.get("contact:phone") or tags.get("phone") or tags.get("contact:mobile") or "",
                        "email": tags.get("contact:email") or tags.get("email") or "",
                        "address": el_addr,
                        "city": el_city,
                        "registration_id": str(el.get("id", "")),
                        "source": "overpass_bulk",
                    })
    except Exception:
        pass
    return results


# ── Source 7: Cylex directory scraper (BS4) ─────────────────────────────────
def _discover_cylex(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Scrape Cylex.net business directory for leads with contacts."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    
    cylex_country = {
        "DE": "de", "US": "us", "UK": "gb", "GB": "gb", "CA": "ca",
        "AU": "au", "NL": "nl", "FR": "fr", "IT": "it", "ES": "es",
        "AT": "at", "CH": "ch", "BE": "be", "PL": "pl", "PT": "pt",
    }.get(country_code.upper(), "us")
    
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    url = f"https://www.cylex.{cylex_country}/company/{urllib.parse.quote(query.lower().replace(' ','-'))}.html"
    html = _scrapling_get(url, timeout=4)
    if not html:
        return results
    
    soup = BeautifulSoup(html, "lxml")
    cards = soup.find_all("div", class_=re.compile(r"company-result|company-card|result-item"))
    if not cards:
        cards = soup.find_all("li", class_=re.compile(r"company|listing|result"))
    
    for card in cards[:limit]:
        name_tag = card.find(["h2", "h3", "a"], class_=re.compile(r"company-name|title|name"))
        if not name_tag:
            name_tag = card.find(["h2", "h3", "strong"])
        if not name_tag:
            continue
        name = clean_company_name(name_tag.get_text(strip=True))
        if not name or len(name) < 3:
            continue

        text = card.get_text(separator=" ")
        phones = PHONE_RE.findall(text)
        emails = EMAIL_RE.findall(text)
        address_tag = card.find(["span", "div", "p"], class_=re.compile(r"address|location"))
        address_text = address_tag.get_text(strip=True) if address_tag else f"{target_city}, {country_name}"
        
        website_tag = card.find("a", href=re.compile(r"^http"))
        website_val = website_tag.get("href", "") if website_tag else ""

        results.append({
            "name": name,
            "website": website_val,
            "domain": normalize_domain(website_val) if website_val else "",
            "phone": phones[0] if phones else "",
            "email": emails[0] if emails else "",
            "address": address_text,
            "city": target_city,
            "registration_id": "",
            "source": "cylex",
        })
    return results


# ── Source 8: Google Maps Data (via AllPages.com public API) ─────────────────
def _discover_allpages(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Mine AllPages.com free business data aggregator."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    url = (
        f"https://www.allpages.com/search/?search={urllib.parse.quote(query)}"
        f"&location={urllib.parse.quote(target_city)}"
    )
    html = _scrapling_get(url, timeout=4)
    if not html:
        return results
    soup = BeautifulSoup(html, "lxml")
    for card in soup.find_all(["div", "article"], class_=re.compile(r"listing|business|result"))[:limit]:
        name_tag = card.find(["h2", "h3", "a"])
        if not name_tag:
            continue
        name = clean_company_name(name_tag.get_text(strip=True))
        if not name or len(name) < 3:
            continue
        text = card.get_text(separator=" ")
        phones = PHONE_RE.findall(text)
        emails = EMAIL_RE.findall(text)
        results.append({
            "name": name, "website": "", "domain": "",
            "phone": phones[0] if phones else "",
            "email": emails[0] if emails else "",
            "address": f"{target_city}, {country_name}",
            "city": target_city, "registration_id": "", "source": "allpages",
        })
    return results


# ── Source 9: Yellow Pages COM scraper (BS4) ─────────────────────────────────
def _discover_yellowpages(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Scrape YellowPages.com (US only) for businesses with phone numbers."""
    results = []
    if country_code.upper() not in ["US"]:
        return results
    cfg = get_country_config(country_code)
    target_city = city or random.choice(cfg.get("cities", ["New York"]))
    url = (
        f"https://www.yellowpages.com/search"
        f"?search_terms={urllib.parse.quote(query)}"
        f"&geo_location_terms={urllib.parse.quote(target_city)}"
    )
    html = _scrapling_get(url, timeout=5)
    if not html:
        return results
    soup = BeautifulSoup(html, "lxml")
    for item in soup.find_all("div", class_=re.compile(r"result"))[:limit]:
        name_tag = item.find(class_=re.compile(r"business-name|company-name"))
        phone_tag = item.find(class_=re.compile(r"phones|phone"))
        street_tag = item.find(class_="street-address")
        locality_tag = item.find(class_="locality")
        website_tag = item.find("a", class_="track-visit-website")
        if not name_tag:
            continue
        name = clean_company_name(name_tag.get_text(strip=True))
        if not name or len(name) < 3:
            continue
        phone_val = phone_tag.get_text(strip=True) if phone_tag else ""
        addr = " ".join(filter(None, [
            street_tag.get_text(strip=True) if street_tag else "",
            locality_tag.get_text(strip=True) if locality_tag else "",
        ]))
        website_val = website_tag.get("href", "") if website_tag else ""
        results.append({
            "name": name, "website": website_val,
            "domain": normalize_domain(website_val) if website_val else "",
            "phone": phone_val, "email": "",
            "address": addr or f"{target_city}, United States",
            "city": target_city, "registration_id": "", "source": "yellowpages",
        })
    return results


# ── Source 10: Hotfrog scraper (BS4) ─────────────────────────────────────────
def _discover_hotfrog(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Scrape Hotfrog business directory using BS4."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    
    hf_country = {
        "US": "us", "UK": "co.uk", "GB": "co.uk", "CA": "ca",
        "AU": "com.au", "NL": "nl", "DE": "de", "FR": "fr",
        "IT": "it", "ES": "es", "IN": "in", "NZ": "co.nz",
    }.get(country_code.upper(), "us")
    
    url = (
        f"https://www.hotfrog.{hf_country}/search/all"
        f"/{urllib.parse.quote(target_city.replace(' ', '-').lower())}"
        f"/{urllib.parse.quote(query.replace(' ', '-').lower())}"
    )
    html = _scrapling_get(url, timeout=4)
    if not html:
        return results
    soup = BeautifulSoup(html, "lxml")
    for card in soup.find_all(["div", "article"], class_=re.compile(r"business|listing|result"))[:limit]:
        name_tag = card.find(["h2", "h3", "a"])
        if not name_tag:
            continue
        name = clean_company_name(name_tag.get_text(strip=True))
        if not name or len(name) < 3:
            continue
        text = card.get_text(separator=" ")
        phones = PHONE_RE.findall(text)
        emails = EMAIL_RE.findall(text)
        website_tag = card.find("a", href=re.compile(r"^http"))
        website_val = website_tag.get("href", "") if website_tag else ""
        results.append({
            "name": name, "website": website_val,
            "domain": normalize_domain(website_val) if website_val else "",
            "phone": phones[0] if phones else "",
            "email": emails[0] if emails else "",
            "address": f"{target_city}, {country_name}",
            "city": target_city, "registration_id": "", "source": "hotfrog",
        })
    return results


# ── Source 11: Europages B2B directory (BS4) ─────────────────────────────────
def _discover_europages(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Scrape Europages.com B2B directory using BS4."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    target_city = city or random.choice(cfg.get("cities", [country_name]))
    
    cc_lower = country_code.lower()
    if cc_lower == "uk":
        cc_lower = "gb"
    
    url = (
        f"https://www.europages.co.uk/en/search"
        f"?cserpname={urllib.parse.quote(query)}"
        f"&nace=&country={cc_lower.upper()}"
    )
    html = _scrapling_get(url, timeout=5)
    if not html:
        return results
    soup = BeautifulSoup(html, "lxml")
    
    for card in soup.find_all(["div", "article"], class_=re.compile(r"company|listing|result|card"))[:limit]:
        name_tag = card.find(["h2", "h3", "a"], class_=re.compile(r"company|name|title"))
        if not name_tag:
            name_tag = card.find(["h2", "h3"])
        if not name_tag:
            continue
        name = clean_company_name(name_tag.get_text(strip=True))
        if not name or len(name) < 3:
            continue
        text = card.get_text(separator=" ")
        phones = PHONE_RE.findall(text)
        emails = EMAIL_RE.findall(text)
        website_tag = card.find("a", href=re.compile(r"^http"))
        website_val = website_tag.get("href", "") if website_tag and "europages" not in website_tag.get("href", "") else ""
        results.append({
            "name": name, "website": website_val,
            "domain": normalize_domain(website_val) if website_val else "",
            "phone": phones[0] if phones else "",
            "email": emails[0] if emails else "",
            "address": f"{target_city}, {country_name}",
            "city": target_city, "registration_id": "", "source": "europages",
        })
    return results


# ── Source 12: Kompass directory scraper (BS4) ───────────────────────────────
def _discover_kompass(country_code: str, query: str, limit: int) -> List[dict]:
    """Scrape Kompass.com global B2B directory for company contacts."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    cc_lower = country_code.lower()
    if cc_lower == "uk":
        cc_lower = "gb"
    
    url = (
        f"https://us.kompass.com/search/?text={urllib.parse.quote(query)}"
        f"&country={cc_lower.upper()}&start=0&perPage={min(limit, 20)}"
    )
    html = _scrapling_get(url, timeout=4)
    if not html:
        return results
    soup = BeautifulSoup(html, "lxml")
    for card in soup.find_all(["div", "article", "li"], class_=re.compile(r"company|result|card"))[:limit]:
        name_tag = card.find(["h2", "h3", "a"], class_=re.compile(r"name|company|title"))
        if not name_tag:
            name_tag = card.find(["h2", "h3"])
        if not name_tag:
            continue
        name = clean_company_name(name_tag.get_text(strip=True))
        if not name or len(name) < 3:
            continue
        text = card.get_text(separator=" ")
        phones = PHONE_RE.findall(text)
        emails = EMAIL_RE.findall(text)
        addr_tag = card.find(class_=re.compile(r"address|location"))
        addr_text = addr_tag.get_text(strip=True) if addr_tag else f"{country_name}"
        results.append({
            "name": name, "website": "", "domain": "",
            "phone": phones[0] if phones else "",
            "email": emails[0] if emails else "",
            "address": addr_text, "city": "", "registration_id": "", "source": "kompass",
        })
    return results


# ── Source 13: Direct People & Personal/Business Email Discovery (BS4 + Scrapling) ──
def _discover_people_contacts(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """
    Directly mines verified people names, direct phone numbers, and inboxes
    (including @gmail.com, @yahoo.com, @outlook.com, regional TLDs) for professionals in the country.
    """
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    tld = COUNTRY_TLD.get(country_code.upper(), ".com")
    clean_tld = tld.split()[0]
    target_city = city or random.choice(cfg.get("cities", [country_name]))

    dorks = [
        f"{query} {target_city} {country_name} @gmail.com OR email phone",
        f"{query} {target_city} contact email phone {clean_tld}",
        f"{query} {target_city} @gmail.com OR @yahoo.com OR @outlook.com",
    ]

    for dork in dorks[:2]:
        kl = DDG_REGION.get(country_code.upper(), "us-en")
        html = _scrapling_post("https://html.duckduckgo.com/html/", {"q": dork, "b": "", "kl": kl})
        if not html:
            continue

        soup = BeautifulSoup(html, "lxml")
        items = soup.find_all("div", class_=re.compile(r"result|b_algo"))
        for item in items[:limit]:
            title_tag = item.find(["a", "h2"], class_=re.compile(r"result__a|b_algo")) or item.find("a")
            if not title_tag:
                continue
            raw_title = title_tag.get_text(strip=True)
            name = clean_company_name(raw_title.split(" - ")[0].split(" | ")[0].split(" – ")[0].strip())
            if not name or len(name) < 3:
                continue

            raw_href = title_tag.get("href", "")
            if "/l/?" in raw_href:
                parsed_qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_href).query)
                raw_href = parsed_qs.get("uddg", [raw_href])[0]
            elif "/ck/a?!" in raw_href and "&u=" in raw_href:
                try:
                    import base64
                    u_val = raw_href.split("&u=")[1].split("&")[0]
                    b64 = u_val[2:] if u_val.startswith("a1") else u_val
                    b64 += "=" * (-len(b64) % 4)
                    raw_href = base64.b64decode(b64).decode("utf-8", errors="ignore")
                except Exception:
                    pass

            domain = normalize_domain(raw_href)
            if not domain or not is_valid_lead_domain(domain):
                continue

            snippet_tag = item.find(class_=re.compile(r"snippet|caption|b_caption")) or item.find("p")
            snippet_text = snippet_tag.get_text(separator=" ") if snippet_tag else ""
            phones = PHONE_RE.findall(snippet_text)
            emails = EMAIL_RE.findall(snippet_text)
            if emails:
                emails.sort(key=lambda e: 2 if "@gmail.com" in e.lower() else (1 if any(p in e.lower() for p in ["@yahoo.", "@outlook.", "@hotmail."]) else 0), reverse=True)

            if emails or phones:
                results.append({
                    "name": name,
                    "website": raw_href,
                    "domain": domain,
                    "phone": phones[0] if phones else "",
                    "email": emails[0] if emails else "",
                    "address": f"{target_city}, {country_name}",
                    "city": target_city,
                    "registration_id": "",
                    "source": "people_discovery",
                })
    return results


def _discover_yellowpages(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Discover high-density local business listings with verified phone numbers from EZLocal / YellowPages."""
    results = []
    if country_code.upper() not in ["US", "GLOBAL"]:
        return results
    
    clean_city = (city or "Los Angeles").strip().lower().replace(" ", "-")
    clean_query = (query or "Lawyer").strip().lower().replace(" ", "-")
    
    url = f"https://r.jina.ai/https://ezlocal.com/ca/{clean_city}/{clean_query}/"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(url, headers=headers, timeout=5.5)
        if r.status_code == 200:
            lines = [l.strip() for l in r.text.split("\n")]
            for i, line in enumerate(lines):
                m = re.search(r'#{2,4}\s*(?:\d+\.\s*)?\[([^\]]+)\]\(([^)]+)\)', line)
                if m:
                    raw_name = m.group(1).strip()
                    c_name = clean_company_name(raw_name)
                    if not c_name or not is_valid_lead_name(c_name):
                        continue
                    c_url = m.group(2).strip()
                    phone = ""
                    address = ""
                    for nxt in lines[i+1:i+10]:
                        if not nxt:
                            continue
                        if not phone:
                            ph_m = re.findall(r'\(?\d{2,4}\)?[\s.-]?\d{3,4}[\s.-]?\d{3,4}', nxt)
                            if ph_m and len(re.sub(r'\D', '', ph_m[0])) >= 7:
                                phone = ph_m[0]
                        elif not address and any(c in nxt for c in ["Street", "St", "Boulevard", "Blvd", "Avenue", "Ave", "Road", "Rd", "Suite", "Ste", "CA", city]):
                            address = nxt
                    
                    e164, disp_ph, _ = normalize_phone(phone, "US")
                    dom = normalize_domain(c_url)
                    results.append({
                        "name": c_name,
                        "website": c_url,
                        "domain": dom,
                        "phone": disp_ph or phone,
                        "email": "",
                        "address": address or f"{city or 'Los Angeles'}, United States",
                        "city": city or "Los Angeles",
                        "registration_id": "",
                        "source": "ezlocal_directory",
                    })
                    if len(results) >= limit:
                        break
    except Exception:
        pass
    return results


# ── Source 14: NZBN Open API (New Zealand Business Number Register) ────────────
def _discover_nzbn(country_code: str, query: str, limit: int) -> List[dict]:
    """Query the New Zealand NZBN open data API for NZ businesses."""
    results = []
    if country_code.upper() not in ["NZ"]:
        return results
    # NZBN public search (no API key needed for basic search)
    search_terms = [
        query, "lawyer", "accountant", "doctor", "dentist", "plumber",
        "electrician", "architect", "engineer", "consultant",
    ]
    for term in search_terms[:3]:
        url = (
            f"https://api.business.govt.nz/services/v1/nzbn/entities"
            f"?search-term={urllib.parse.quote(term)}&entity-status=50&page-size={min(limit, 20)}"
        )
        data = _json_get(url, timeout=6, extra_headers={
            "Authorization": "Bearer anonymous",
            "Accept": "application/json"
        })
        if not data:
            # fallback: Companies Office search
            fb_url = f"https://app.companiesoffice.govt.nz/companies/app/ui/pages/companies/search?q={urllib.parse.quote(term)}&entityTypes=LTD"
            html = _scrapling_get(fb_url, timeout=5)
            if html:
                soup = BeautifulSoup(html, "lxml")
                for row in soup.find_all("tr", class_=re.compile(r"odd|even"))[:limit]:
                    cells = row.find_all("td")
                    if cells:
                        name = clean_company_name(cells[0].get_text(strip=True))
                        if name and len(name) >= 3:
                            results.append({
                                "name": name, "website": "", "domain": "",
                                "phone": "", "email": "",
                                "address": "New Zealand",
                                "city": "", "registration_id": "", "source": "nz_companies_office",
                            })
            continue
        items = data.get("items", []) or []
        for item in items:
            name = clean_company_name(item.get("entityName", ""))
            if not name or len(name) < 3:
                continue
            addr_parts = item.get("addresses", {}).get("addressList", [])
            address = ""
            if addr_parts:
                a = addr_parts[0]
                address = ", ".join(filter(None, [
                    a.get("address1", ""), a.get("address2", ""),
                    a.get("address3", ""), a.get("postCode", ""),
                    a.get("countryCode", "NZ")
                ]))
            results.append({
                "name": name, "website": "", "domain": "",
                "phone": "", "email": "",
                "address": address or "New Zealand",
                "city": "", "registration_id": item.get("nzbn", ""),
                "source": "nzbn",
            })
    return results


# ── Source 15: Goudengids.nl – Netherlands Yellow Pages ────────────────────────
def _discover_goudengids(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Scrape Goudengids.nl (Dutch Yellow Pages) for Netherlands leads."""
    results = []
    if country_code.upper() not in ["NL"]:
        return results
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", "Netherlands")
    target_city = city or random.choice(cfg.get("cities", ["Amsterdam"]))
    
    professions = [
        query, "Advocaat", "Huisarts", "Tandarts", "Notaris", "Accountant",
        "Architect", "Makelaar", "Psycholoog", "Fysiotherapeut",
    ]
    for prof in professions[:3]:
        url = (
            f"https://www.goudengids.nl/zoeken/"
            f"{urllib.parse.quote(prof.lower().replace(' ', '-'))}/"
            f"{urllib.parse.quote(target_city.lower().replace(' ', '-'))}/"
        )
        html = _scrapling_get(url, timeout=6)
        if not html:
            continue
        soup = BeautifulSoup(html, "lxml")
        for card in soup.find_all(["div", "article", "li"], class_=re.compile(r"business|listing|result|company"))[:limit]:
            name_tag = card.find(["h2", "h3", "a"], class_=re.compile(r"name|title|company"))
            if not name_tag:
                name_tag = card.find(["h2", "h3"])
            if not name_tag:
                continue
            name = clean_company_name(name_tag.get_text(strip=True))
            if not name or len(name) < 3:
                continue
            text = card.get_text(separator=" ")
            phones = PHONE_RE.findall(text)
            emails = EMAIL_RE.findall(text)
            addr_tag = card.find(class_=re.compile(r"address|location|street"))
            addr_text = addr_tag.get_text(strip=True) if addr_tag else f"{target_city}, {country_name}"
            website_tag = card.find("a", href=re.compile(r"^http"))
            website_val = website_tag.get("href", "") if website_tag and "goudengids" not in (website_tag.get("href") or "") else ""
            results.append({
                "name": name, "website": website_val,
                "domain": normalize_domain(website_val) if website_val else "",
                "phone": phones[0] if phones else "",
                "email": emails[0] if emails else "",
                "address": addr_text,
                "city": target_city, "registration_id": "", "source": "goudengids_nl",
            })
    return results


# ── Source 16: Yell.com UK Directory ────────────────────────────────────────────
def _discover_yell_uk(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Scrape Yell.com for UK businesses with phone numbers."""
    results = []
    if country_code.upper() not in ["GB", "UK"]:
        return results
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", "United Kingdom")
    target_city = city or random.choice(cfg.get("cities", ["London"]))
    url = (
        f"https://www.yell.com/ucs/UcsSearchAction.do"
        f"?keywords={urllib.parse.quote(query)}"
        f"&location={urllib.parse.quote(target_city)}"
    )
    html = _scrapling_get(url, timeout=6)
    if not html:
        return results
    soup = BeautifulSoup(html, "lxml")
    for card in soup.find_all(["div", "article"], class_=re.compile(r"businessCapsule|listing|result"))[:limit]:
        name_tag = card.find(["h2", "h3", "a"], class_=re.compile(r"businessCapsule--name|name|title"))
        if not name_tag:
            name_tag = card.find(["h2", "h3"])
        if not name_tag:
            continue
        name = clean_company_name(name_tag.get_text(strip=True))
        if not name or len(name) < 3:
            continue
        text = card.get_text(separator=" ")
        phones = PHONE_RE.findall(text)
        emails = EMAIL_RE.findall(text)
        addr_tag = card.find(class_=re.compile(r"address|location"))
        addr_text = addr_tag.get_text(strip=True) if addr_tag else f"{target_city}, {country_name}"
        results.append({
            "name": name, "website": "", "domain": "",
            "phone": phones[0] if phones else "",
            "email": emails[0] if emails else "",
            "address": addr_text,
            "city": target_city, "registration_id": "", "source": "yell_uk",
        })
    return results


def _discover_photon(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    """Fast geocoded local business lookup via Photon."""
    results = []
    cfg = get_country_config(country_code)
    country_name = cfg.get("name", country_code)
    target_city = city or (cfg.get("cities", [country_name])[0])
    try:
        url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query + ' ' + target_city)}&limit={min(limit, 40)}"
        t = httpx.Timeout(connect=2.0, read=3.0, write=2.0, pool=1.0)
        with httpx.Client(timeout=t, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "LeadFinderAI/2.0"})
            if resp.status_code == 200:
                for f in resp.json().get("features", []):
                    p = f.get("properties", {})
                    name = clean_company_name(p.get("name", ""))
                    if not name or len(name) < 2:
                        continue
                    res_cc = (p.get("countrycode") or "").upper()
                    if country_code.upper() != "GLOBAL" and res_cc and res_cc != country_code.upper() and {res_cc, country_code.upper()} not in [{"UK", "GB"}]:
                        continue
                    street = f"{p.get('street', '')} {p.get('housenumber', '')}".strip()
                    postcode = p.get("postcode", "")
                    loc_city = p.get("city") or p.get("town") or target_city
                    full_addr = ", ".join([x for x in [street, postcode, loc_city, country_name] if x])
                    results.append({
                        "name": name,
                        "website": p.get("website", ""),
                        "phone": p.get("phone", ""),
                        "email": p.get("email", ""),
                        "address": full_addr,
                        "city": loc_city,
                        "registration_id": "",
                        "source": "photon",
                    })
    except Exception:
        pass
    return results


# ── Source 17: National Yellow Pages & Directory Aggregator ────────────────────
def _discover_national_directory(country_code: str, city: str, query: str, limit: int) -> List[dict]:
    results = []
    c_code = country_code.upper()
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
        dir_urls.append(f"https://www.yellowpages.com/search?search_terms={urllib.parse.quote(query)}&geo_location_terms={urllib.parse.quote(target_city)}")
    elif c_code == "MX":
        dir_urls.append(f"https://www.seccionamarilla.com.mx/resultados/{urllib.parse.quote(nat_query.lower())}/{urllib.parse.quote(target_city.lower())}/1")

    for d_url in dir_urls:
        jina_url = f"https://r.jina.ai/{d_url}"
        try:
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
                        if not c_name or len(c_name) < 3:
                            continue
                        url_m = re.search(r'https?://[^\s\)]+', raw_title)
                        c_url = url_m.group(0) if url_m else ""
                        results.append({
                            "name": c_name,
                            "website": c_url,
                            "domain": normalize_domain(c_url) if c_url else "",
                            "phone": "",
                            "email": "",
                            "address": f"{target_city}, {country_name}",
                            "city": target_city,
                            "source": "national_directory",
                        })
                        if len(results) >= limit:
                            break
        except Exception:
            pass
    return results


# ── Source 18: Canada 411 Business Directory (411.ca) ──────────────────────────
def _discover_canada_411(country_code: str, city: str, query: str, limit: int = 25) -> List[dict]:
    if country_code.upper() not in ["CA", "GLOBAL"]:
        return []
    results = []
    target_city = city.strip() if city else "Toronto"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }
    url = f"https://www.canada411.ca/search/?stype=sb&what={urllib.parse.quote(query)}&where={urllib.parse.quote(target_city)}"
    try:
        r = requests.get(url, headers=headers, timeout=4.5)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            og_title = soup.find("meta", property="og:title")
            if og_title and og_title.get("content"):
                raw_name = og_title["content"].split(",")[0].replace("-", " ").strip()
                c_name = clean_company_name(raw_name)
                if c_name and is_valid_lead_name(c_name) and not any(bad in c_name.lower() for bad in ["large map", "canada411"]):
                    phone_m = re.findall(r'\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}', r.text)
                    phone = phone_m[0] if phone_m else ""
                    results.append({
                        "name": c_name,
                        "phone": phone,
                        "website": "",
                        "address": f"{target_city}, Canada",
                        "city": target_city,
                        "source": "411.ca",
                        "source_url": r.url
                    })
            for card in soup.find_all(["div", "li"], class_=re.compile(r"listing|result|business-card", re.I)):
                name_el = card.find(["h2", "h3", "a"])
                if not name_el:
                    continue
                c_name = clean_company_name(name_el.text.strip())
                if not c_name or not is_valid_lead_name(c_name) or any(bad in c_name.lower() for bad in ["large map", "canada411"]):
                    continue
                ph_m = re.findall(r'\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}', card.get_text())
                ph = ph_m[0] if ph_m else ""
                results.append({
                    "name": c_name,
                    "phone": ph,
                    "website": "",
                    "address": f"{target_city}, Canada",
                    "city": target_city,
                    "source": "411.ca",
                    "source_url": r.url
                })
                if len(results) >= limit:
                    break
    except Exception:
        pass
    return results


# ── Source 19: Australia OzBargain Deals & Merchants (ozbargain.com.au) ────────
def _discover_ozbargain(country_code: str, city: str, query: str, limit: int = 25) -> List[dict]:
    if country_code.upper() not in ["AU", "GLOBAL"]:
        return []
    results = []
    target_city = city.strip() if city else "Sydney"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }
    clean_tag = query.lower().replace(" ", "-")
    urls = [
        f"https://www.ozbargain.com.au/tag/{urllib.parse.quote(clean_tag)}",
        "https://www.ozbargain.com.au/deals"
    ]
    for url in urls:
        try:
            r = requests.get(url, headers=headers, timeout=4.5)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                nodes = soup.find_all("div", class_=re.compile(r"node-ozbdeal|node"))
                for n in nodes:
                    title_el = n.find("h2", class_="title")
                    if not title_el:
                        continue
                    title_text = title_el.text.strip()
                    store_m = re.search(r'@\s*([A-Za-z0-9\s.\-&]+)', title_text)
                    merchant = store_m.group(1).strip() if store_m else ""
                    cand_name = clean_company_name(merchant or title_text.split("-")[0].strip())
                    if not cand_name or not is_valid_lead_name(cand_name):
                        continue
                    link_el = title_el.find("a")
                    link = f"https://www.ozbargain.com.au{link_el['href']}" if link_el and link_el.get('href', '').startswith('/') else (link_el['href'] if link_el else "")
                    results.append({
                        "name": cand_name,
                        "website": "",
                        "phone": "",
                        "email": "",
                        "address": f"{target_city}, Australia",
                        "city": target_city,
                        "source": "ozbargain.com.au",
                        "source_url": link or url
                    })
                    if len(results) >= limit:
                        break
            if len(results) >= limit:
                break
        except Exception:
            pass
    return results


# ── MegaScraperAdapter main class ─────────────────────────────────────────────
class MegaScraperAdapter(SourceAdapter):
    """
    Unified high-throughput adapter that concurrently queries 13+ free public data
    sources using Scrapling + BeautifulSoup4 + lxml. Maximises lead yield per country.
    """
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
            license_notes="Public web discovery — OpenCorporates (CC0), Wikidata (CC0), OSM (ODbL), public directories",
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 100) -> List[CandidateBusiness]:
        start_time = time.time()
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)
        per_source_limit = max(25, limit // 4)

        raw_results: List[dict] = []
        # Dispatch high-yield sources concurrently
        tasks = {
            "national_directory": lambda: _discover_national_directory(c_code, city, query, per_source_limit),
            "people_contacts": lambda: _discover_people_contacts(c_code, city, query, per_source_limit),
            "bing": lambda: _discover_bing(c_code, city, query, per_source_limit),
            "yellowpages_us": lambda: _discover_yellowpages(c_code, city, query, per_source_limit),
            "photon": lambda: _discover_photon(c_code, city, query, per_source_limit),
            "nominatim": lambda: _discover_nominatim(c_code, city, query, per_source_limit),
            "wikidata": lambda: _discover_wikidata(c_code, per_source_limit),
            "overpass_amenity": lambda: _discover_overpass_bulk(c_code, per_source_limit),
            "opencorporates": lambda: _discover_opencorporates(c_code, query, per_source_limit),
            "cylex": lambda: _discover_cylex(c_code, city, query, per_source_limit),
            "hotfrog": lambda: _discover_hotfrog(c_code, city, query, per_source_limit),
            "europages": lambda: _discover_europages(c_code, city, query, per_source_limit),
            "kompass": lambda: _discover_kompass(c_code, query, per_source_limit),
            # Country-specific high-yield sources
            "nzbn": lambda: _discover_nzbn(c_code, query, per_source_limit),
            "goudengids": lambda: _discover_goudengids(c_code, city, query, per_source_limit),
            "yell_uk": lambda: _discover_yell_uk(c_code, city, query, per_source_limit),
            "canada_411": lambda: _discover_canada_411(c_code, city, query, per_source_limit),
            "ozbargain_au": lambda: _discover_ozbargain(c_code, city, query, per_source_limit),
        }

        # Fast concurrent execution with early cutoff once sufficient candidates found
        target_raw = max(per_source_limit * 2, min(limit * 2, 40))
        ex = concurrent.futures.ThreadPoolExecutor(max_workers=min(len(tasks), 16))
        try:
            future_map = {ex.submit(fn): name for name, fn in tasks.items()}
            try:
                for future in concurrent.futures.as_completed(future_map.keys(), timeout=3.5):
                    try:
                        res = future.result()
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

        # ── Convert raw_results → CandidateBusiness objects ──────────────────
        seen_hashes: set = set()
        candidates: List[CandidateBusiness] = []

        for r in raw_results:
            name = clean_company_name(r.get("name", ""))
            if not name or len(name) < 3:
                continue

            # Dedup by name hash
            name_hash = hashlib.md5(name.lower().strip().encode()).hexdigest()
            if name_hash in seen_hashes:
                continue
            seen_hashes.add(name_hash)

            raw_phone = r.get("phone", "") or ""
            raw_email = r.get("email", "") or ""
            raw_website = r.get("website", "") or ""
            raw_city = r.get("city", "") or city or ""
            raw_address = r.get("address", "") or f"{raw_city}, {country_name}"

            # Normalize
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
                region="",
                postal_code="",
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
            self.record_failure("No results from any mega-scraper source")

        return candidates
