# -*- coding: utf-8 -*-
"""
Open-Source Work Email Finder for LeadFinder AI.
Takes First Name + Last Name + Company/Domain (or a pasted LinkedIn profile URL slug
plus company domain) and runs a 5-layer public pipeline — ZERO LinkedIn scraping:
  1. Public web footprint (crawls company /team, /about, /contact pages)
  2. Corporate email pattern detection (infers format from other real @domain emails)
  3. Ranked B2B permutation generator
  4. DNS MX lookup + Catch-All detection + optional SMTP RCPT TO probe (never sends DATA)
  5. Honest confidence labeling (Published / SMTP Verified / Pattern Match / Catch-All / Best Guess)
"""

import re
import time
import uuid
import socket
import smtplib
import unicodedata
import urllib.parse
import concurrent.futures
from typing import Dict, List, Any, Optional, Tuple

try:
    import dns.resolver  # type: ignore
    HAS_DNSPYTHON = True
except Exception:
    HAS_DNSPYTHON = False

from .normalization import normalize_domain, normalize_email, is_valid_lead_domain
from .website_crawler import TargetedWebsiteCrawler

# Generic role-based inbox prefixes to ignore during pattern inference
_ROLE_PREFIXES = frozenset({
    "info", "hello", "hi", "hey", "contact", "kontakt", "mail", "email", "office",
    "support", "help", "helpdesk", "sales", "marketing", "team", "admin", "administrator",
    "billing", "accounts", "accounting", "finance", "invoice", "invoices", "hr", "jobs",
    "careers", "recruiting", "talent", "press", "media", "pr", "news", "legal", "privacy",
    "security", "abuse", "postmaster", "webmaster", "noreply", "no-reply", "donotreply",
    "booking", "bookings", "reservations", "service", "services", "customerservice",
    "enquiries", "enquiry", "inquiries", "inquiry", "general", "reception", "frontdesk",
    "orders", "order", "shop", "store", "feedback", "partners", "partnerships", "investors",
    "ir", "compliance", "ops", "operations", "it", "dev", "engineering", "founder", "ceo",
    "praxis", "termine", "anmeldung", "empfang", "verwaltung", "buchhaltung", "beratung",
    "bonjour", "accueil", "hola", "atencion", "ventas", "soporte",
})

# Common trailing credentials / noise tokens on LinkedIn URL slugs
_SLUG_NOISE_SUFFIXES = frozenset({
    "phd", "mba", "msc", "bsc", "cfa", "cpa", "md", "esq", "pmp", "llm", "dds", "dmd",
    "cism", "cissp", "acca", "fca", "frcs", "pe", "ra", "rn", "jr", "sr", "ii", "iii", "iv",
})

_MX_CACHE: Dict[str, Tuple[float, List[str], str]] = {}
_MX_CACHE_TTL = 3600.0
_CRAWLER = TargetedWebsiteCrawler(max_subpages_per_domain=4)

_PORT25_BLOCKED_UNTIL: float = 0.0
_PORT25_COOLDOWN_SEC: float = 180.0


def _ascii_token(raw: str) -> str:
    """Normalize a name token to lowercase ASCII letters only (e.g. 'José' -> 'jose')."""
    if not raw:
        return ""
    nfkd = unicodedata.normalize("NFKD", str(raw))
    ascii_str = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", ascii_str.lower())


def parse_linkedin_slug(linkedin_url: str) -> Tuple[str, str]:
    """
    Parse first and last name from a pasted public LinkedIn profile URL slug
    without contacting LinkedIn (e.g. 'https://linkedin.com/in/john-smith-4b2a19/' -> ('John', 'Smith')).
    """
    if not linkedin_url:
        return "", ""
    val = str(linkedin_url).strip()
    if "linkedin.com/in/" in val.lower():
        slug = re.split(r"linkedin\.com/in/", val, flags=re.IGNORECASE)[-1]
        slug = slug.split("?")[0].split("#")[0].strip("/")
        slug = urllib.parse.unquote(slug)
    else:
        slug = val.strip("/")

    parts = [p for p in re.split(r"[-_\s.]+", slug) if p]
    # Strip trailing LinkedIn random hash/numeric IDs (e.g. '4b2a1990', '123456') and credential suffixes
    cleaned: List[str] = []
    for i, p in enumerate(parts):
        pl = p.lower()
        if i >= 2 and (re.search(r"\d", pl) or (len(pl) >= 6 and re.match(r"^[a-f0-9]+$", pl))):
            continue
        if i >= 2 and pl in _SLUG_NOISE_SUFFIXES:
            continue
        tok = _ascii_token(p)
        if tok and len(tok) >= 1:
            cleaned.append(tok)

    if not cleaned:
        return "", ""
    if len(cleaned) == 1:
        return cleaned[0].capitalize(), ""
    return cleaned[0].capitalize(), cleaned[-1].capitalize()


