# -*- coding: utf-8 -*-
"""
Data Normalization & Formatting Engine for LeadFinder AI.
Provides RFC-compliant email normalization, E.164 international phone formatting,
canonical domain extraction, address structuring, and company name cleaning.
"""

import re
import urllib.parse
from typing import Dict, Any, Optional, Tuple

try:
    # pyrefly: ignore[missing-import]
    import phonenumbers
    HAS_PHONENUMBERS = True
except Exception:
    HAS_PHONENUMBERS = False

from .country_intelligence import get_country_config

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')

JUNK_EMAIL_PATTERNS = [
    "duckduckgo.com", "google.com", "bing.com", "microsoft.com", "w3.org", "schema.org",
    "sentry.io", "cloudflare.com", "domain.com", "example.com", "email.com", "zhihu.com", "baidu.com",
    "system.io", "bug-reporting", "error-reporting", "merriam-webster.com", "stackoverflow.com",
    "britannica.com", "wixpress.com", "ingest.sentry", "mailinator.com", "noreply", "no-reply",
    "matka", "satta", "dpboss", "claude.ai",
]

_JUNK_EMAIL_EXTS = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg", ".ico",
    ".css", ".js", ".woff", ".woff2", ".ttf", ".eot", ".mp4", ".mp3", ".pdf", ".zip",
)
_HEX_LOCAL_RE = re.compile(r"^[a-f0-9]{16,}$", re.IGNORECASE)
_IMAGE_AT_RE = re.compile(r"@\d+[xw]\b", re.IGNORECASE)
_PLACEHOLDER_LOCALS = {"empty", "test", "example", "user", "name", "email", "yourname", "placeholder", "null", "none", "undefined"}


GLOBAL_DOMAIN_BLOCKLIST = {
    "google.com", "google.co.in", "google.de", "google.co.uk", "google.fr", "google.ca", "google.com.au",
    "bing.com", "microsoft.com", "yahoo.com", "msn.com", "live.com", "office.com", "skype.com",
    "wikipedia.org", "wikimedia.org", "wiktionary.org", "wikivoyage.org", "zhihu.com", "baidu.com",
    "youtube.com", "facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com", "tiktok.com",
    "pinterest.com", "reddit.com", "quora.com", "amazon.com", "ebay.com", "apple.com", "github.com",
    "tripadvisor.com", "yelp.com", "fictionhorizon.com", "marvelwatchlist.com", "justia.com", "findlaw.com",
    "mybroadband.co.za", "globaltradefairs.com", "cosmotechexpoindia.com", "schema.org", "w3.org", "duckduckgo.com",
    "dafont.com", "iseecars.com", "carclubsusa.com", "automobiledimension.com", "edmunds.com", "kbb.com",
    "cars.com", "autotrader.com", "cargurus.com", "lonelyplanet.com", "wikitravel.org", "visitlisbon.com",
    "matka-fun.io", "sikka999.com", "dpboss.net", "dpboss.in", "claude.ai", "anthropic.com",
    "animesalttv.to", "anime-planet.com", "9anime.tech", "animesalt.pro", "anidb.app", "plex.tv",
    "411.ca", "canada411.ca", "ozbargain.com.au", "ozbargain.au",
    # Dictionaries, Q&A, encyclopedias, aggregators, directories (NOT business official sites)
    "merriam-webster.com", "britannica.com", "dictionary.com", "collinsdictionary.com", "cambridge.org",
    "stackoverflow.com", "stackexchange.com", "wisecleaner.com", "medium.com",
    "gelbeseiten.de", "yell.com", "goudengids.nl", "pagesjaunes.fr", "yellowpages.com",
    "yellowpages.com.au", "yellowpages.ca", "yellow.co.nz", "seccionamarilla.com.mx",
    "ezlocal.com", "hotfrog.com", "cylex.de", "cylex.us", "europages.co.uk", "kompass.com",
    "avvo.com", "martindale.com", "lawyers.com", "superlawyers.com", "jameda.de",
    "doctolib.de", "doctolib.fr", "zocdoc.com", "healthgrades.com", "webmd.com",
    "zoominfo.com", "apollo.io", "rocketreach.co", "dnb.com", "opencorporates.com",
    "clutch.co", "glassdoor.com", "indeed.com", "trustpilot.com",
    # Major finance / forex media & forum portals (NOT individual business lead sites)
    "investing.com", "forexfactory.com", "tradingview.com", "babypips.com",
    "investopedia.com", "fxstreet.com", "dailyfx.com", "myfxbook.com",
    "marketwatch.com", "bloomberg.com", "reuters.com", "cnbc.com", "forbes.com",
    "nerdwallet.com", "bankrate.com", "forex.com",
    # Messaging / translation / cloud login portals (NOT business lead sites)
    "whatsapp.com", "reverso.net", "wordreference.com", "linguee.com",
    "thesaurus.com", "urbandictionary.com", "deepl.com", "cloud.microsoft",
    "microsoftonline.com", "sharepoint.com", "windows.net", "office365.com",
}


