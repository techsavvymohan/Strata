# -*- coding: utf-8 -*-
"""
Quality & Money-Finder Opportunity Scoring Engine for LeadFinder AI.
Evaluates every lead on TWO real dimensions:
  1. Quality Score (0-100): Contact accuracy, website, address, country match, source reliability.
  2. Opportunity / Money Score (0-100): Actionable revenue gaps & buying-intent signals
     (No Website, HTTP/No SSL, Missing Analytics/Ads Pixel, No Online Booking, Not Mobile-Ready,
     Missing SEO Schema, Hiring/Growth Signal, Direct Decision-Maker Inbox).
Also generates a crisp, grounded pitch angle and personalized outreach script.
"""

import re
import urllib.parse
from typing import Dict, Any, List, Tuple

_BOOKING_SENSITIVE_NICHES = (
    "dentist", "zahnarzt", "dental", "doctor", "arzt", "clinic", "medical",
    "salon", "spa", "barber", "lawyer", "attorney", "solicitor", "rechtsanwalt",
    "avocat", "plumber", "hvac", "mechanic", "chiro", "physio", "vet", "accountant",
    "steuerberater", "real estate", "restaurant",
)
_GENERIC_INBOXES = (
    "info@", "contact@", "kontakt@", "contacto@", "contatti@", "admin@", "support@",
    "office@", "sales@", "hello@", "hi@", "bonjour@", "accueil@", "hola@",
    "algemeen@", "praktijk@", "praxis@", "kanzlei@", "termine@", "termin@",
    "booking@", "bookings@", "verwaltung@", "datenschutz@", "impressum@",
    "kundenservice@", "enquiry@", "enquiries@", "mail@", "reception@", "general@",
    "team@", "service@", "services@",
)
_PERSONAL_DOMAINS = (
    "@gmail.", "@yahoo.", "@outlook.", "@hotmail.", "@icloud.", "@aol.",
    "@proton.", "@gmx.", "@web.de", "@t-online.", "@live.", "@me.com",
)


def _infer_business_domain_from_email(email: str) -> str:
    if not email or "@" not in email:
        return ""
    low = email.lower().strip()
    if any(p in low for p in _PERSONAL_DOMAINS):
        return ""
    dom = low.split("@", 1)[-1].strip()
    return dom if "." in dom else ""


def calculate_lead_quality(lead: Dict[str, Any], country_confidence: float = 1.0) -> Tuple[int, str, Dict[str, int]]:
    """
    Computes a transparent 0-100 quality score and tier for a lead.
    Returns: (score, tier, breakdown_dict)
    """
    score = 0
    breakdown: Dict[str, int] = {}

    website = (lead.get("website") or lead.get("domain") or "").strip()
    if website:
        score += 20
        breakdown["official_website"] = 20

    if country_confidence >= 0.7:
        score += 15
        breakdown["country_validated"] = 15
    elif country_confidence >= 0.3:
        score += 10
        breakdown["country_validated"] = 10

    email = (lead.get("email") or "").strip()
    if email and "@" in email:
        score += 20
        breakdown["business_email"] = 20

    phone = (lead.get("phone") or "").strip()
    if phone:
        score += 15
        breakdown["business_phone"] = 15

    address = (lead.get("address") or lead.get("current_city") or "").strip()
    if len(address) > 10:
        score += 10
        breakdown["address_complete"] = 10
    elif address:
        score += 5
        breakdown["address_partial"] = 5

    source = str(lead.get("source") or lead.get("source_id") or "").lower()
    if any(s in source for s in ("denue", "ytj", "companies_house", "corporate_number", "sec_edgar", "france_entreprises")):
        score += 10
        breakdown["official_registry_bonus"] = 10
    elif "osm" in source or "overpass" in source:
        score += 10
        breakdown["osm_directory_bonus"] = 10
    else:
        score += 5
        breakdown["web_discovery_bonus"] = 5

    reg_id = (lead.get("registration_id") or "").strip()
    if reg_id:
        score += 10
        breakdown["official_registration_id"] = 10

    final_score = min(100, score)
    if final_score >= 85 and email and phone:
        tier = "Platinum"
    elif final_score >= 70:
        tier = "Gold"
    elif final_score >= 50:
        tier = "Silver"
    else:
        tier = "Bronze"

    return final_score, tier, breakdown