def _format_by_pattern(pattern: str, first: str, last: str, domain: str) -> str:
    f, l = _ascii_token(first), _ascii_token(last)
    if not f or not domain:
        return ""
    if not l:
        return f"{f}@{domain}"
    templates = {
        "first.last": f"{f}.{l}",
        "first_last": f"{f}_{l}",
        "first-last": f"{f}-{l}",
        "firstlast": f"{f}{l}",
        "flast": f"{f[0]}{l}",
        "f.last": f"{f[0]}.{l}",
        "firstl": f"{f}{l[0]}",
        "first.l": f"{f}.{l[0]}",
        "first": f"{f}",
        "last": f"{l}",
        "last.first": f"{l}.{f}",
        "l.first": f"{l[0]}.{f}",
    }
    local = templates.get(pattern, "")
    return f"{local}@{domain}" if local else ""


def detect_email_pattern(observed_emails: List[str], domain: str) -> str:
    """
    Infer the corporate email format from real non-generic @domain emails.
    Example: ['sarah.jones@acme.com', 'mike.lee@acme.com'] -> 'first.last'.
    """
    dom = normalize_domain(domain)
    if not dom or not observed_emails:
        return ""

    votes: Dict[str, int] = {}
    for raw in observed_emails:
        em = normalize_email(raw)
        if not em or "@" not in em:
            continue
        local, em_dom = em.split("@", 1)
        if em_dom != dom or local in _ROLE_PREFIXES:
            continue
        if any(ch.isdigit() for ch in local):
            continue

        if re.match(r"^[a-z]{2,20}\.[a-z]{2,20}$", local):
            pat = "first.last"
        elif re.match(r"^[a-z]\.[a-z]{2,20}$", local):
            pat = "f.last"
        elif re.match(r"^[a-z]{2,20}\.[a-z]$", local):
            pat = "first.l"
        elif re.match(r"^[a-z]{2,20}_[a-z]{2,20}$", local):
            pat = "first_last"
        elif re.match(r"^[a-z]{2,20}-[a-z]{2,20}$", local):
            pat = "first-last"
        elif re.match(r"^[a-z]{3,14}$", local):
            pat = "first"
        else:
            continue
        votes[pat] = votes.get(pat, 0) + 1

    if not votes:
        return ""
    return max(votes.items(), key=lambda kv: kv[1])[0]


def generate_permutations(first: str, last: str, domain: str, preferred_pattern: str = "") -> List[Tuple[str, str]]:
    """Return ranked list of (email, pattern_name) candidates, deduplicated."""
    dom = normalize_domain(domain)
    f = _ascii_token(first)
    last_parts = [_ascii_token(p) for p in re.split(r"[\s\-]+", (last or "").strip()) if _ascii_token(p)]
    l_joined = "".join(last_parts)
    if not f or not dom:
        return []

    is_multi_or_long_last = len(last_parts) > 1 or len(l_joined) >= 12
    # For multi-word / long last names (e.g. "Singh Dhakarey"), founders commonly use first@ or first.primary@
    base_order = (
        ["first", "first.last", "flast", "f.last", "firstlast", "first_last", "firstl", "last.first", "last"]
        if is_multi_or_long_last
        else ["first.last", "first", "flast", "f.last", "firstlast", "first_last", "first-last", "firstl", "last.first", "last"]
    )
    if preferred_pattern and preferred_pattern in base_order:
        order = [preferred_pattern] + [p for p in base_order if p != preferred_pattern]
    elif preferred_pattern:
        order = [preferred_pattern] + base_order
    else:
        order = base_order

    out: List[Tuple[str, str]] = []
    seen = set()

    def _add(cand: str, pat: str):
        if cand and cand not in seen:
            seen.add(cand)
            out.append((cand, pat))

    if not last_parts:
        _add(f"{f}@{dom}", "first")
        return out

    # Emit primary patterns using first surname token + full joined surname
    l_variants = [last_parts[0], last_parts[-1], l_joined] if len(last_parts) > 1 else [l_joined]
    for pat in order:
        if pat == "first":
            _add(f"{f}@{dom}", "first")
        else:
            for lv in l_variants:
                _add(_format_by_pattern(pat, f, lv, dom), pat)
    return out