def normalize_domain(url_or_domain: str) -> str:
    """
    Extracts clean canonical domain (e.g., 'https://www.example.com/page' -> 'example.com').
    """
    if not url_or_domain:
        return ""
    val = str(url_or_domain).strip().lower()
    if not val.startswith("http://") and not val.startswith("https://"):
        val = "https://" + val
    try:
        parsed = urllib.parse.urlparse(val)
        domain = parsed.netloc or parsed.path.split("/")[0]
        if "@" in domain:
            # Strip URL userinfo or reject bare email addresses accidentally placed in website tags
            if val.startswith("mailto:") or not ("/" in str(url_or_domain).strip() and "http" in str(url_or_domain).lower()):
                return ""
            domain = domain.rsplit("@", 1)[-1]
        if ":" in domain:
            domain = domain.split(":")[0]
        if domain.startswith("www."):
            domain = domain[4:]
        domain = domain.strip()
        if "." not in domain or len(domain) < 4 or any(bad in domain for bad in ["javascript", "mailto", "tel", "void", "localhost"]):
            return ""
        return domain
    except Exception:
        return ""


def is_valid_lead_domain(domain: str) -> bool:
    """
    Validates that domain is not a search engine, social network, or junk wiki/forum.
    """
    if not domain or len(domain) < 3:
        return False
    dom = domain.lower().strip()
    if dom.startswith("www."):
        dom = dom[4:]
    return not any(dom == bad or dom.endswith("." + bad) for bad in GLOBAL_DOMAIN_BLOCKLIST)


def normalize_email(email_str: str) -> str:
    """
    Normalizes email to lowercase, strips trailing punctuation, and strictly rejects
    image filenames (e.g. foo@359w.webp), hex bug-report hashes, placeholders, and junk domains.
    """
    if not email_str:
        return ""
    clean = str(email_str).strip().lower()
    clean = re.sub(r'^[<"\'(\[]+|[>"\'\)\]\.,;]+$', '', clean)

    if len(clean) > 120 or not EMAIL_REGEX.match(clean):
        return ""
    if _IMAGE_AT_RE.search(clean) or clean.endswith(_JUNK_EMAIL_EXTS):
        return ""

    local_part, domain_part = clean.split("@", 1)
    if not local_part or local_part.startswith(".") or local_part.endswith(".") or ".." in local_part:
        return ""
    if local_part in _PLACEHOLDER_LOCALS or _HEX_LOCAL_RE.match(local_part):
        return ""
    if any(local_part.startswith(p) for p in ("noreply", "no-reply", "donotreply", "do-not-reply", "mailer-daemon", "postmaster")):
        return ""
    if any(junk in domain_part for junk in JUNK_EMAIL_PATTERNS):
        return ""
    # Require valid alphabetic TLD of 2..12 chars
    tld = domain_part.rsplit(".", 1)[-1]
    if not (2 <= len(tld) <= 12 and tld.isalpha()):
        return ""
    return clean


