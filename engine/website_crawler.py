# -*- coding: utf-8 -*-
"""
Targeted Website Crawler & Contact Enrichment Engine for Strata.
Uses Obscura Stealth Engine + BeautifulSoup4 + lxml + Agent-Reach + Jina Reader
for maximum contact extraction from business websites.
Enforces strict domain crawl budgets (max 5 pages per domain) and extracts:
  - Direct emails (mailto:, obfuscated [at], JSON-LD)
  - Phone numbers (tel:, JSON-LD, regex)
  - Physical addresses (JSON-LD, hCard, footer text)
  - Contact names (JSON-LD Person schema)
"""

import re
import time
import json
import random
import requests
import urllib.parse
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from typing import Dict, List, Any, Optional, Set
import concurrent.futures
import warnings
import urllib3
import urllib3.exceptions
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

_dns_resolver: Any = None
try:
    import dns.resolver as _dns_resolver
    HAS_DNS = True
except Exception:
    HAS_DNS = False

import os
import sys
import importlib

# Ensure agent-reach submodule is available for direct imports
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _ar_dir in ("web_reading", "agent_reach_repo"):
    AGENT_REACH_PATH = os.path.join(PROJECT_ROOT, _ar_dir)
    if os.path.isdir(AGENT_REACH_PATH) and AGENT_REACH_PATH not in sys.path:
        sys.path.insert(0, AGENT_REACH_PATH)
        break

WebChannel = None
HAS_AGENT_REACH = False
try:
    _web_mod = importlib.import_module("agent_reach.channels.web")
    WebChannel = getattr(_web_mod, "WebChannel", None)
    HAS_AGENT_REACH = WebChannel is not None
except Exception:
    HAS_AGENT_REACH = False
    WebChannel = None

from .normalization import normalize_domain, normalize_email, normalize_phone, clean_company_name
from .country_intelligence import get_country_config
from .obscura_bridge import GLOBAL_OBSCURA
from .blood_browser_bridge import GLOBAL_BLOOD_BROWSER, looks_like_spa_or_thin

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
]

EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,7}\b')
PHONE_PATTERN = re.compile(r'(?:\+\d{1,3}[\s\-\.]?)?\(?\d{2,4}\)?[\s\-\.]?\d{3,5}[\s\-\.]?\d{3,5}')
ADDRESS_PATTERN = re.compile(
    r'\d{1,5}\s+[\w\s\.\-]{3,50},\s*[\w\s]{2,40},?\s*[A-Z]{2,3}[\s\-]\d{4,10}',
    re.IGNORECASE
)

# Country-specific contact page prioritization (legal disclosure pages ALWAYS contain verified contacts)
COUNTRY_SUBPAGES = {
    "DE": ["/impressum", "/kontakt", "/about", "/team"],
    "AT": ["/impressum", "/kontakt", "/ueber-uns"],
    "CH": ["/impressum", "/kontakt", "/ueber-uns"],
    "FR": ["/mentions-legales", "/contact", "/a-propos"],
    "BE": ["/mentions-legales", "/contact", "/over-ons"],
    "NL": ["/contact", "/over-ons", "/colofon"],
    "ES": ["/aviso-legal", "/contacto", "/sobre-nosotros"],
    "MX": ["/aviso-legal", "/contacto", "/acerca-de"],
    "IT": ["/contatti", "/chi-siamo", "/note-legali"],
    "UK": ["/contact", "/contact-us", "/about-us", "/team"],
    "US": ["/contact", "/contact-us", "/about", "/about-us"],
}

DEFAULT_SUBPAGES = ["/contact", "/contact-us", "/about", "/about-us", "/kontakt", "/impressum"]

# Social profile extraction patterns (Instagram, Facebook, LinkedIn)
SOCIAL_RE = {
    "instagram": re.compile(r"https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]+)", re.I),
    "facebook": re.compile(r"https?://(?:www\.|m\.|web\.)?facebook\.com/([A-Za-z0-9_.\-]+)", re.I),
    "linkedin": re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/(?:company|in|school)/([A-Za-z0-9_.\-%]+)", re.I),
}

_SKIP_SOCIAL_HANDLE = {
    "", "home", "pages", "people", "help", "about", "policies", "policy",
    "legal", "tos", "privacy", "settings", "sharer", "tr", "profile.php",
    "plugins", "dialog", "intent", "login", "share.php", "permalink.php",
    "p", "reel", "reels", "explore", "stories", "tv", "watch", "events",
    "groups", "marketplace", "gaming", "photo", "hashtag", "search"
}