def identify_mail_provider(mx_hosts: List[str]) -> str:
    joined = " ".join(mx_hosts).lower()
    if not joined:
        return "None"
    if "google.com" in joined or "googlemail.com" in joined or "aspmx.l.google" in joined:
        return "Google Workspace"
    if "outlook.com" in joined or "protection.outlook" in joined:
        return "Microsoft 365"
    if "hostinger.com" in joined:
        return "Hostinger"
    if "protonmail" in joined or "proton.ch" in joined:
        return "Proton Mail"
    if "zoho." in joined:
        return "Zoho Mail"
    if "messagingengine.com" in joined or "fastmail" in joined:
        return "Fastmail"
    if "mimecast" in joined:
        return "Mimecast"
    if "barracuda" in joined:
        return "Barracuda"
    if "pphosted.com" in joined or "proofpoint" in joined:
        return "Proofpoint"
    if "secureserver.net" in joined:
        return "GoDaddy"
    if "yahoodns" in joined:
        return "Yahoo Mail"
    return "Custom / Self-Hosted"


def lookup_mx_records(domain: str) -> Tuple[List[str], str]:
    """Return sorted MX hostnames and identified mail provider for a domain (cached)."""
    dom = normalize_domain(domain)
    if not dom:
        return [], "None"

    now = time.time()
    cached = _MX_CACHE.get(dom)
    if cached and (now - cached[0]) < _MX_CACHE_TTL:
        return cached[1], cached[2]

    hosts: List[str] = []
    if HAS_DNSPYTHON:
        try:
            resolver = dns.resolver.Resolver()
            resolver.lifetime = 3.0
            resolver.timeout = 2.0
            answers = resolver.resolve(dom, "MX")
            sorted_mx = sorted(answers, key=lambda r: int(r.preference))
            hosts = [str(r.exchange).rstrip(".").lower() for r in sorted_mx if str(r.exchange).strip(".")]
        except Exception:
            hosts = []
    else:
        try:
            socket.getaddrinfo(dom, 25)
            hosts = [dom]
        except Exception:
            hosts = []

    provider = identify_mail_provider(hosts)
    _MX_CACHE[dom] = (now, hosts, provider)
    return hosts, provider


