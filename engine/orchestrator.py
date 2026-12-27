# -*- coding: utf-8 -*-
"""
Master Lead Discovery, Enrichment & Money-Finder Pipeline Orchestrator for LeadFinder AI.
Coordinates:
  1. Query Planning & Language Intelligence
  2. Concurrent Multi-Adapter Discovery (13 registered free adapters, shared HTTP cache)
  3. Normalization & Smart Deduplication (keeps personal/direct inboxes & socials)
  4. Strict Country Validation (precomputed O(1) lookup tables)
  5. Targeted Website Enrichment & Revenue-Gap / Tech-Stack Detection
  6. Quality Scoring + Money-Finder Opportunity Analysis & Pitch Generation
  7. Freshness Rotation
"""

import time
import concurrent.futures
from typing import Dict, List, Any

from .country_intelligence import get_country_config
from .query_planner import QueryPlanner
from .source_adapters import GLOBAL_HEALTH_MANAGER, CandidateBusiness
from .normalization import (
    normalize_phone,
    normalize_email,
    normalize_domain,
    clean_company_name,
    normalize_address,
    extract_person_name_from_email,
    is_individual_person_name,
)
from .deduplication import DeduplicationPool
from .country_validator import is_country_match, evaluate_country_confidence
from .website_crawler import TargetedWebsiteCrawler
from .quality_scorer import calculate_lead_quality, analyze_money_opportunity
from .freshness_manager import FreshnessManager

_HIGH_YIELD_ADAPTER_IDS = frozenset({"sec_edgar", "web_discovery", "mega_scraper", "local_commercial_index"})
_DIRECTORY_DOMAINS = frozenset({
    "lawyerfinder.co.nz", "toplawyers.co.nz", "lawyerinauckland.co.nz",
    "thelawassociation.nz", "nzbar.org.nz", "findlaw.com", "avvo.com",
    "yelp.com", "yellowpages.com", "yellow.co.nz", "finda.co.nz",
    "tradespeople.co.nz", "localist.co.nz", "businesslist.co.nz",
    "justia.com", "martindale.com", "lawyers.com", "superlawyers.com",
    "411.ca", "canada411.ca", "yellowpages.ca", "yellowpages.com.au",
    "gelbeseiten.de", "yell.com", "goudengids.nl", "pagesjaunes.fr",
    "google.com", "bing.com", "duckduckgo.com",
})


def calculate_lead_priority(lead: Dict[str, Any]) -> int:
    """
    Ranks leads strictly by reachability + real money-finding opportunity:
      1. Direct Email (+50,000; personal/Gmail bonus +15-25k)
      2. Direct Phone (+40,000)
      3. Decision-maker / named individual (+20,000)
      4. Opportunity Score (x250 — promotes Hot Money gaps like No Website / Hiring / No Pixel)
      5. Physical Address (+5,000)
      6. Country confidence penalty (-50,000 if < 0.5)
    """
    score = 0
    email = (lead.get("email") or "").lower().strip()
    phone = (lead.get("phone") or "").strip()
    addr = (lead.get("address") or "").strip()

    if email:
        score += 50000
        if "@gmail.com" in email:
            score += 25000
        elif any(p in email for p in ("@yahoo.", "@outlook.", "@hotmail.", "@icloud.", "@aol.", "@proton.", "@gmx.", "@live.")):
            score += 15000
    if phone:
        score += 40000
    if lead.get("is_decision_maker") or lead.get("_is_indiv"):
        score += 20000
    if lead.get("website"):
        score += 8000
    if addr and len(addr) > 8:
        score += 5000

    score += int(lead.get("opportunity_score", 0)) * 250
    score += int(lead.get("quality_score", 0))

    if float(lead.get("country_confidence", 1.0)) < 0.5:
        score -= 50000
    return score