def analyze_money_opportunity(lead: Dict[str, Any]) -> Dict[str, Any]:
    """
    Turns a raw lead record into a concrete Money-Finder sales opportunity:
    detects real revenue gaps, computes opportunity_score (0-100), assigns money_tier,
    checks decision-maker reachability, and builds a ready-to-send pitch & WhatsApp link.
    """
    name = (lead.get("name") or "your business").strip()
    # Clean "(Company)" display for natural outreach
    company_display = (lead.get("employer") or name).strip()
    city = (lead.get("city") or lead.get("country") or "").strip()
    industry = (lead.get("industry") or "Business").strip()
    ind_low = industry.lower()
    email = (lead.get("email") or "").strip().lower()
    phone = (lead.get("phone") or "").strip()
    website = (lead.get("website") or "").strip()
    domain = (lead.get("domain") or "").strip()
    socials = lead.get("socials") or {}
    signals = lead.get("signals") or {}
    tech_stack: List[str] = list(lead.get("tech_stack") or [])

    pain_points: List[str] = []
    score = 0

    # 1. Reachability foundation (you can only make money on leads you can actually reach!)
    has_email = bool(email and "@" in email)
    has_phone = bool(phone)
    is_personal_inbox = has_email and any(p in email for p in _PERSONAL_DOMAINS)
    is_direct_inbox = has_email and not email.startswith(_GENERIC_INBOXES)
    is_decision_maker = bool(is_personal_inbox or is_direct_inbox)

    if has_email and has_phone:
        score += 28
    elif has_email:
        score += 18
    elif has_phone:
        score += 16

    if is_direct_inbox:
        score += 12
        pain_points.append("Direct decision-maker inbox reachable")
    elif is_personal_inbox:
        score += 10

    # 2. High-ticket digital / revenue gaps (real signals only!)
    email_biz_domain = _infer_business_domain_from_email(email)
    has_website = bool(website or domain or email_biz_domain)
    effective_domain = domain or email_biz_domain
    if not has_website:
        score += 26 if has_phone else 14
        pain_points.append("No website listed — verify & pitch web design / local SEO")
    else:
        if website.startswith("http://") and not signals.get("has_ssl", True):
            score += 18
            pain_points.append("Unsecured HTTP site (no SSL / HTTPS)")
        if signals:
            if signals.get("crawled"):
                if not signals.get("has_viewport"):
                    score += 14
                    pain_points.append("Not mobile-friendly (missing viewport tag)")
                if not signals.get("has_pixel"):
                    score += 14
                    pain_points.append("No Google Ads / Meta Pixel detected (ads gap)")
                if not signals.get("has_schema"):
                    score += 8
                    pain_points.append("Missing LocalBusiness SEO schema")
                if not signals.get("has_booking") and any(n in ind_low for n in _BOOKING_SENSITIVE_NICHES):
                    score += 12
                    pain_points.append("No online booking widget detected")
                if not signals.get("has_form") and not has_email:
                    score += 12
                    pain_points.append("No lead capture form or email found on site")
                if signals.get("is_hiring"):
                    score += 18
                    pain_points.append("Active hiring / growth signal (has budget)")
                if not any(socials.get(k) for k in ("instagram", "facebook", "linkedin")):
                    score += 8
                    pain_points.append("No linked social profiles on site")
        elif not has_email:
            score += 8
            pain_points.append("Missing public email (needs direct outreach by phone)")

    if socials.get("linkedin"):
        score += 5

    opportunity_score = min(100, score)

    if opportunity_score >= 65 and (has_email or has_phone):
        money_tier = "Hot Money"
    elif opportunity_score >= 45 and (has_email or has_phone):
        money_tier = "High Value"
    elif has_email or has_phone:
        money_tier = "Good Fit"
    else:
        money_tier = "Needs Contact"

    # Build grounded, specific pitch angle from the top real gap detected
    loc_phrase = f" in {city}" if city else ""
    if not has_website:
        pitch_angle = f"Offer a fast, mobile-ready website + Google Business setup to capture {industry.lower()} searches{loc_phrase}."
        email_subject = f"Quick idea for {company_display}{loc_phrase}"
        pitch_body = (
            f"Hi {company_display} team,\n\n"
            f"I found your {industry.lower()} listing{loc_phrase} and noticed you don't currently have a website linked.\n"
            f"Local customers search online before calling — a simple fast-loading site with click-to-call and inquiry capture "
            f"typically turns missed searches into booked clients.\n\n"
            f"Want me to send a quick 2-minute mockup concept tailored to {company_display}?\n\nBest,"
        )
    elif signals.get("is_hiring"):
        pitch_angle = f"Growth/hiring signal detected — pitch lead generation, automation, or capacity scaling."
        email_subject = f"Saw {company_display} is growing"
        pitch_body = (
            f"Hi {company_display} team,\n\n"
            f"Noticed signs that {company_display}{loc_phrase} is actively hiring — congrats on the growth.\n"
            f"When teams scale, keeping the client pipeline full without slowing delivery is usually the biggest bottleneck. "
            f"Open to a quick 5-minute chat on how we can send pre-qualified {industry.lower()} inquiries directly to your team?\n\nBest,"
        )
    elif signals.get("crawled") and not signals.get("has_pixel"):
        gap_note = "no ad-tracking/retargeting pixel"
        if not signals.get("has_booking") and any(n in ind_low for n in _BOOKING_SENSITIVE_NICHES):
            gap_note += " and no instant online booking"
        pitch_angle = f"Pitch paid-lead capture + retargeting ({gap_note} on {domain or 'website'})."
        email_subject = f"Quick website audit note for {company_display}"
        pitch_body = (
            f"Hi {company_display} team,\n\n"
            f"I checked out {domain or 'your website'}{loc_phrase} and spotted two quick wins: {gap_note}.\n"
            f"Fixing those lets you convert more existing visitors into booked {industry.lower()} leads without raising ad spend.\n\n"
            f"Happy to share a 3-point breakdown if useful — interested?\n\nBest,"
        )
    elif website.startswith("http://") and not signals.get("has_ssl", True):
        pitch_angle = "Pitch urgent HTTPS/SSL security fix + speed & conversion upgrade."
        email_subject = f"Quick security heads-up for {domain or company_display}"
        pitch_body = (
            f"Hi {company_display} team,\n\n"
            f"Quick heads-up: {domain or 'your site'} currently loads over unsecured HTTP, which shows a 'Not Secure' warning in browsers "
            f"and hurts Google rankings.\nI can help get that locked down and tuned for faster mobile leads — want the checklist?\n\nBest,"
        )
    elif signals.get("crawled") and not signals.get("has_viewport"):
        pitch_angle = "Pitch mobile-first redesign to stop losing smartphone visitors."
        email_subject = f"Mobile view note for {company_display}"
        pitch_body = (
            f"Hi {company_display} team,\n\n"
            f"I took a look at {domain or 'your site'} and noticed it isn't configured for mobile screens yet. "
            f"Since most local {industry.lower()} clients browse on their phones, updating this usually lifts inquiries quickly.\n\n"
            f"Want me to send a quick before/after suggestion?\n\nBest,"
        )
    else:
        pitch_angle = f"Direct outreach for {industry.lower()}{loc_phrase} — highlight ROI & fast turnaround."
        email_subject = f"Quick question for {company_display}"
        pitch_body = (
            f"Hi {company_display} team,\n\n"
            f"I work with {industry.lower()} businesses{loc_phrase} to bring in more qualified inbound inquiries.\n"
            f"Are you taking on new clients right now, and open to seeing a quick idea tailored to {company_display}?\n\nBest,"
        )

    # One-click WhatsApp link (digits only, minimum 9 digits)
    ph_digits = re.sub(r"\D", "", phone)
    whatsapp_url = ""
    if len(ph_digits) >= 9:
        wa_msg = urllib.parse.quote(f"Hi {company_display}, quick question about your {industry.lower()} services{loc_phrase}.")
        whatsapp_url = f"https://wa.me/{ph_digits}?text={wa_msg}"

    return {
        "opportunity_score": opportunity_score,
        "money_tier": money_tier,
        "pain_points": pain_points,
        "tech_stack": tech_stack,
        "is_decision_maker": is_decision_maker,
        "has_website": has_website,
        "is_hiring": bool(signals.get("is_hiring")),
        "pitch_angle": pitch_angle,
        "email_subject": email_subject,
        "pitch_body": pitch_body,
        "whatsapp_url": whatsapp_url,
    }