def _smtp_rcpt_probe(
    mx_host: str,
    domain: str,
    candidates: List[str],
    timeout: float = 2.5,
) -> Dict[str, Any]:
    """
    Connect to MX host on TCP port 25 and check catch-all + RCPT TO status WITHOUT sending DATA.
    Returns dict: {'reachable': bool, 'catch_all': Optional[bool], 'results': {email: code}, 'note': str}
    """
    global _PORT25_BLOCKED_UNTIL
    now = time.time()
    if now < _PORT25_BLOCKED_UNTIL:
        return {
            "reachable": False,
            "catch_all": None,
            "results": {},
            "note": "Outbound port 25 is blocked/unreachable on this network (normal on home Wi-Fi & default cloud VMs). Using Public Crawl + Pattern + DNS MX.",
        }

    try:
        server = smtplib.SMTP(timeout=timeout)
        server.connect(mx_host, 25)
        server.ehlo("leadfinder.local")
        code_from, _ = server.mail("verify@leadfinder.local")
        if code_from not in (250, 251):
            server.quit()
            return {"reachable": True, "catch_all": None, "results": {}, "note": f"MX rejected MAIL FROM ({code_from})"}

        # 1. Catch-all probe with guaranteed nonexistent address
        fake_addr = f"lf-check-{uuid.uuid4().hex[:10]}@{domain}"
        fake_code, fake_msg = server.rcpt(fake_addr)
        fake_msg_str = fake_msg.decode("utf-8", errors="ignore") if isinstance(fake_msg, (bytes, bytearray)) else str(fake_msg or "")
        fake_low = fake_msg_str.lower()
        if any(k in fake_low for k in ("spamhaus", "blacklist", "blocklist", "blocked", "rbl", "dnsbl", "pbl", "barracuda")):
            try:
                server.quit()
            except Exception:
                pass
            return {
                "reachable": True,
                "catch_all": None,
                "blocked_by_rbl": True,
                "results": {},
                "note": "Mail server reachable, but it rejected this network's IP (Spamhaus/ISP blocklist — normal on residential Wi-Fi). Run from a clean VPS IP for direct SMTP verification.",
            }
        if fake_code in (250, 251):
            try:
                server.quit()
            except Exception:
                pass
            return {
                "reachable": True,
                "catch_all": True,
                "blocked_by_rbl": False,
                "results": {},
                "note": "Domain is catch-all (accepts any address); SMTP cannot confirm individual mailboxes.",
            }

        # 2. Probe ranked candidates
        results: Dict[str, int] = {}
        for addr in candidates[:6]:
            try:
                code, _ = server.rcpt(addr)
                results[addr] = int(code)
                if code in (250, 251):
                    break  # Stop at first confirmed mailbox
            except smtplib.SMTPException:
                results[addr] = 0

        try:
            server.quit()
        except Exception:
            pass
        return {
            "reachable": True,
            "catch_all": False,
            "blocked_by_rbl": False,
            "results": results,
            "note": "Direct SMTP RCPT TO verification completed (no email sent).",
        }
    except (socket.timeout, TimeoutError, ConnectionRefusedError, OSError, smtplib.SMTPServerDisconnected) as exc:
        _PORT25_BLOCKED_UNTIL = time.time() + _PORT25_COOLDOWN_SEC
        return {
            "reachable": False,
            "catch_all": None,
            "blocked_by_rbl": False,
            "results": {},
            "note": f"Port 25 unreachable ({type(exc).__name__}). Normal on home ISPs / cloud VMs; fell back to Public Crawl + Pattern + MX.",
        }
    except Exception as exc:
        return {"reachable": False, "catch_all": None, "blocked_by_rbl": False, "results": {}, "note": f"SMTP probe skipped: {exc}"}


def _matches_person(email: str, first: str, last: str) -> bool:
    f, l = _ascii_token(first), _ascii_token(last)
    if not email or "@" not in email or not f:
        return False
    local = re.sub(r"[^a-z]", "", email.split("@", 1)[0].lower())
    if not local or email.split("@", 1)[0].lower() in _ROLE_PREFIXES:
        return False
    if l:
        return (f in local and l in local) or (local == f"{f[0]}{l}") or (local == f"{f}{l[0]}")
    return local == f