# Domains to skip during targeted company website crawling (social networks, aggregators)
SKIP_DOMAINS = [
    "facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com",
    "youtube.com", "tiktok.com", "pinterest.com", "wikipedia.org", "yelp.com",
    "tripadvisor.com", "yellowpages.com", "google.com", "apple.com", "microsoft.com",
    "github.com", "wa.me", "t.me", "bit.ly", "goo.gl",
    "altibbi.com", "vezeeta.com", "mawdoo3.com", "webteb.com", "edarabia.com",
    "nih.gov", "ncbi.nlm.nih.gov", "medium.com", "quora.com", "reddit.com"
]

ANTIBOT_MARKERS = [
    "just a moment...",
    "attention required! | cloudflare",
    "cloudflare ray id",
    "cf-chl-bypass",
    "ddos protection by cloudflare",
    "enable javascript and cookies",
    "access denied",
    "403 forbidden",
    "please verify you are a human",
    "security verification",
    "shieldsquare",
    "distil networks",
    "datadome",
]

def _is_blocked(text: str) -> bool:
    """Detect if page content is an anti-bot challenge or block page."""
    if not text:
        return False
    sample = text[:3000].lower()
    return any(m in sample for m in ANTIBOT_MARKERS)


def decode_cloudflare_email(cf_hex: str) -> str:
    """Decode Cloudflare data-cfemail hex-encoded protected email strings."""
    try:
        if not cf_hex or len(cf_hex) < 4:
            return ""
        r = int(cf_hex[:2], 16)
        return "".join([chr(int(cf_hex[i:i+2], 16) ^ r) for i in range(2, len(cf_hex), 2)])
    except Exception:
        return ""


def _get_html(url: str, timeout: float = 4.0, skip_obscura: bool = False) -> str:
    """
    Fetch URL using Obscura Stealth Engine and Agent-Reach / Jina Reader fallback.
    """
    if not url or not url.startswith("http"):
        return ""

    # 1. Try Obscura stealth request first (unless caller already attempted it)
    if not skip_obscura:
        obscura_html = GLOBAL_OBSCURA.fetch_stealth(url, timeout=timeout)
        if obscura_html and len(obscura_html.strip()) >= 100 and not _is_blocked(obscura_html):
            return obscura_html

    # 2. Agent-Reach WebChannel Jina Reader fallback
    if HAS_AGENT_REACH and WebChannel:
        try:
            web_ch = WebChannel()
            jina_text = web_ch.read(url)
            if jina_text and not _is_blocked(jina_text):
                return jina_text
        except Exception:
            pass

    # 4. Fallback to direct Jina Reader
    jina_text = read_url_jina_markdown(url, timeout=timeout + 2)
    if jina_text and not _is_blocked(jina_text):
        return jina_text

    return ""


def read_url_jina_markdown(url: str, timeout: float = 8.0) -> str:
    """
    Clean Markdown reader: tries local JS-capable Blood Browser FIRST (zero external
    rate limits), then falls back to Agent-Reach Jina Reader (r.jina.ai).
    """
    clean_target = str(url).strip()
    if not clean_target.startswith("http"):
        clean_target = "https://" + clean_target

    if GLOBAL_BLOOD_BROWSER.is_available():
        bb_md = GLOBAL_BLOOD_BROWSER.fetch_markdown(clean_target, timeout_ms=min(int(timeout * 1000), 9000))
        if bb_md and len(bb_md.strip()) >= 80 and not _is_blocked(bb_md):
            return bb_md

    from .http_client import get_text
    jina_url = f"https://r.jina.ai/{clean_target}"
    headers = {
        "User-Agent": "LeadFinder-AI/3.0 (research-crawler@leadfinder.local)",
        "Accept": "text/markdown, text/plain, */*",
    }
    return get_text(jina_url, headers=headers, timeout=(1.2, float(timeout)), host_cooldown=90.0)


_MX_CACHE: Dict[str, bool] = {}

def verify_email_dns_mx(email_str: str) -> bool:
    """Validates domain DNS MX records with in-memory caching."""
    if not email_str or "@" not in email_str:
        return False
    domain = email_str.split("@")[-1].strip().lower()
    if domain in _MX_CACHE:
        return _MX_CACHE[domain]
    if not HAS_DNS or _dns_resolver is None:
        return True
    try:
        answers = _dns_resolver.resolve(domain, 'MX', lifetime=2.0)
        ok = len(answers) > 0
    except Exception:
        ok = False
    if len(_MX_CACHE) > 5000:
        _MX_CACHE.clear()
    _MX_CACHE[domain] = ok
    return ok