def normalize_phone(raw_phone: str, country_code: str = "US") -> Tuple[str, str, str]:
    """
    Normalizes phone number to E.164 standard and regional display format.
    Returns: (normalized_e164, formatted_display, phone_type)
    """
    if not raw_phone:
        return "", "", "unknown"
        
    cfg = get_country_config(country_code)
    prefix = cfg.get("countryCallingCode", "+1")
    c_code = cfg.get("code", "US").upper()
    
    raw = str(raw_phone).strip()
    # Strip letters and unwanted characters except leading +
    cleaned_digits = re.sub(r'[^\d+]', '', raw)
    
    if not cleaned_digits or len(cleaned_digits) < 6:
        return "", "", "invalid"

    # Strict digit-count guard: real phone numbers have 7–13 local digits
    digit_only = re.sub(r'[^\d]', '', cleaned_digits)
    if len(digit_only) < 7 or len(digit_only) > 13:
        return "", "", "invalid"

    # Use phonenumbers library if available (strict validity check rejects SVG/CSS/ID digit junk!)
    if HAS_PHONENUMBERS:
        try:
            # For international +numbers or GLOBAL mode, parse with region=None so all countries work!
            parse_region = None if (raw.startswith("+") or c_code == "GLOBAL") else c_code
            parsed = phonenumbers.parse(raw, parse_region)
            if phonenumbers.is_valid_number(parsed):
                e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
                national = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
                num_type_enum = phonenumbers.number_type(parsed)

                type_map = {
                    phonenumbers.PhoneNumberType.MOBILE: "mobile",
                    phonenumbers.PhoneNumberType.FIXED_LINE: "business_landline",
                    phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "business_phone",
                    phonenumbers.PhoneNumberType.TOLL_FREE: "toll_free",
                    phonenumbers.PhoneNumberType.VOIP: "voip"
                }
                phone_type = type_map.get(num_type_enum, "business_phone")
                if 8 <= len(re.sub(r'[^\d]', '', e164)) <= 14:
                    return e164, national, phone_type
            return "", "", "invalid"
        except Exception:
            return "", "", "invalid"

    # Fallback heuristic normalization
    if cleaned_digits.startswith("+"):
        e164 = cleaned_digits
    elif cleaned_digits.startswith("00"):
        e164 = "+" + cleaned_digits[2:]
    elif cleaned_digits.startswith("0"):
        e164 = prefix + cleaned_digits[1:]
    else:
        e164 = prefix + cleaned_digits

    # Final guard: total e164 digits must be between 8 and 14
    total_digits = re.sub(r'[^\d]', '', e164)
    if len(total_digits) < 8 or len(total_digits) > 14:
        return "", "", "invalid"

    return e164, e164, "business_phone"


# ── Comprehensive Lead Name Quality & Anti-Junk Guards ────────────────────────
_GENERIC_UI_WORDS = {
    "contact us", "about us", "contact", "about", "home", "homepage", "welcome",
    "login", "sign in", "sign up", "member login", "portal login", "download", "download now", "get started",
    "privacy policy", "terms of service", "terms of use", "cookie policy",
    "terms and conditions", "legal notices", "additional terms", "end user license",
    "disclaimer", "site map", "sitemap", "search", "menu", "navigation",
    "404 not found", "access denied", "page not found", "error", "untitled",
    "baidu zhidao", "zhihu", "quora", "tu cibil", "cibil", "credit score",
    "law news", "legal news", "daily news", "the news", "news journal",
    "law and criminal justice", "lawand criminal justice",
    "legal", "law", "lawyer", "lawyers", "doctor", "doctors", "dentist", "dentists",
    "accountant", "accountants", "plumber", "plumbers", "business", "company",
    "restaurante", "restaurant", "cafe", "bakery", "hotel", "clinic", "pharmacy",
    "certified public accountant", "public accountant", "cpa", "tax advisor",
    "zahnarzt", "zahnarztpraxis", "dentiste", "cabinet dentaire", "rechtsanwalt", "solicitor", "avocat"
}

_JUNK_VERBS_AND_TOPICS = re.compile(
    r'\b(pleads guilty|convicted of|arrested|sentenced to|indicted|lawsuit against|'
    r'breaks silence|announces|releases|unveils|reveals|launches|'
    r'court records|records search|docket search|case search|public records|bankruptcy records|vital records|background check|'
    r'election|runoff|midterm|ballot|primary results|poll results|voting results|'
    r'matka|satta|dpboss|kalyan|gambling|casino|lottery|poker|betting|'
    r'wildflower|botany|glechoma|legislation|parliament|parliamentary|'
    r'terms of service|privacy policy|legal notices|terms of use|terms & conditions|'
    r'definition, types|meaning in|types, & facts|'
    r'scsi disk|geratemanager|gerätemanager|device manager|windows 11|windows 10|microsoft support|'
    r'gas mileage|fuel economy|mpg\b|miles per gallon|'
    r'download github|github desktop|install now|click here|'
    r'support pages|support portal|help center|user guide|documentation|'
    r'act \d{4}|statute|ordinance|regulation \d{4}|'
    r'\b(v\.|vs\.|state v|people v|in re)\b)\b',
    re.IGNORECASE
)