def find_work_email(
    first_name: str = "",
    last_name: str = "",
    domain: str = "",
    company: str = "",
    linkedin_url: str = "",
    smtp_probe: bool = True,
    crawl_public: bool = True,
) -> Dict[str, Any]:
    """
    Run the 5-layer open-source work email discovery pipeline for a single person.
    Never scrapes LinkedIn. Never invents 'verified' labels.
    """
    t0 = time.time()

    fn = (first_name or "").strip()
    ln = (last_name or "").strip()
    if (not fn or not ln) and linkedin_url:
        p_fn, p_ln = parse_linkedin_slug(linkedin_url)
        fn = fn or p_fn
        ln = ln or p_ln

    dom = normalize_domain(domain)
    resolved_from_company = False
    if not dom and company:
        resolved = _CRAWLER.resolve_company_domain(company.strip(), "", "GLOBAL")
        if resolved:
            dom = normalize_domain(resolved)
            resolved_from_company = True

    full_name = " ".join(p for p in (fn, ln) if p).strip()
    if not fn or not dom:
        return {
            "success": False,
            "error": "Provide First Name (or LinkedIn URL) and a valid company Domain.",
            "name": full_name,
            "domain": dom,
            "email": "",
            "status": "Invalid Input",
            "confidence": 0,
            "candidates": [],
            "observed_emails": [],
            "mx_records": [],
            "mail_provider": "None",
            "detected_pattern": "",
            "smtp_checked": False,
            "smtp_note": "",
            "latency_ms": round((time.time() - t0) * 1000, 1),
        }

    if not is_valid_lead_domain(dom):
        return {
            "success": False,
            "error": f"'{dom}' is a blocked directory, social, or non-company domain.",
            "name": full_name,
            "domain": dom,
            "email": "",
            "status": "Invalid Domain",
            "confidence": 0,
            "candidates": [],
            "observed_emails": [],
            "mx_records": [],
            "mail_provider": "None",
            "detected_pattern": "",
            "smtp_checked": False,
            "smtp_note": "",
            "latency_ms": round((time.time() - t0) * 1000, 1),
        }

    # Layer 4a: DNS MX check (fast, cached)
    mx_hosts, mail_provider = lookup_mx_records(dom)
    if not mx_hosts:
        return {
            "success": True,
            "name": full_name,
            "first_name": fn,
            "last_name": ln,
            "company": company or "",
            "domain": dom,
            "linkedin_url": linkedin_url or "",
            "resolved_from_company": resolved_from_company,
            "email": "",
            "status": "No MX / Invalid Domain",
            "confidence": 0,
            "candidates": [],
            "observed_emails": [],
            "mx_records": [],
            "mail_provider": "None",
            "detected_pattern": "",
            "smtp_checked": False,
            "smtp_note": "No DNS MX records found for this domain — it cannot receive email.",
            "latency_ms": round((time.time() - t0) * 1000, 1),
        }

    # Layer 1: Public footprint crawl on company website (team/about/contact)
    observed_emails: List[str] = []
    if crawl_public:
        try:
            enrichment = _CRAWLER.crawl_and_enrich(f"https://{dom}", "GLOBAL")
            for raw_em in (enrichment.get("emails") or []):
                clean_em = normalize_email(raw_em)
                if clean_em and clean_em.endswith(f"@{dom}") and clean_em not in observed_emails:
                    observed_emails.append(clean_em)
        except Exception:
            pass

    has_spf, has_dmarc = lookup_dns_auth(dom)

    # Exact published match wins immediately
    for obs in observed_emails:
        if _matches_person(obs, fn, ln):
            return {
                "success": True,
                "name": full_name,
                "first_name": fn,
                "last_name": ln,
                "company": company or "",
                "domain": dom,
                "linkedin_url": linkedin_url or "",
                "resolved_from_company": resolved_from_company,
                "email": obs,
                "status": "Published",
                "confidence": 99,
                "candidates": [{"email": obs, "pattern": "published", "status": "Published", "smtp_code": None}],
                "observed_emails": observed_emails,
                "mx_records": mx_hosts[:3],
                "mail_provider": mail_provider,
                "has_spf": has_spf,
                "has_dmarc": has_dmarc,
                "validation": {
                    "valid_syntax": True,
                    "is_valid": True,
                    "verdict": "Deliverable (Published)",
                    "score": min(100, 85 + (10 if has_spf else 0) + (5 if has_dmarc else 0)),
                    "has_spf": has_spf,
                    "has_dmarc": has_dmarc,
                    "mx_valid": True,
                },
                "detected_pattern": detect_email_pattern(observed_emails, dom),
                "smtp_checked": False,
                "smtp_note": "Found directly published on the company's public website.",
                "latency_ms": round((time.time() - t0) * 1000, 1),
            }

    # Layer 2 & 3: Pattern detection + ranked B2B permutations
    detected_pattern = detect_email_pattern(observed_emails, dom)
    ranked_perms = generate_permutations(fn, ln, dom, preferred_pattern=detected_pattern)
    candidate_emails = [e for e, _ in ranked_perms]

    # Layer 4b: Optional SMTP RCPT TO verification (never sends DATA)
    smtp_checked = False
    smtp_note = "SMTP probe disabled — using Public Crawl + Pattern + DNS MX."
    catch_all: Optional[bool] = None
    smtp_results: Dict[str, int] = {}

    if smtp_probe and mx_hosts and candidate_emails:
        probe = _smtp_rcpt_probe(mx_hosts[0], dom, candidate_emails, timeout=2.5)
        smtp_checked = bool(probe["reachable"])
        catch_all = probe["catch_all"]
        smtp_results = probe["results"]
        smtp_note = probe["note"]

    # Layer 5: Honest status & confidence labeling
    best_email = ""
    status = "Not Found"
    confidence = 0
    candidate_rows: List[Dict[str, Any]] = []

    if smtp_checked and catch_all is False:
        for addr, pat in ranked_perms:
            code = smtp_results.get(addr)
            if code in (250, 251):
                c_status = "SMTP Verified"
                if not best_email:
                    best_email, status, confidence = addr, "SMTP Verified", 92
            elif code in (550, 551, 553):
                # Never show confirmed invalid (550) emails to the user
                continue
            elif code in (421, 450, 451, 452):
                c_status = "Greylisted"
            else:
                c_status = "Not Probed"
            candidate_rows.append({"email": addr, "pattern": pat, "status": c_status, "smtp_code": code})

        if not best_email:
            # Check if all probed were rejected vs greylisted
            probed_codes = [c for c in smtp_results.values() if c]
            if probed_codes and all(c in (550, 551, 553) for c in probed_codes):
                status = "Not Found (Rejected)"
                confidence = 0
            elif ranked_perms:
                best_email = ranked_perms[0][0]
                status = "Pattern Match (MX Valid)" if detected_pattern else "Best Guess (Greylisted)"
                confidence = 65 if detected_pattern else 35
    else:
        if ranked_perms:
            best_email = ranked_perms[0][0]
            best_pat = ranked_perms[0][1]
            if catch_all is True:
                if detected_pattern:
                    status, confidence = "Pattern Match (Catch-All)", 70
                else:
                    status, confidence = "Best Guess (Catch-All)", 40
            else:
                if detected_pattern:
                    status, confidence = "Pattern Match (MX Valid)", 75
                else:
                    status, confidence = "Best Guess (MX Valid)", 45
            candidate_rows.append({"email": best_email, "pattern": best_pat, "status": status, "smtp_code": None})

    # Auto-validate the selected best email (Syntax, Disposable, MX, SPF, DMARC, SMTP)
    validation_obj: Dict[str, Any] = {}
    if best_email:
        val_res = validate_email(best_email, smtp_probe=False)
        if not is_valid_email_result(val_res):
            best_email = ""
            candidate_rows = []
            status = "Not Found"
            confidence = 0
        else:
            auth_bonus = (10 if has_spf else 0) + (5 if has_dmarc else 0)
            if status == "SMTP Verified":
                v_verdict, v_score = "Deliverable (SMTP Verified)", min(100, 85 + auth_bonus)
            elif catch_all is True:
                v_verdict, v_score = "Risky (Catch-All Domain)", 55 + auth_bonus
            else:
                v_verdict, v_score = "MX Valid (SPF+DMARC)" if (has_spf and has_dmarc) else "MX Valid", 60 + auth_bonus
            validation_obj = {
                "valid_syntax": True,
                "is_valid": True,
                "verdict": v_verdict,
                "score": v_score,
                "has_spf": has_spf,
                "has_dmarc": has_dmarc,
                "mx_valid": True,
            }

    return {
        "success": True,
        "name": full_name,
        "first_name": fn,
        "last_name": ln,
        "company": company or "",
        "domain": dom,
        "linkedin_url": linkedin_url or "",
        "resolved_from_company": resolved_from_company,
        "email": best_email,
        "status": status,
        "confidence": confidence,
        "candidates": [c for c in candidate_rows if c.get("email") == best_email][:1],
        "observed_emails": observed_emails[:10],
        "mx_records": mx_hosts[:3],
        "mail_provider": mail_provider,
        "has_spf": has_spf,
        "has_dmarc": has_dmarc,
        "validation": validation_obj,
        "detected_pattern": detected_pattern,
        "smtp_checked": smtp_checked,
        "smtp_note": smtp_note,
        "latency_ms": round((time.time() - t0) * 1000, 1),
    }