# ── Money-Finder Website Opportunity & Tech-Stack Detector (zero extra HTTP) ─
_PIXEL_MARKERS = ("googletagmanager.com", "gtag(", "google-analytics.com", "connect.facebook.net", "fbq(", "tiktok.com/i18n/pixel", "analytics.tiktok.com", "snap.licdn.com")
_BOOKING_MARKERS = ("calendly.com", "acuityscheduling", "doctolib", "zocdoc", "opentable", "booksy", "fresha.com", "setmore", "cal.com", "appointlet", "book now", "book appointment", "online booking", "termin buchen")
_HIRING_MARKERS = ("we are hiring", "we're hiring", "join our team", "open positions", "current openings", "/careers", "/jobs", "karriere", "stellenangebote", "nous recrutons")
_TECH_PATTERNS = (
    ("WordPress", ("wp-content/", "wp-includes/", "wordpress")),
    ("Shopify", ("cdn.shopify.com", "shopify.theme")),
    ("Wix", ("wixstatic.com", "static.parastorage.com")),
    ("Squarespace", ("static1.squarespace.com", "squarespace-cdn")),
    ("Webflow", ("assets.website-files.com", "webflow.js")),
    ("HubSpot", ("js.hs-scripts.com", "hsforms.net")),
    ("Intercom", ("widget.intercom.io",)),
    ("Stripe", ("js.stripe.com",)),
    ("Next.js", ("_next/static/",)),
    ("React", ("data-reactroot", "__react")),
)


def extract_money_signals(html: str, website_url: str) -> Dict[str, Any]:
    """Extracts actionable revenue-gap & growth signals in <1ms from already-fetched HTML."""
    low = (html or "").lower()
    has_html = bool(low and len(low) > 100)
    signals = {
        "crawled": has_html,
        "has_ssl": (website_url or "").lower().startswith("https://"),
        "has_viewport": 'name="viewport"' in low or "name='viewport'" in low,
        "has_pixel": any(m in low for m in _PIXEL_MARKERS),
        "has_schema": "application/ld+json" in low or "schema.org/localbusiness" in low,
        "has_booking": any(m in low for m in _BOOKING_MARKERS),
        "has_form": "<form" in low,
        "is_hiring": any(m in low for m in _HIRING_MARKERS),
    }
    tech_stack = [name for name, markers in _TECH_PATTERNS if any(m in low for m in markers)]
    return {"signals": signals, "tech_stack": tech_stack}