_JUNK_HEADINGS_START = re.compile(
    r'^(what is|how to|how do|how does|how can|why is|why do|used 20|new 20|'
    r'best |top \d|\d+ best|\d+ top|\d+ ways|\d+ tips|review of|reviews of|'
    r'vind een|zoek een|hier vind|find a|find the|search for|compare |'
    r'download |classification of|difference between|overview of|introduction to|history of|definition of|'
    r'guide to|all about|list of|types of|everything you need)',
    re.IGNORECASE
)

_NON_LATIN_HEAVY = re.compile(r'[\u4e00-\u9fff\u3040-\u30ff\u0400-\u04ff\u0600-\u06ff]{2,}')

# Standalone single-word geographic names that aren't company/person names
_STANDALONE_GEO = {
    "sacramento", "auckland", "berlin", "amsterdam", "london", "paris", "tokyo",
    "sydney", "melbourne", "wellington", "christchurch", "rotterdam", "utrecht",
    "netherlands", "germany", "new zealand", "mexico", "united kingdom", "united states"
}


def is_valid_lead_name(name_str: str) -> bool:
    """Returns False for blog article titles, question headings, legislation, and non-Latin junk."""
    if not name_str or len(name_str.strip()) < 2:
        return False
    s = name_str.strip()
    s_lower = s.lower()
    
    if s_lower in _GENERIC_UI_WORDS:
        return False
    if s_lower in _STANDALONE_GEO:
        return False
    if _JUNK_HEADINGS_START.search(s):
        return False
    if _JUNK_VERBS_AND_TOPICS.search(s):
        return False
    if _NON_LATIN_HEAVY.search(s):
        return False
    if s.endswith("?") or s.endswith("!"):
        return False
    # If string is longer than 55 chars and has more than 7 words, it's a sentence/article headline
    words = s.split()
    if len(s) > 55 and len(words) > 7:
        return False
        
    # Reject raw street/road names (e.g. 'Attorney Street', 'Attorney Kenneth Feinberg Way', 'Attorney Court')
    street_suffixes = {
        "street", "st", "boulevard", "blvd", "avenue", "ave", "drive", "dr",
        "lane", "ln", "court", "ct", "place", "pl", "road", "rd", "way",
        "terrace", "circle", "cir", "trail", "highway", "hwy", "parkway", "pkwy",
        "straße", "strasse", "str.", "gasse", "weg", "allee", "platz"
    }
    last_word = words[-1].lower().strip(".,") if words else ""
    if last_word in street_suffixes and not any(k in s_lower for k in ["firm", "group", "llc", "inc", "ltd", "corp", "agency", "lawyer", "dr", "doctor", "dentist", "partner", "associates", "practice", "center", "clinic", "office", "services"]):
        return False
    return True


def clean_company_name(name_str: str) -> str:
    """
    Cleans noisy titles, trailing URLs, and legal clutter from business names.
    Returns empty string for blog/article titles (question headings, MPG specs, etc.)
    """
    if not name_str:
        return ""
    name = str(name_str).strip()
    name = re.sub(r'[\r\n\t]+', ' ', name)
    name = re.sub(r'\s{2,}', ' ', name)
    # Remove leading numbering like '1. ', '2) '
    name = re.sub(r'^\d+[\.\)]\s*', '', name)
    # Remove pipe or dash subtitles like 'Acme Corp | Official Website'
    name = re.sub(r'\s+[\|\-\–\—]\s+(?:Official Website|Official Site|Official Page|Official|Home|Contact|Website|Startseite|Willkommen|Home Page).*$', '', name, flags=re.IGNORECASE)
    # Also strip generic trailing dash or pipe
    name = re.sub(r'\s+[\|\-\–\—]\s*$', '', name)
    name = name.strip()
    # Final gate: reject blog titles and non-Latin heavy strings
    if not is_valid_lead_name(name):
        return ""
    return name


def normalize_address(address_str: str, country_name: str = "") -> str:
    """
    Cleans up duplicate country names and trims address strings.
    """
    if not address_str:
        return ""
    addr = str(address_str).strip()
    addr = re.sub(r'\s{2,}', ' ', addr)
    addr = re.sub(r',\s*,', ',', addr)
    return addr.strip(', ')