def find_emails_bulk(
    rows: List[Dict[str, Any]],
    smtp_probe: bool = True,
    crawl_public: bool = True,
    max_workers: int = 5,
) -> List[Dict[str, Any]]:
    """Run work email discovery concurrently across up to 50 input rows."""
    limited = rows[:50]
    if not limited:
        return []

    def _run_one(item: Dict[str, Any]) -> Dict[str, Any]:
        return find_work_email(
            first_name=str(item.get("first_name", "")),
            last_name=str(item.get("last_name", "")),
            domain=str(item.get("domain", "")),
            company=str(item.get("company", "")),
            linkedin_url=str(item.get("linkedin_url", "")),
            smtp_probe=smtp_probe,
            crawl_public=crawl_public,
        )

    workers = min(len(limited), max_workers)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(_run_one, limited))


_DISPOSABLE_DOMAINS = frozenset({
    "mailinator.com", "guerrillamail.com", "guerrillamailblock.com", "tempmail.com",
    "temp-mail.org", "10minutemail.com", "yopmail.com", "trashmail.com", "sharklasers.com",
    "getnada.com", "dispostable.com", "maildrop.cc", "throwawaymail.com", "fakeinbox.com",
})
_DNS_AUTH_CACHE: Dict[str, Tuple[float, bool, bool]] = {}