def extract_contacts_from_html_and_text(html_or_text: str, country_code: str = "US") -> Dict[str, Any]:
    """
    Maximum-yield contact extraction using:
    1. BS4 HTML parsing: mailto:, tel:, Cloudflare data-cfemail, WhatsApp, JSON-LD schemas, hCard
    2. Obfuscation de-encoding: [at], (at), [dot], cf., etc.
    3. Regex scanning on deobfuscated plain text
    4. Schema.org Person, Physician, Attorney, and LocalBusiness JSON-LD
    """
    emails: List[str] = []
    phones: List[str] = []
    names: List[str] = []
    addresses: List[str] = []

    if not html_or_text:
        return {"emails": emails, "phones": phones, "names": names, "addresses": addresses}

    # ── HTML-aware parsing ────────────────────────────────────────────────────
    if "<" in html_or_text and ">" in html_or_text:
        try:
            soup = BeautifulSoup(html_or_text, "lxml")

            # 1. Cloudflare data-cfemail anti-scrape decoding
            for tag in soup.find_all(attrs={"data-cfemail": True}):
                cf_hex = str(tag.get("data-cfemail") or "").strip()
                decoded = decode_cloudflare_email(cf_hex)
                norm = normalize_email(decoded)
                if norm and norm not in emails:
                    emails.append(norm)

            # 2. mailto: anchor links
            for a in soup.find_all("a", href=True):
                href = str(a.get("href") or "").strip()
                if href.lower().startswith("mailto:"):
                    em = urllib.parse.unquote(href.split(":", 1)[-1].split("?")[0].strip())
                    norm_em = normalize_email(em)
                    if norm_em and norm_em not in emails:
                        emails.append(norm_em)
                    link_text = a.get_text(strip=True)
                    if link_text and "@" not in link_text and 3 < len(link_text) < 40:
                        if not any(j in link_text.lower() for j in ["email", "contact", "click", "mail", "send"]):
                            if link_text not in names:
                                names.append(link_text)

            # 3. tel:, whatsapp:, and callto: anchor links
            for a in soup.find_all("a", href=True):
                href = str(a.get("href") or "").strip()
                if href.lower().startswith(("tel:", "callto:")):
                    ph = urllib.parse.unquote(href.split(":", 1)[-1].split("?")[0].strip())
                    e164, disp_ph, _ = normalize_phone(ph, country_code)
                    final_ph = disp_ph or e164
                    if final_ph and final_ph not in phones:
                        phones.append(final_ph)
                elif "wa.me/" in href or "api.whatsapp.com/send" in href:
                    match = re.search(r'(?:phone=|wa\.me/|\+)(\d{8,15})', href)
                    if match:
                        e164, disp_ph, _ = normalize_phone(match.group(1), country_code)
                        final_ph = disp_ph or e164
                        if final_ph and final_ph not in phones:
                            phones.append(final_ph)

            # 4. JSON-LD Schema.org (LocalBusiness, Organization, Person, Physician, Attorney)
            for script_tag in soup.find_all("script", type="application/ld+json"):
                try:
                    raw = script_tag.string
                    if not raw:
                        continue
                    ld = json.loads(raw)
                    # Handle both object and array format
                    items = ld if isinstance(ld, list) else [ld]
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        cp = item.get("contactPoint")
                        ld_email = item.get("email") or (cp.get("email", "") if isinstance(cp, dict) else "")
                        ld_tel = item.get("telephone") or item.get("phone") or (cp.get("telephone", "") if isinstance(cp, dict) else "")
                        ld_name = item.get("name") or item.get("legalName") or ""
                        ld_addr_obj = item.get("address")
                        ld_addr = ""
                        if isinstance(ld_addr_obj, dict):
                            ld_addr = ", ".join(filter(None, [
                                ld_addr_obj.get("streetAddress", ""),
                                ld_addr_obj.get("postalCode", ""),
                                ld_addr_obj.get("addressLocality", ""),
                                ld_addr_obj.get("addressRegion", ""),
                                ld_addr_obj.get("addressCountry", ""),
                            ]))
                        elif isinstance(ld_addr_obj, str):
                            ld_addr = ld_addr_obj

                        if ld_email:
                            n = normalize_email(str(ld_email))
                            if n and n not in emails:
                                emails.append(n)
                        if ld_tel:
                            e164, disp_ph, _ = normalize_phone(str(ld_tel), country_code)
                            final_ph = disp_ph or e164
                            if final_ph and final_ph not in phones:
                                phones.append(final_ph)
                        if ld_name and ld_name not in names:
                            names.append(ld_name)
                        if ld_addr and ld_addr not in addresses:
                            addresses.append(ld_addr)
                except Exception:
                    pass

            # 4. hCard microformat
            for vcard in soup.find_all(class_=re.compile(r"vcard|h-card|hcard")):
                email_tag = vcard.find(class_=re.compile(r"email|e-mail"))
                phone_tag = vcard.find(class_=re.compile(r"tel|phone"))
                fn_tag = vcard.find(class_=re.compile(r"fn|name"))
                if email_tag:
                    txt = email_tag.get_text(strip=True)
                    em = normalize_email(txt)
                    if em and em not in emails:
                        emails.append(em)
                if phone_tag:
                    txt = phone_tag.get_text(strip=True)
                    e164, disp_ph, _ = normalize_phone(txt, country_code)
                    final_ph = disp_ph or e164
                    if final_ph and final_ph not in phones:
                        phones.append(final_ph)
                if fn_tag:
                    nm = fn_tag.get_text(strip=True)
                    if nm and nm not in names:
                        names.append(nm)

            # 5. Meta tags (some sites put contact in meta)
            for meta in soup.find_all("meta", {"name": re.compile(r"email|phone|telephone", re.I)}):
                content = str(meta.get("content") or "")
                if "@" in content:
                    em = normalize_email(content)
                    if em and em not in emails:
                        emails.append(em)
                elif content.strip():
                    e164, disp_ph, _ = normalize_phone(content.strip(), country_code)
                    final_ph = disp_ph or e164
                    if final_ph and final_ph not in phones:
                        phones.append(final_ph)

            # 6. Footer / contact section heuristic
            footer = soup.find(["footer", "div"], class_=re.compile(r"footer|contact|impressum|bottom", re.I))
            if footer:
                footer_text = footer.get_text(separator=" ")
                for em in EMAIL_PATTERN.findall(footer_text):
                    n = normalize_email(em)
                    if n and n not in emails:
                        emails.append(n)
                for ph in PHONE_PATTERN.findall(footer_text):
                    cleaned = re.sub(r'\D', '', ph)
                    if 7 <= len(cleaned) <= 15:
                        e164, disp_ph, _ = normalize_phone(ph, country_code)
                        final_ph = disp_ph or e164
                        if final_ph and final_ph not in phones:
                            phones.append(final_ph)

        except Exception:
            pass

    # ── Plain text de-obfuscation + regex (strip script/style/svg/tags first!) ──
    visible_text = html_or_text
    if "<" in html_or_text and ">" in html_or_text:
        try:
            text_soup = BeautifulSoup(html_or_text, "lxml")
            for noisy in text_soup(["script", "style", "svg", "noscript", "template", "head", "path"]):
                noisy.decompose()
            visible_text = text_soup.get_text(separator=" ", strip=True)
        except Exception:
            visible_text = re.sub(r"<[^>]+>", " ", html_or_text)

    clean_text = (visible_text
        .replace(" [at] ", "@").replace(" (at) ", "@").replace("[at]", "@").replace("(at)", "@")
        .replace(" [dot] ", ".").replace(" (dot) ", ".").replace("[dot]", ".").replace("(dot)", ".")
        .replace("&#64;", "@").replace("&amp;", "&")
    )

    for em in EMAIL_PATTERN.findall(clean_text):
        norm = normalize_email(em)
        if norm and norm not in emails:
            emails.append(norm)

    # Only regex-scan visible text for phones if structured tags (tel:/wa.me/JSON-LD) found < 2
    if len(phones) < 2:
        for ph in PHONE_PATTERN.findall(clean_text):
            cleaned_digits = re.sub(r'\D', '', ph)
            if 7 <= len(cleaned_digits) <= 15:
                e164, formatted, _ = normalize_phone(ph, country_code)
                final_ph = formatted or e164
                if final_ph and final_ph not in phones:
                    phones.append(final_ph)
                    if len(phones) >= 5:
                        break

    # ── Social profile handles extraction ────────────────────────────────────
    socials = {"instagram": "", "facebook": "", "linkedin": ""}
    for plat, rx in SOCIAL_RE.items():
        for m in rx.finditer(html_or_text or ""):
            h = m.group(1).lower()
            if h in _SKIP_SOCIAL_HANDLE:
                continue
            if plat == "facebook" and (h.isdigit() or len(h) < 3):
                continue
            socials[plat] = m.group(0).rstrip('"\'/').replace("\\", "")
            break

    return {"emails": emails, "phones": phones, "names": names, "addresses": addresses, "socials": socials}