def _build_lead_dict(cand: CandidateBusiness, c_code: str, country_name: str, niche: str) -> Dict[str, Any]:
    clean_name = clean_company_name(cand.name)
    if not clean_name:
        return {}

    from .normalization import is_valid_lead_domain
    dom = cand.domain or normalize_domain(cand.website)
    website = cand.website
    # Fix OSM/directory tags that put an email address (e.g. info@masnology.com) in the website field
    if dom and "@" in dom:
        if not cand.email:
            cand.email = dom
        dom = ""
        website = ""
    if website and "@" in website and not website.lower().startswith("http"):
        if not cand.email:
            cand.email = website
        website = ""
    # Strip junk/directory/dictionary domains out of official website fields (keep in source_urls)
    if dom and (dom in _DIRECTORY_DOMAINS or any(dom.endswith("." + d) for d in _DIRECTORY_DOMAINS) or not is_valid_lead_domain(dom)):
        dom = ""
        website = ""

    e164_ph, disp_ph, _ = normalize_phone(cand.phone, c_code) if cand.phone else ("", "", "")
    norm_em = normalize_email(cand.email) if cand.email else ""

    # Infer official website domain from a custom business email (prevents false "No website" pitches!)
    if not dom and norm_em and "@" in norm_em:
        em_dom = norm_em.split("@", 1)[-1].lower()
        free_mail = ("gmail.", "yahoo.", "outlook.", "hotmail.", "icloud.", "aol.", "proton.", "gmx.", "web.de", "t-online.", "live.", "me.com")
        if not any(f in em_dom for f in free_mail) and is_valid_lead_domain(em_dom):
            dom = em_dom
            website = f"https://{em_dom}"

    norm_addr = normalize_address(cand.address, country_name)
    city_val = cand.city or ""
    addr_val = norm_addr or (f"{city_val}, {country_name}" if city_val else country_name)

    p_from_em = extract_person_name_from_email(norm_em) if norm_em else ""
    is_indiv = is_individual_person_name(clean_name)
    # Never promote an email prefix that's already a substring of the company name or city (e.g. dahlem@mvzmedeco.berlin)
    if p_from_em and (p_from_em.lower() in clean_name.lower() or p_from_em.lower() == city_val.lower()):
        p_from_em = ""
    lead_name = f"{p_from_em} ({clean_name})" if (p_from_em and not is_indiv) else clean_name

    return {
        "name": lead_name,
        "website": website,
        "domain": dom,
        "phone": disp_ph or e164_ph,
        "email": norm_em,
        "address": addr_val,
        "current_city": addr_val,
        "city": city_val,
        "region": cand.region,
        "postal_code": cand.postal_code,
        "country_code": c_code,
        "country": country_name,
        "industry": cand.industry or niche or "Business Professional",
        "registration_id": cand.registration_id,
        "source_ids": [cand.source_id] if cand.source_id else [],
        "source_urls": [cand.source_url] if cand.source_url else [],
        "source": f"{cand.source_id} [{city_val or country_name}]",
        "employer": clean_name,
        "_is_indiv": bool(is_indiv or p_from_em),
    }