def lookup_dns_auth(domain: str) -> Tuple[bool, bool]:
    """Check whether domain publishes SPF (v=spf1) and DMARC (v=DMARC1) TXT records."""
    dom = normalize_domain(domain)
    if not dom or not HAS_DNSPYTHON:
        return False, False
    now = time.time()
    cached = _DNS_AUTH_CACHE.get(dom)
    if cached and (now - cached[0]) < _MX_CACHE_TTL:
        return cached[1], cached[2]

    has_spf = False
    has_dmarc = False
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 2.5
    resolver.timeout = 1.5
    try:
        for r in resolver.resolve(dom, "TXT"):
            txt = "".join(p.decode("utf-8", errors="ignore") if isinstance(p, bytes) else str(p) for p in getattr(r, "strings", [r.to_text()]))
            if "v=spf1" in txt.lower():
                has_spf = True
                break
    except Exception:
        pass
    try:
        for r in resolver.resolve(f"_dmarc.{dom}", "TXT"):
            txt = "".join(p.decode("utf-8", errors="ignore") if isinstance(p, bytes) else str(p) for p in getattr(r, "strings", [r.to_text()]))
            if "v=dmarc1" in txt.lower():
                has_dmarc = True
                break
    except Exception:
        pass

    _DNS_AUTH_CACHE[dom] = (now, has_spf, has_dmarc)
    return has_spf, has_dmarc