# Alias for backwards compatibility
extract_contacts_from_text = extract_contacts_from_html_and_text


class TargetedWebsiteCrawler:
    """
    High-yield targeted website crawler using Scrapling + BS4 with strict crawl budgets.
    Crawls homepage + contact/about/imprint subpages, extracting all contact information.
    """
    def __init__(self, max_subpages_per_domain: int = 4):
        self.max_subpages = max_subpages_per_domain
        self._domain_cache: Dict[str, Dict[str, Any]] = {}

    def crawl_and_enrich(self, website_url: str, country_code: str = "US") -> Dict[str, Any]:
        """
        Enriches a lead by crawling its official website. Uses:
        - Scrapling Fetcher (anti-detection) for homepage
        - Concurrent subpage fetches for /contact, /about, /impressum, etc.
        - Jina Reader as final fallback for JS-heavy sites
        Returns extracted emails, phones, company name, address.
        """
        domain = normalize_domain(website_url)
        if not domain:
            return {"emails": [], "phones": [], "names": [], "addresses": [], "company_name": "", "address": ""}

        # Skip social media and large aggregator domains
        if any(skip in domain for skip in SKIP_DOMAINS):
            return {
                "emails": [], "phones": [], "names": [], "addresses": [],
                "company_name": "", "address": "", "crawl_status": "skipped_domain", "dns_has_mx": False,
            }

        cfg = get_country_config(country_code)
        # Use the full URL (including subpath) for initial fetch to properly crawl directory pages
        if website_url.startswith("http"):
            clean_url = website_url
        else:
            clean_url = f"https://{domain}"

        # Cache by full URL path so different pages on same domain are crawled independently
        cache_key = clean_url

        if cache_key in self._domain_cache:
            return self._domain_cache[cache_key]

        all_emails: List[str] = []
        all_phones: List[str] = []
        all_names: List[str] = []
        all_addresses: List[str] = []
        company_name = ""
        found_address = ""
        socials = {"instagram": "", "facebook": "", "linkedin": ""}

        # ── Step 1: Fast static fetch (Obscura) with honest block detection ──────────────
        homepage_html, crawl_status = GLOBAL_OBSCURA.fetch_stealth_with_status(clean_url, timeout=3.5)
        dns_has_mx: Optional[bool] = None
        rendered_by_bb = False
        bb_contact_links: List[str] = []

        if crawl_status == "blocked_by_waf":
            # Respect WAF/challenge blocks cleanly: do not retry the blocked host across subpages
            # or headless renders. Check public DNS MX instead so the lead keeps honest metadata.
            dns_has_mx = verify_email_dns_mx(f"info@{domain}")
            money_info = extract_money_signals("", clean_url)
            money_info["signals"]["blocked_by_waf"] = True
            result = {
                "emails": [],
                "phones": [],
                "names": [],
                "addresses": [],
                "company_name": "",
                "address": "",
                "domain": domain,
                "crawled_pages": 1,
                "socials": socials,
                "signals": money_info["signals"],
                "tech_stack": money_info["tech_stack"],
                "rendered_by_blood_browser": False,
                "crawl_status": "blocked_by_waf",
                "dns_has_mx": dns_has_mx,
            }
            if len(self._domain_cache) > 5000:
                self._domain_cache.clear()
            self._domain_cache[cache_key] = result
            return result

        if not homepage_html:
            # Fallback through Agent-Reach / Jina only (do not double-hit Obscura)
            homepage_html = _get_html(clean_url, timeout=3.5, skip_obscura=True)
            if homepage_html:
                crawl_status = "ok"

        money_info = extract_money_signals(homepage_html, clean_url)
        if homepage_html:
            hc = extract_contacts_from_html_and_text(homepage_html, country_code)
            all_emails.extend(hc["emails"])
            all_phones.extend(hc["phones"])
            all_names.extend(hc.get("names", []))
            all_addresses.extend(hc.get("addresses", []))
            for sk, sv in hc.get("socials", {}).items():
                if sv and not socials.get(sk):
                    socials[sk] = sv

        # ── Step 2: Blood Browser 1-shot JS render for SPAs, thin shells, or missing contacts ─
        if GLOBAL_BLOOD_BROWSER.is_available() and (
            looks_like_spa_or_thin(homepage_html) or (not all_emails and not all_phones)
        ):
            bb_res = GLOBAL_BLOOD_BROWSER.render_for_lead_enrichment(clean_url, timeout_ms=8000)
            if bb_res:
                rendered_by_bb = True
                bb_html = bb_res.get("html") or ""
                bb_md = bb_res.get("markdown") or ""
                raw_data = bb_res.get("data")
                bb_data: Dict[str, Any] = raw_data if isinstance(raw_data, dict) else {}

                # Re-run money signal audit on full JS-rendered HTML when richer than static
                if bb_html and len(bb_html) > len(homepage_html or ""):
                    homepage_html = bb_html
                    money_info = extract_money_signals(bb_html, clean_url)

                # Merge live JS runtime signals (window.fbq, gtag, Calendly, Shopify, Intercom, hiring links)
                raw_rt = bb_data.get("runtime")
                rt: Dict[str, Any] = raw_rt if isinstance(raw_rt, dict) else {}
                raw_sig = money_info.get("signals")
                sig: Dict[str, Any] = raw_sig if isinstance(raw_sig, dict) else {}
                money_info["signals"] = sig
                raw_tech = money_info.get("tech_stack")
                tech: List[str] = raw_tech if isinstance(raw_tech, list) else []
                money_info["tech_stack"] = tech
                if rt.get("fb_pixel"):
                    sig["has_meta_pixel"] = True
                    sig["has_pixel"] = True
                    if "Meta Pixel" not in tech:
                        tech.append("Meta Pixel")
                if rt.get("google_tag"):
                    sig["has_google_tag"] = True
                    sig["has_pixel"] = True
                    if "Google Analytics / Tag" not in tech:
                        tech.append("Google Analytics / Tag")
                if rt.get("shopify") and "Shopify" not in tech:
                    tech.append("Shopify")
                if rt.get("calendly"):
                    sig["has_online_booking"] = True
                    sig["has_booking"] = True
                    if "Calendly" not in tech:
                        tech.append("Calendly")
                if rt.get("hubspot") and "HubSpot" not in tech:
                    tech.append("HubSpot")
                if rt.get("intercom") or rt.get("crisp") or rt.get("tawk"):
                    sig["has_live_chat"] = True
                if rt.get("hotjar") and "Hotjar" not in tech:
                    tech.append("Hotjar")
                if rt.get("has_viewport") is True:
                    sig["has_mobile_viewport"] = True
                    sig["has_viewport"] = True
                if bb_data.get("hiring_links"):
                    sig["is_hiring"] = True

                # Direct mailto/tel links discovered after JS hydration
                for raw_em in (bb_data.get("mailto") or []):
                    nm = normalize_email(raw_em)
                    if nm and nm not in all_emails:
                        all_emails.append(nm)
                for raw_ph in (bb_data.get("tel") or []):
                    e164, fmt, _ = normalize_phone(raw_ph, country_code)
                    fp = fmt or e164
                    if fp and fp not in all_phones:
                        all_phones.append(fp)
                for sk, sv in (bb_data.get("socials") or {}).items():
                    if sv and not socials.get(sk):
                        socials[sk] = sv

                # Dynamically discovered contact/about/team/impressum links for Step 3
                for cl in (bb_data.get("contact_links") or []):
                    if isinstance(cl, str) and cl.startswith("http") and cl not in bb_contact_links:
                        bb_contact_links.append(cl)

                # Extract contacts from rendered HTML + Markdown
                for blob in (bb_html, bb_md):
                    if blob:
                        bc = extract_contacts_from_html_and_text(blob, country_code)
                        all_emails.extend(bc["emails"])
                        all_phones.extend(bc["phones"])
                        all_names.extend(bc.get("names", []))
                        all_addresses.extend(bc.get("addresses", []))
                        for sk, sv in bc.get("socials", {}).items():
                            if sv and not socials.get(sk):
                                socials[sk] = sv

        # ── Step 2b: Markdown fallback ONLY if still empty ────────────────────────────────
        if not all_emails and not all_phones and not rendered_by_bb:
            jina_md = read_url_jina_markdown(clean_url, timeout=4)
            if jina_md:
                jc = extract_contacts_from_html_and_text(jina_md, country_code)
                all_emails.extend(jc["emails"])
                all_phones.extend(jc["phones"])
                for sk, sv in jc.get("socials", {}).items():
                    if sv and not socials.get(sk):
                        socials[sk] = sv

        # ── Step 3: Concurrent subpage crawling (prefers live Blood Browser discovered links) ─
        subpages: List[str] = []
        if not (all_emails and all_phones):
            static_subs = [f"https://{domain}{p}" for p in COUNTRY_SUBPAGES.get(country_code.upper(), DEFAULT_SUBPAGES)]
            sub_urls = list(dict.fromkeys(bb_contact_links + static_subs))[:self.max_subpages]
            subpages = sub_urls

            def fetch_subpage(sub_url: str):
                html = _get_html(sub_url, timeout=2.5)
                if html:
                    return extract_contacts_from_html_and_text(html, country_code)
                return {"emails": [], "phones": [], "names": [], "addresses": []}

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(max(len(sub_urls), 1), 4)) as ex:
                future_map = {ex.submit(fetch_subpage, u): u for u in sub_urls}
                try:
                    for fut in concurrent.futures.as_completed(future_map.keys(), timeout=3.0):
                        try:
                            sub_result = fut.result()
                            if sub_result:
                                all_emails.extend(sub_result["emails"])
                                all_phones.extend(sub_result["phones"])
                                all_names.extend(sub_result.get("names", []))
                                all_addresses.extend(sub_result.get("addresses", []))
                                for sk, sv in sub_result.get("socials", {}).items():
                                    if sv and not socials.get(sk):
                                        socials[sk] = sv
                                if all_emails and all_phones:
                                    break
                        except Exception:
                            pass
                except (concurrent.futures.TimeoutError, TimeoutError):
                    pass

        # ── Dedup and quality filter ─────────────────────────────────────────
        unique_emails = list(dict.fromkeys(all_emails))
        unique_phones = list(dict.fromkeys(all_phones))
        unique_names = list(dict.fromkeys(all_names))
        unique_addresses = list(dict.fromkeys(all_addresses))

        # Filter out obvious non-business emails
        skip_email_prefixes = ("noreply", "no-reply", "donotreply", "privacy@", "unsubscribe")
        unique_emails = [e for e in unique_emails if not any(e.lower().startswith(p) for p in skip_email_prefixes)]

        # Prioritize Gmail and personal inboxes at index 0
        def _email_rank(e: str) -> int:
            e_low = e.lower()
            if "@gmail.com" in e_low:
                return 3
            if any(p in e_low for p in ["@yahoo.", "@outlook.", "@hotmail.", "@icloud.", "@aol.", "@proton.", "@xtra."]):
                return 2
            if not any(e_low.startswith(p) for p in ["info@", "contact@", "admin@", "support@", "sales@", "office@", "help@"]):
                return 1
            return 0

        unique_emails.sort(key=_email_rank, reverse=True)

        company_name = unique_names[0] if unique_names else ""
        found_address = unique_addresses[0] if unique_addresses else ""

        result = {
            "emails": unique_emails,
            "phones": unique_phones,
            "names": unique_names,
            "addresses": unique_addresses,
            "company_name": company_name,
            "address": found_address,
            "domain": domain,
            "crawled_pages": len(subpages) + 1,
            "socials": socials,
            "signals": money_info["signals"],
            "tech_stack": money_info["tech_stack"],
            "rendered_by_blood_browser": rendered_by_bb,
            "crawl_status": "ok" if (homepage_html or rendered_by_bb or all_emails or all_phones) else crawl_status,
            "dns_has_mx": dns_has_mx,
        }

        if len(self._domain_cache) > 5000:
            self._domain_cache.clear()
        self._domain_cache[cache_key] = result
        return result

    def resolve_company_domain(self, company_name: str, city: str = "", country_code: str = "US") -> str:
        """
        Discovers official website domain for a registered legal company entity.
        Enables enrichment for official registry records (SEC EDGAR, Companies House, France Entreprises).
        """
        if not company_name or len(company_name) < 2:
            return ""

        cc_up = (country_code or "GLOBAL").upper()
        is_global = cc_up in ("GLOBAL", "ALL", "")
        cfg = get_country_config(cc_up)
        if is_global:
            q_loc = (city or "").strip()
            search_query = f'"{company_name}" {q_loc} official website'.strip()
            cc_param = ""
        else:
            tld = cfg.get("searchDomains", [".com"])[0]
            q_loc = city if city else cfg.get("name", cc_up)
            search_query = f'"{company_name}" {q_loc} official site:{tld}'
            cc_lower = "gb" if cc_up == "UK" else cc_up.lower()
            cc_param = f"&cc={cc_lower}"

        url = f"https://www.bing.com/search?q={urllib.parse.quote(search_query)}{cc_param}&setlang=en&adlt=strict"
        headers = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

        from .http_client import get_text
        from .normalization import is_valid_lead_domain
        html = get_text(url, headers=headers, timeout=(1.2, 2.5), host_cooldown=60.0)
        if html:
            soup = BeautifulSoup(html, "lxml")
            results = soup.find_all("li", class_="b_algo")
            # Build distinctive company tokens so we reject unrelated dictionary/Q&A sites
            stop_words = {"the", "and", "ltd", "limited", "llc", "inc", "corp", "gmbh", "city", "law", "firm", "solicitor", "solicitors", "lawyer", "lawyers", "dentist", "dental", "accountant", "cpa", "clinic", "group", "services", "london", "berlin", "paris", "new", "york", "austin", "great", "greater", "south", "north", "east", "west"}
            strong_tokens = [t for t in re.findall(r"[a-z0-9]{4,}", company_name.lower()) if t not in stop_words]
            if not strong_tokens:
                return ""
            for res in results[:5]:
                h2 = res.find("h2")
                a_tag = h2.find("a") if h2 else None
                if not a_tag:
                    continue
                raw_url = str(a_tag.get("href") or "")
                if "/ck/a?!" in raw_url and "&u=" in raw_url:
                    try:
                        import base64
                        u_val = raw_url.split("&u=")[1].split("&")[0]
                        b64 = u_val[2:] if u_val.startswith("a1") else u_val
                        b64 += "=" * (-len(b64) % 4)
                        raw_url = base64.b64decode(b64).decode("utf-8", errors="ignore")
                    except Exception:
                        pass
                dom = normalize_domain(raw_url)
                if not dom or not is_valid_lead_domain(dom) or any(skip in dom for skip in SKIP_DOMAINS):
                    continue
                # Verify relevance strictly: domain stem must contain a distinctive company token (>=4 chars)
                dom_stem = dom.split(".")[0].replace("-", "")
                if not any(tok in dom_stem for tok in strong_tokens):
                    continue
                return dom

        return ""