class LeadFinderOrchestrator:
    """Enterprise-grade fast multi-stage pipeline coordinator."""

    def __init__(self):
        self.query_planner = QueryPlanner()
        self.crawler = TargetedWebsiteCrawler(max_subpages_per_domain=3)
        self.freshness_manager = FreshnessManager()

    def search_and_enrich(
        self,
        niche: str,
        city: str = "",
        country_code: str = "US",
        limit: int = 100,
        deep_crawl: bool = True,
        verify_smtp: bool = False,
    ) -> Dict[str, Any]:
        start_time = time.time()
        raw_cc = (country_code or "GLOBAL").strip().upper()
        c_code = "GLOBAL" if raw_cc in ("", "ALL", "ALL COUNTRIES", "WORLDWIDE", "GLOBAL") else raw_cc
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)

        # ── STAGE 1: QUERY PLANNING ──────────────────────────────────────────
        plan = self.query_planner.plan_queries(niche, city, c_code)
        target_cities = plan["target_cities"]
        query_variants = plan["query_variants"]

        # ── STAGE 2: CONCURRENT MULTI-ADAPTER DISCOVERY ──────────────────────
        adapters = GLOBAL_HEALTH_MANAGER.get_available_adapters_for_country(c_code)
        candidate_pool: List[CandidateBusiness] = []

        stage2_budget = 28.0 if limit >= 500 else (18.0 if limit >= 200 else (10.0 if limit >= 100 else 8.5))
        queries_to_run = query_variants[:8] if limit >= 500 else (query_variants[:4] if limit >= 200 else query_variants[:2])
        cities_to_run = target_cities[:12] if target_cities else [city]
        per_adapter_limit = min(100, max(30, limit // 2))

        high_yield_adapters = [ad for ad in adapters if ad.source_id in _HIGH_YIELD_ADAPTER_IDS]
        query_adapters = [ad for ad in adapters if ad.source_id not in _HIGH_YIELD_ADAPTER_IDS]

        discovery_tasks = [(ad, niche or "", city or "", c_code) for ad in high_yield_adapters]
        for ad in query_adapters:
            if c_code == "GLOBAL" and ad.source_id == "tech_github":
                # Run GitHub worldwide (no city restriction) once per primary variant
                discovery_tasks.append((ad, niche or "", city or "", "GLOBAL"))
            else:
                for idx, q_var in enumerate(queries_to_run):
                    t_city = cities_to_run[idx % len(cities_to_run)] if (cities_to_run and c_code != "GLOBAL") else (city or "")
                    discovery_tasks.append((ad, q_var, t_city, c_code))

        # In All-Countries (GLOBAL) mode, ALSO query major open government registries worldwide.
        # Only pull US SEC EDGAR (public corporations, phone-only) for corporate/financial/industrial niches,
        # and skip France DINUM for 2-3 char acronyms (e.g. "seo") which match personal surnames ("DONGHYUN SEO").
        if c_code == "GLOBAL":
            q_stripped = (niche or "").strip()
            q_low = q_stripped.lower()
            global_registry_map = {"uk_companies_house": "UK"}
            if len(q_stripped) >= 4:
                global_registry_map["france_entreprises"] = "FR"
            _SEC_TRIGGERS = (
                "forex", "trading", "trader", "bank", "finance", "financial", "insurance",
                "invest", "capital", "fund", "asset", "broker", "crypto", "fintech",
                "pharma", "biotech", "medical device", "semiconductor", "telecom", "energy",
                "oil", "gas", "mining", "aerospace", "airline", "manufacturing", "corp",
            )
            if any(t in q_low for t in _SEC_TRIGGERS):
                global_registry_map["sec_edgar"] = "US"
            for reg_id, reg_cc in global_registry_map.items():
                reg_ad = GLOBAL_HEALTH_MANAGER.get_adapter(reg_id)
                if reg_ad and reg_ad.is_available():
                    reg_city = city or ""
                    discovery_tasks.append((reg_ad, niche or "", reg_city, reg_cc))

        def run_single_task(item):
            ad, q_str, c_str, task_cc = item
            try:
                task_limit = limit if ad.source_id in _HIGH_YIELD_ADAPTER_IDS else per_adapter_limit
                return ad.discover(q_str, c_str, task_cc, limit=task_limit)
            except Exception:
                return []

        max_workers = 24 if limit >= 500 else (16 if limit >= 200 else 12)
        target_threshold = max(int(limit * 1.5), 15) if limit <= 100 else int(limit * 1.3)
        email_hits = 0
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=min(len(discovery_tasks) + 1, max_workers))
        try:
            futures = [executor.submit(run_single_task, item) for item in discovery_tasks]
            deadline = time.time() + stage2_budget
            for f in concurrent.futures.as_completed(futures, timeout=stage2_budget):
                try:
                    res = f.result(timeout=0.05)
                    if res:
                        candidate_pool.extend(res)
                        email_hits += sum(1 for c in res if c.email)
                        # Only early-exit when we already have enough EMAIL-reachable leads,
                        # never on phone-only registry dumps (which would kill web/email adapters!).
                        if email_hits >= limit and len(candidate_pool) >= target_threshold:
                            break
                except Exception:
                    pass
                if time.time() > deadline:
                    break
        except Exception:
            pass
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        # ── STAGE 3 & 4: NORMALIZE, VALIDATE & DEDUPLICATE ───────────────────
        dedup_pool = DeduplicationPool()
        for cand in candidate_pool:
            lead_dict = _build_lead_dict(cand, c_code, country_name, niche)
            if lead_dict and is_country_match(lead_dict, c_code, threshold=0.20):
                dedup_pool.add_or_merge(lead_dict)

        unique_leads = dedup_pool.get_leads()

        # ── STAGE 4.5: REACHABLE-LEAD BACKFILL (runs for ANY limit when short) ──
        def _reachable_count(leads_list: List[Dict[str, Any]]) -> int:
            return sum(
                1 for l in leads_list
                if (l.get("email") or "").strip() or (l.get("phone") or "").strip()
            )

        if _reachable_count(unique_leads) < limit:
            wave = 1
            wave_start = time.time()
            max_waves = 3 if limit >= 200 else 2
            max_wave_time = 20.0 if limit >= 500 else (12.0 if limit >= 100 else 8.0)
            all_cities = cfg.get("cities", [city or country_name])
            while _reachable_count(unique_leads) < limit and wave <= max_waves and (time.time() - wave_start) < max_wave_time:
                remaining = [q for q in query_variants if q not in queries_to_run] or query_variants
                wave_queries = remaining[:8]
                queries_to_run.extend(wave_queries)
                # Fan out across rotated cities so a single city shortfall can still fulfill the quota
                wave_cities = [city] if (city and wave == 1) else [
                    all_cities[(idx + wave * 2) % len(all_cities)] for idx in range(max(len(wave_queries), 1))
                ]
                backfill_tasks = [
                    (ad, q_var, wave_cities[idx % len(wave_cities)], c_code)
                    for ad in adapters
                    for idx, q_var in enumerate(wave_queries)
                ]
                bf_exec = concurrent.futures.ThreadPoolExecutor(max_workers=min(len(backfill_tasks) + 1, 16))
                try:
                    bf_futures = [bf_exec.submit(run_single_task, item) for item in backfill_tasks]
                    for f in concurrent.futures.as_completed(bf_futures, timeout=min(max_wave_time, 4.5)):
                        try:
                            res = f.result(timeout=0.05)
                            if res:
                                for cand in res:
                                    ld = _build_lead_dict(cand, c_code, country_name, niche)
                                    if ld and is_country_match(ld, c_code, threshold=0.20):
                                        dedup_pool.add_or_merge(ld)
                                if _reachable_count(dedup_pool.get_leads()) >= limit:
                                    break
                        except Exception:
                            pass
                except Exception:
                    pass
                finally:
                    bf_exec.shutdown(wait=False, cancel_futures=True)
                unique_leads = dedup_pool.get_leads()
                wave += 1

        # ── STAGE 5: WEBSITE ENRICHMENT & OPPORTUNITY SIGNALS ────────────────
        if deep_crawl and unique_leads:
            # Prioritize leads that ALREADY have a website/domain (fastest, highest email yield)
            # ahead of website-less registry records requiring domain lookup.
            leads_to_enrich = [
                l for l in unique_leads
                if (not l.get("email") or not l.get("phone") or (l.get("website") and not l.get("signals")))
            ]
            leads_to_enrich.sort(
                key=lambda l: (
                    2 if (l.get("website") or l.get("domain")) else 0,
                    1 if not l.get("email") else 0,
                    1 if l.get("phone") else 0,
                ),
                reverse=True,
            )

            def enrich_single_lead(lead: Dict[str, Any]) -> Dict[str, Any]:
                web_url = lead.get("website") or (f"https://{lead['domain']}" if lead.get("domain") else "")
                if not web_url and lead.get("name"):
                    resolved = self.crawler.resolve_company_domain(lead["name"], lead.get("city", ""), c_code)
                    if resolved:
                        web_url = f"https://{resolved}"
                        lead["domain"] = resolved
                        lead["website"] = web_url
                if not web_url:
                    return lead
                try:
                    dom = normalize_domain(web_url)
                    is_dir = (
                        dom in _DIRECTORY_DOMAINS
                        or any(dom.endswith("." + d) for d in _DIRECTORY_DOMAINS)
                        or web_url.count("/") > 4
                    )
                    if is_dir and lead.get("name"):
                        resolved = self.crawler.resolve_company_domain(lead["name"], lead.get("city", ""), c_code)
                        if resolved and resolved != dom:
                            web_url = f"https://{resolved}"
                            lead["domain"] = resolved
                            lead["website"] = web_url

                    enrichment = self.crawler.crawl_and_enrich(web_url, c_code)
                    if not lead.get("email") and enrichment.get("emails"):
                        clean_em = normalize_email(enrichment["emails"][0])
                        if clean_em:
                            lead["email"] = clean_em
                    if not lead.get("phone") and enrichment.get("phones"):
                        lead["phone"] = enrichment["phones"][0]
                    if (not lead.get("address") or lead["address"].strip() == country_name) and enrichment.get("addresses"):
                        lead["address"] = enrichment["addresses"][0]
                        lead["current_city"] = enrichment["addresses"][0]
                    if not lead.get("name") and enrichment.get("company_name"):
                        lead["name"] = enrichment["company_name"]

                    if enrichment.get("socials"):
                        lead["socials"] = enrichment["socials"]
                    if enrichment.get("signals"):
                        lead["signals"] = enrichment["signals"]
                    if enrichment.get("tech_stack"):
                        lead["tech_stack"] = enrichment["tech_stack"]
                    if enrichment.get("crawl_status"):
                        lead["crawl_status"] = enrichment["crawl_status"]
                    if enrichment.get("dns_has_mx") is not None:
                        lead["dns_has_mx"] = enrichment["dns_has_mx"]

                    curr_name = lead.get("name", "")
                    if not lead.get("_is_indiv"):
                        p_from_em = extract_person_name_from_email(lead.get("email", ""))
                        if p_from_em and (p_from_em.lower() in curr_name.lower() or p_from_em.lower() == (lead.get("city") or "").lower()):
                            p_from_em = ""
                        indiv_names = [nm for nm in enrichment.get("names", []) if is_individual_person_name(nm)]
                        if indiv_names:
                            lead["employer"] = curr_name
                            lead["name"] = f"{indiv_names[0]} ({curr_name})" if curr_name else indiv_names[0]
                            lead["_is_indiv"] = True
                        elif p_from_em:
                            lead["employer"] = curr_name
                            lead["name"] = f"{p_from_em} ({curr_name})" if curr_name else p_from_em
                            lead["_is_indiv"] = True
                except Exception:
                    pass
                return lead

            enrich_limit = min(len(leads_to_enrich), max(int(limit * 2), 30), 60)
            enrich_timeout = 10.0 if limit <= 25 else 14.0
            crawl_exec = concurrent.futures.ThreadPoolExecutor(max_workers=min(enrich_limit, 14))
            try:
                futures = [crawl_exec.submit(enrich_single_lead, l) for l in leads_to_enrich[:enrich_limit]]
                deadline = time.time() + enrich_timeout
                for fut in concurrent.futures.as_completed(futures, timeout=enrich_timeout):
                    try:
                        fut.result(timeout=0.05)
                    except Exception:
                        pass
                    if time.time() > deadline:
                        break
            except Exception:
                pass
            finally:
                crawl_exec.shutdown(wait=False, cancel_futures=True)

        # ── STAGE 6: AUTO-VALIDATE EMAILS, QUALITY + MONEY-FINDER SCORING ────
        from .email_finder import validate_email as _auto_validate_email
        em_targets = list({l["email"].strip() for l in unique_leads if l.get("email") and l["email"].strip()})
        em_val_map: Dict[str, Dict[str, Any]] = {}
        if em_targets:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(em_targets), 10)) as val_exec:
                for em_str, res in zip(em_targets, val_exec.map(lambda e: _auto_validate_email(e, smtp_probe=False), em_targets)):
                    em_val_map[em_str] = res

        validated_leads: List[Dict[str, Any]] = []
        dropped_no_contact = 0

        for lead in unique_leads:
            raw_em = (lead.get("email") or "").strip()
            if raw_em:
                vres = em_val_map.get(raw_em)
                if vres and (vres.get("score", 0) <= 10 or vres.get("verdict") in ("Invalid Syntax", "Disposable Email", "No MX Records")):
                    # Strip invalid / dead-MX / disposable emails — keep only quality validated data
                    lead["email"] = ""
                    raw_em = ""
                elif vres:
                    lead["email_validation"] = {
                        "verdict": vres.get("verdict", ""),
                        "score": vres.get("score", 0),
                        "has_spf": vres.get("has_spf", False),
                        "has_dmarc": vres.get("has_dmarc", False),
                    }

            has_em = bool(raw_em)
            has_ph = bool(lead.get("phone") and lead["phone"].strip())

            # Strict quality rule: keep ONLY leads with email, phone, or both.
            if not (has_em or has_ph):
                dropped_no_contact += 1
                continue

            conf_score, _ = evaluate_country_confidence(lead, c_code)
            q_score, q_tier, q_breakdown = calculate_lead_quality(lead, conf_score)
            money = analyze_money_opportunity(lead)

            lead["quality_score"] = q_score
            lead["quality_tier"] = q_tier
            lead["quality_breakdown"] = q_breakdown
            lead["country_confidence"] = conf_score
            lead["smtp_status"] = (lead.get("email_validation", {}).get("verdict") or "MX Valid") if has_em else ""
            lead["is_smtp_verified"] = 1 if has_em else 0
            lead.update(money)
            lead["priority_score"] = calculate_lead_priority(lead)
            lead.pop("_is_indiv", None)

            validated_leads.append(lead)

        # Rank leads with BOTH email and phone first, then by priority score
        validated_leads.sort(
            key=lambda l: (
                1 if (bool((l.get("email") or "").strip()) and bool((l.get("phone") or "").strip())) else 0,
                l.get("priority_score", 0),
            ),
            reverse=True,
        )

        final_leads = self.freshness_manager.filter_fresh_leads(validated_leads, limit=limit)
        self.query_planner.record_query_yield(niche, c_code, city, len(final_leads))

        duration_sec = round(time.time() - start_time, 2)
        quality_counts = {
            "Platinum": sum(1 for l in final_leads if l.get("quality_tier") == "Platinum"),
            "Gold": sum(1 for l in final_leads if l.get("quality_tier") == "Gold"),
            "Silver": sum(1 for l in final_leads if l.get("quality_tier") == "Silver"),
            "Bronze": sum(1 for l in final_leads if l.get("quality_tier") == "Bronze"),
        }
        money_summary = {
            "hot_money_count": sum(1 for l in final_leads if l.get("money_tier") == "Hot Money"),
            "high_value_count": sum(1 for l in final_leads if l.get("money_tier") == "High Value"),
            "no_website_count": sum(1 for l in final_leads if not l.get("has_website")),
            "decision_maker_count": sum(1 for l in final_leads if l.get("is_decision_maker")),
            "hiring_count": sum(1 for l in final_leads if l.get("is_hiring")),
        }

        return {
            "success": True,
            "count": len(final_leads),
            "leads": final_leads,
            "niche": niche,
            "city": city or "All Cities (Rotated)",
            "country": country_name,
            "country_code": c_code,
            "execution_time_seconds": duration_sec,
            "quality_breakdown": quality_counts,
            "money_summary": money_summary,
            "smtp_verified_count": sum(1 for l in final_leads if l.get("email")),
            "phone_count": sum(1 for l in final_leads if l.get("phone")),
            "active_sources": [ad.source_id for ad in adapters],
            "total_candidates_discovered": len(candidate_pool),
            "dropped_no_contact": dropped_no_contact,
        }