def validate_email(email: str, smtp_probe: bool = True) -> Dict[str, Any]:
    """
    Validate a single email address across Syntax, Disposable check, DNS MX, SPF/DMARC,
    and optional SMTP RCPT TO (with Catch-All and Spamhaus/RBL detection).
    """
    t0 = time.time()
    raw = (email or "").strip().lower()
    if "@" in raw and re.match(r"^[a-z0-9_.+-]+@[a-z0-9-]+\.[a-z0-9-.]+$", raw):
        raw_local, raw_dom = raw.split("@", 1)
        if raw_dom in _DISPOSABLE_DOMAINS or any(raw_dom.endswith("." + d) for d in _DISPOSABLE_DOMAINS):
            return {
                "success": True,
                "email": raw,
                "valid_syntax": True,
                "verdict": "Disposable Email",
                "score": 10,
                "domain": raw_dom,
                "mail_provider": "Disposable",
                "mx_records": [],
                "has_spf": False,
                "has_dmarc": False,
                "is_disposable": True,
                "is_role_based": raw_local in _ROLE_PREFIXES,
                "catch_all": None,
                "smtp_checked": False,
                "note": "Throwaway/disposable inbox domain.",
                "latency_ms": round((time.time() - t0) * 1000, 1),
            }

    norm = normalize_email(raw)
    if not norm or "@" not in norm:
        return {
            "success": True,
            "email": raw,
            "valid_syntax": False,
            "verdict": "Invalid Syntax",
            "score": 0,
            "domain": "",
            "mail_provider": "None",
            "mx_records": [],
            "has_spf": False,
            "has_dmarc": False,
            "is_disposable": False,
            "is_role_based": False,
            "catch_all": None,
            "smtp_checked": False,
            "note": "Email failed RFC syntax or junk-pattern validation.",
            "latency_ms": round((time.time() - t0) * 1000, 1),
        }

    local, dom = norm.split("@", 1)
    is_disposable = dom in _DISPOSABLE_DOMAINS or any(dom.endswith("." + d) for d in _DISPOSABLE_DOMAINS)
    is_role = local in _ROLE_PREFIXES

    if is_disposable:
        return {
            "success": True,
            "email": norm,
            "valid_syntax": True,
            "verdict": "Disposable Email",
            "score": 10,
            "domain": dom,
            "mail_provider": "Disposable",
            "mx_records": [],
            "has_spf": False,
            "has_dmarc": False,
            "is_disposable": True,
            "is_role_based": is_role,
            "catch_all": None,
            "smtp_checked": False,
            "note": "Throwaway/disposable inbox domain.",
            "latency_ms": round((time.time() - t0) * 1000, 1),
        }

    mx_hosts, provider = lookup_mx_records(dom)
    if not mx_hosts:
        return {
            "success": True,
            "email": norm,
            "valid_syntax": True,
            "verdict": "No MX Records",
            "score": 0,
            "domain": dom,
            "mail_provider": "None",
            "mx_records": [],
            "has_spf": False,
            "has_dmarc": False,
            "is_disposable": False,
            "is_role_based": is_role,
            "catch_all": None,
            "smtp_checked": False,
            "note": "Domain has no DNS MX records and cannot receive email.",
            "latency_ms": round((time.time() - t0) * 1000, 1),
        }

    has_spf, has_dmarc = lookup_dns_auth(dom)
    auth_bonus = (10 if has_spf else 0) + (5 if has_dmarc else 0)

    smtp_checked = False
    catch_all: Optional[bool] = None
    note = "Syntax, MX, and DNS auth verified (SMTP probe disabled)."
    verdict = "MX Valid (Unprobed)"
    score = 60 + auth_bonus

    if smtp_probe:
        probe = _smtp_rcpt_probe(mx_hosts[0], dom, [norm], timeout=3.0)
        smtp_checked = bool(probe.get("reachable"))
        catch_all = probe.get("catch_all")
        note = probe.get("note", "")
        if probe.get("blocked_by_rbl"):
            verdict = "MX Valid (SMTP IP Blocked)"
            score = 60 + auth_bonus
        elif smtp_checked and catch_all is True:
            verdict = "Risky (Catch-All Domain)"
            score = 55 + auth_bonus
        elif smtp_checked and catch_all is False:
            code = (probe.get("results") or {}).get(norm, 0)
            if code in (250, 251):
                verdict = "Deliverable (SMTP Verified)"
                score = min(100, 85 + auth_bonus)
            elif code in (550, 551, 553):
                verdict = "Undeliverable (Mailbox Rejected)"
                score = 5
            elif code in (421, 450, 451, 452):
                verdict = "Greylisted (Try Again)"
                score = 55 + auth_bonus
            else:
                verdict = "MX Valid (SMTP Inconclusive)"
                score = 60 + auth_bonus
        else:
            verdict = "MX Valid (Port 25 Unreachable)"
            score = 60 + auth_bonus

    return {
        "success": True,
        "email": norm,
        "valid_syntax": True,
        "verdict": verdict,
        "score": score,
        "domain": dom,
        "mail_provider": provider,
        "mx_records": mx_hosts[:3],
        "has_spf": has_spf,
        "has_dmarc": has_dmarc,
        "is_disposable": False,
        "is_role_based": is_role,
        "catch_all": catch_all,
        "smtp_checked": smtp_checked,
        "note": note,
        "latency_ms": round((time.time() - t0) * 1000, 1),
    }


def is_valid_email_result(res: Dict[str, Any]) -> bool:
    """True when an email passed syntax, non-disposable, MX, and was not SMTP-rejected."""
    if not res or not res.get("valid_syntax") or res.get("is_disposable"):
        return False
    if not (res.get("mx_records") or []):
        return False
    if int(res.get("score", 0)) <= 10:
        return False
    return True


def validate_emails_bulk(
    emails: List[str],
    smtp_probe: bool = True,
    max_workers: int = 5,
    keep_valid_only: bool = True,
) -> Dict[str, Any]:
    """Validate up to 50 email addresses concurrently and optionally drop invalid ones."""
    cleaned = [str(e).strip() for e in emails if str(e).strip()][:50]
    if not cleaned:
        return {"results": [], "filtered_invalid_count": 0}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(cleaned), max_workers)) as ex:
        all_res = list(ex.map(lambda em: validate_email(em, smtp_probe=smtp_probe), cleaned))
    if not keep_valid_only:
        return {"results": all_res, "filtered_invalid_count": 0}
    valid_res = [r for r in all_res if is_valid_email_result(r)]
    return {"results": valid_res, "filtered_invalid_count": len(all_res) - len(valid_res)}