def extract_person_name_from_email(email_str: str) -> str:
    """
    Extracts human individual name from email handle if personal.
    e.g. 'john.smith@domain.com' -> 'John Smith'
         'andy@drainslayer.co.nz' -> 'Andy'
         'sarah_connor@gmail.com' -> 'Sarah Connor'
         'david-miller@law.co.uk' -> 'David Miller'
    Returns '' for generic mailbox prefixes (info, admin, sales, support, etc.)
    """
    if not email_str or "@" not in email_str:
        return ""
    local_part = email_str.split("@")[0].lower().strip()
    domain_part = email_str.split("@")[-1].lower().strip()

    if not is_valid_lead_domain(domain_part) or any(j in domain_part for j in JUNK_EMAIL_PATTERNS):
        return ""
    
    # Generic prefixes (multi-language)
    generic_prefixes = {
        "info", "support", "admin", "contact", "kontakt", "contacto", "contatti",
        "sales", "office", "service", "services", "billing", "help", "team",
        "inquiries", "inquiry", "media", "press", "reception", "frontdesk",
        "general", "mail", "email", "postmaster", "webmaster", "hello", "hi",
        "bonjour", "accueil", "hola", "algemeen", "praktijk", "praxis", "kanzlei",
        "termine", "termin", "verwaltung", "datenschutz", "impressum", "kundenservice",
        "enquiry", "enquiries", "legal", "feedback", "careers", "jobs",
        "accounts", "accounting", "marketing", "operations", "customercare",
        "booking", "bookings", "reservations", "clients", "membership", "registry", "tribunals",
        "berlin", "london", "paris", "munich", "hamburg", "dahlem", "mitte", "charlottenburg",
        "newyork", "austin", "chicago", "sydney", "melbourne", "auckland", "amsterdam", "toronto",
    }
    if _HEX_LOCAL_RE.match(local_part) or local_part in _PLACEHOLDER_LOCALS:
        return ""
    if local_part in generic_prefixes or any(local_part.startswith(p) for p in ["noreply", "no-reply", "donotreply", "bug-report", "error-report"]):
        return ""
        
    # Split by dot, underscore, or hyphen
    parts = re.split(r'[._\-+]', local_part)
    clean_parts = [re.sub(r'\d+', '', p).strip().capitalize() for p in parts if len(re.sub(r'\d+', '', p).strip()) >= 2]
    
    if 1 <= len(clean_parts) <= 3:
        if not any(p.lower() in generic_prefixes for p in clean_parts):
            return " ".join(clean_parts)
    return ""


def is_individual_person_name(name_str: str) -> bool:
    """
    Detects if a name string represents an individual person vs a corporate/directory entity.
    """
    if not name_str or len(name_str) < 3:
        return False
    name = str(name_str).strip()
    name_lower = name.lower()
    
    # Person prefixes always indicate individual
    person_prefixes = ["dr.", "dr ", "mr.", "mr ", "mrs.", "mrs ", "ms.", "ms ", "prof.", "prof ", "attorney", "judge", "hon."]
    if any(name_lower.startswith(p) for p in person_prefixes):
        return True
        
    # Corporate/directory entity keywords indicate company, not person
    corp_tokens = [
        "inc", "llc", "ltd", "corp", "corporation", "holdings", "group", "gmbh", "b.v.", "pty",
        "services", "service", "solutions", "partners", "associates", "consulting", "enterprises", "agency",
        "company", "co.", "co ", "board", "society", "association", "chambers", "bureau", "department",
        "centre", "center", "clinic", "hospital", "institute", "ministry", "trust", "fund", "council",
        "team", "club", "federation", "network", "directory", "authority", "plumbing", "drainlaying",
        "builders", "electricians", "lawyers", "lawyer", "barristers", "barrister", "solicitors", "solicitor",
        "contractors", "dentists", "dentist", "properties", "realty", "real estate", "management", "logistics",
        "advisors", "insurance", "capital", "investments", "media", "technologies", "studios", "productions",
        "law", "firm", "legal", "practice", "office", "offices", "attorneys", "recovery", "app", "care", "health",
        "dental", "medical", "auto", "motors", "direct", "express", "global", "national"
    ]
    if any(re.search(r'\b' + re.escape(t) + r'\b', name_lower) for t in corp_tokens):
        return False
        
    # 2 or 3 word capitalized name like 'John Smith' or 'Mary Jane Watson'
    words = [w for w in name.split() if w.isalpha()]
    if 2 <= len(words) <= 3 and all(w[0].isupper() for w in words):
        return True
        
    return False

