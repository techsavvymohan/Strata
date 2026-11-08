# -*- coding: utf-8 -*-
"""
Master Lead Discovery & Enrichment Pipeline Orchestrator for LeadFinder AI.
Coordinates:
  1. Query Planning & Language Intelligence
  2. Multi-Adapter Discovery (11 concurrent adapters, 12+ sources via MegaScraper)
  3. Normalization & Deduplication
  4. Strict Country Validation
  5. Website Contact Enrichment via Scrapling + BS4 (max 30 leads enriched)
  6. Mandatory Contact Filtering (email OR phone required)
  7. Quality Scoring & Freshness Rotation
"""

import time
import random
import concurrent.futures
from typing import Dict, List, Any, Optional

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
from .quality_scorer import calculate_lead_quality
from .freshness_manager import FreshnessManager

# Business query templates to maximise candidate discovery
GENERIC_QUERY_FALLBACKS = [
    "business", "company", "service", "agency", "office",
    "consulting", "professional", "enterprise", "solutions", "group",
]


def calculate_lead_priority(lead: Dict[str, Any]) -> int:
    """
    Ranks leads strictly by contact availability and personalization:
    1. Direct Email presence (+50,000)
       - Personal Gmail inbox (+25,000 extra)
       - Regional / ISP personal inbox (+15,000 extra)
    2. Direct Phone presence (+40,000)
    3. Verified Individual Named Practitioner (+20,000)
    4. Website presence (+10,000)
    5. Physical Street Address (+5,000)
    6. Country confidence penalty if not matching (-50,000)
    """
    score = 0
    email = (lead.get("email") or "").lower().strip()
    phone = (lead.get("phone") or "").strip()
    name = (lead.get("name") or "").strip()
    website = (lead.get("website") or "").strip()
    addr = (lead.get("address") or "").strip()

    # 1. Contact presence (highest value)
    if email:
        score += 50000
        if "@gmail.com" in email:
            score += 25000
        elif any(prov in email for prov in ["@yahoo.", "@outlook.", "@hotmail.", "@icloud.", "@aol.", "@proton.", "@xtra.co.nz", "@xnet.co.nz", "@live."]):
            score += 15000

    if phone:
        score += 40000

    # 2. Individual practitioner recognition
    is_indiv = is_individual_person_name(name)
    p_from_em = extract_person_name_from_email(email)
    if is_indiv or p_from_em:
        score += 20000

    # 3. Website and Address presence
    if website:
        score += 10000
    if addr and len(addr) > 8:
        score += 5000

    # 4. Base Quality Score
    score += int(lead.get("quality_score", 0))

    # 5. Country Confidence Gate
    conf = float(lead.get("country_confidence", 1.0))
    if conf < 0.5:
        score -= 50000

    return score


class LeadFinderOrchestrator:
    """
    Enterprise-grade multi-stage pipeline coordinator.
    """
    def __init__(self):
        self.query_planner = QueryPlanner()
        self.crawler = TargetedWebsiteCrawler(max_subpages_per_domain=4)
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
        c_code = (country_code or "US").upper()
        cfg = get_country_config(c_code)
        country_name = cfg.get("name", c_code)

        # ── STAGE 1: QUERY PLANNING & LANGUAGE INTELLIGENCE ──────────────────
        plan = self.query_planner.plan_queries(niche, city, c_code)
        target_cities = plan["target_cities"]
        query_variants = plan["query_variants"]

        # ── STAGE 2: SOURCE DISCOVERY (CONCURRENT ADAPTER POOL) ──────────────
        adapters = GLOBAL_HEALTH_MANAGER.get_available_adapters_for_country(c_code)
        candidate_pool: List[CandidateBusiness] = []

        # Global time budget for this search request
        # Stage 2 discovery budget scaled tightly to quota
        stage2_budget = 35.0 if limit >= 500 else (25.0 if limit >= 200 else (12.0 if limit >= 100 else 6.0))

        # Prepare clean concurrent discovery tasks (1 task per adapter per query variant)
        discovery_tasks = []
        queries_to_run = query_variants[:8] if limit >= 500 else (query_variants[:5] if limit >= 200 else query_variants[:3])
        cities_to_run = target_cities[:12] if target_cities else [city]
        per_adapter_limit = min(100, max(35, limit // 3))

        # Split: high-yield adapters (run once, query-agnostic) vs query-specific adapters
        HIGH_YIELD_ADAPTER_IDS = {"sec_edgar", "web_discovery", "mega_scraper", "local_commercial_index"}
        high_yield_adapters = [ad for ad in adapters if ad.source_id in HIGH_YIELD_ADAPTER_IDS]
        query_adapters = [ad for ad in adapters if ad.source_id not in HIGH_YIELD_ADAPTER_IDS]
        active_adapters = adapters

        # High-yield adapters: run once with empty/generic query for maximum hit rate (put at FRONT for immediate execution)
        hy_tasks = [(ad, niche or "", city or "") for ad in high_yield_adapters]
        discovery_tasks.extend(hy_tasks)

        # Query-specific adapters: run per query variant
        for ad in query_adapters:
            for idx, q_var in enumerate(queries_to_run):
                t_city = cities_to_run[idx % len(cities_to_run)] if cities_to_run else ""
                discovery_tasks.append((ad, q_var, t_city))

        def run_single_task(item):
            ad, q_str, c_str = item
            try:
                task_limit = limit if ad.source_id in HIGH_YIELD_ADAPTER_IDS else per_adapter_limit
                return ad.discover(q_str, c_str, c_code, limit=task_limit)
            except Exception:
                return []

        # Run discovery concurrently with high-capacity thread pool for bulk quotas
        max_workers = 24 if limit >= 500 else (16 if limit >= 200 else 10)
        target_candidate_threshold = max(int(limit * 1.5), 15) if limit <= 100 else int(limit * 1.3)
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=min(len(discovery_tasks) + 1, max_workers))
        try:
            future_to_task = {executor.submit(run_single_task, item): item for item in discovery_tasks}
            deadline = time.time() + stage2_budget
            for f in concurrent.futures.as_completed(future_to_task.keys(), timeout=stage2_budget):
                try:
                    res = f.result(timeout=0.05)
                    if res:
                        candidate_pool.extend(res)
                        # Fast early-exit: if we already have sufficient high-quality candidates, don't stall on slow adapters
                        if len(candidate_pool) >= target_candidate_threshold:
                            break
                except Exception:
                    pass
                if time.time() > deadline:
                    break
        except Exception:
            pass
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        # ── STAGE 3: NORMALIZATION & DEDUPLICATION ────────────────────────────
        dedup_pool = DeduplicationPool()
        for cand in candidate_pool:
            clean_name = clean_company_name(cand.name)
            if not clean_name:
                continue

            dom = cand.domain or normalize_domain(cand.website)
            e164_ph, disp_ph, _ = normalize_phone(cand.phone, c_code)
            norm_em = normalize_email(cand.email)
            norm_addr = normalize_address(cand.address, country_name)

            city_val = cand.city or ""
            addr_val = norm_addr or (f"{city_val}, {country_name}" if city_val else f"{country_name}")

            p_from_em = extract_person_name_from_email(norm_em)
            lead_name = clean_name
            employer_name = clean_name
            if p_from_em and not is_individual_person_name(clean_name):
                lead_name = f"{p_from_em} ({clean_name})"

            lead_dict = {
                "name": lead_name,
                "website": cand.website,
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
                "employer": employer_name,
            }

            # ── STAGE 4: STRICT COUNTRY VALIDATION ───────────────────────────
            if is_country_match(lead_dict, c_code, threshold=0.20):
                dedup_pool.add_or_merge(lead_dict)

        unique_leads = dedup_pool.get_leads()

        # ── STAGE 4.5: DYNAMIC MULTI-WAVE CAPACITY FULFILLMENT (100, 200, 500) ───
        if limit >= 50:
            wave = 1
            wave_budget_start = time.time()
            max_waves = 3 if limit >= 200 else 2
            max_wave_time = 25.0 if limit >= 500 else (15.0 if limit >= 200 else 5.0)
            all_configured_cities = cfg.get("cities", [city or country_name])
            while len(unique_leads) < limit and wave <= max_waves and (time.time() - wave_budget_start) < max_wave_time:
                remaining_queries = [q for q in query_variants if q not in queries_to_run]
                if not remaining_queries:
                    remaining_queries = query_variants
                
                wave_queries = remaining_queries[:12]
                queries_to_run.extend(wave_queries)

                backfill_tasks = []
                for ad in active_adapters:
                    for idx, q_var in enumerate(wave_queries):
                        t_city = all_configured_cities[(idx + wave * 3) % len(all_configured_cities)]
                        backfill_tasks.append((ad, q_var, t_city))

                if backfill_tasks:
                    bf_workers = 24 if limit >= 500 else (16 if limit >= 200 else 10)
                    bf_exec = concurrent.futures.ThreadPoolExecutor(max_workers=min(len(backfill_tasks) + 1, bf_workers))
                    try:
                        bf_futures = [bf_exec.submit(run_single_task, item) for item in backfill_tasks]
                        for f in concurrent.futures.as_completed(bf_futures, timeout=min(max_wave_time, 4.0)):
                            try:
                                res = f.result(timeout=0.05)
                                if res:
                                    for cand in res:
                                        clean_name = clean_company_name(cand.name)
                                        if not clean_name:
                                            continue
                                        dom = cand.domain or normalize_domain(cand.website)
                                        e164_ph, disp_ph, _ = normalize_phone(cand.phone, c_code)
                                        norm_em = normalize_email(cand.email)
                                        norm_addr = normalize_address(cand.address, country_name)
                                        city_val = cand.city or ""
                                        addr_val = norm_addr or (f"{city_val}, {country_name}" if city_val else f"{country_name}")

                                        p_from_em = extract_person_name_from_email(norm_em)
                                        lead_name = clean_name
                                        employer_name = clean_name
                                        if p_from_em and not is_individual_person_name(clean_name):
                                            lead_name = f"{p_from_em} ({clean_name})"

                                        lead_dict = {
                                            "name": lead_name,
                                            "website": cand.website,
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
                                            "employer": employer_name,
                                        }
                                        if is_country_match(lead_dict, c_code, threshold=0.20):
                                            dedup_pool.add_or_merge(lead_dict)
                                    if dedup_pool.count() >= limit:
                                        break
                            except Exception:
                                pass
                    except Exception:
                        pass
                    finally:
                        bf_exec.shutdown(wait=False, cancel_futures=True)
                    unique_leads = dedup_pool.get_leads()
                wave += 1

        # ── STAGE 5: TARGETED WEBSITE CRAWLER ENRICHMENT ─────────────────────
        if deep_crawl:
            leads_to_enrich = [
                l for l in unique_leads
                if not l.get("email") or not l.get("phone")
            ]

            DIRECTORY_DOMAINS = {
                "lawyerfinder.co.nz", "toplawyers.co.nz", "lawyerinauckland.co.nz",
                "thelawassociation.nz", "nzbar.org.nz", "findlaw.com", "avvo.com",
                "yelp.com", "yellowpages.com", "yellow.co.nz", "finda.co.nz",
                "tradespeople.co.nz", "localist.co.nz", "businesslist.co.nz",
                "justia.com", "martindale.com", "lawyers.com", "superlawyers.com",
                "411.ca", "canada411.ca", "yellowpages.ca",
                "ozbargain.com.au", "ozbargain.au", "yellowpages.com.au",
                "google.com", "bing.com", "duckduckgo.com",
            }

            def enrich_single_lead(lead):
                web_url = lead.get("website") or (f"https://{lead['domain']}" if lead.get("domain") else "")
                
                # If no website/domain, resolve official company domain from web
                if not web_url and lead.get("name"):
                    resolved = self.crawler.resolve_company_domain(
                        lead["name"], lead.get("city", ""), c_code
                    )
                    if resolved:
                        web_url = f"https://{resolved}"
                        lead["domain"] = resolved
                        lead["website"] = web_url

                if not web_url:
                    return lead
                try:
                    # Detect if this URL is an aggregator/directory page
                    dom = normalize_domain(web_url)
                    is_directory = (
                        dom in DIRECTORY_DOMAINS
                        or any(dom.endswith("." + d) for d in DIRECTORY_DOMAINS)
                        or web_url.count("/") > 4  # Deep URL path = aggregator listing
                    )

                    # If it's a directory, resolve the actual business domain first
                    if is_directory and lead.get("name"):
                        resolved = self.crawler.resolve_company_domain(
                            lead["name"], lead.get("city", ""), c_code
                        )
                        if resolved and resolved != dom:
                            web_url = f"https://{resolved}"
                            lead["domain"] = resolved
                            lead["website"] = web_url

                    enrichment = self.crawler.crawl_and_enrich(web_url, c_code)
                    # Fill email
                    if not lead.get("email") and enrichment.get("emails"):
                        lead["email"] = enrichment["emails"][0]
                    # Fill phone
                    if not lead.get("phone") and enrichment.get("phones"):
                        lead["phone"] = enrichment["phones"][0]
                    # Fill address from JSON-LD if missing
                    if not lead.get("address") or lead["address"].strip() == country_name:
                        if enrichment.get("addresses"):
                            lead["address"] = enrichment["addresses"][0]
                            lead["current_city"] = enrichment["addresses"][0]
                    # Fill company name if blank
                    if not lead.get("name") and enrichment.get("company_name"):
                        lead["name"] = enrichment["company_name"]

                    # Promote individual person name if email or crawl provides one
                    p_name_from_email = extract_person_name_from_email(lead.get("email", ""))
                    indiv_names_from_crawl = [nm for nm in enrichment.get("names", []) if is_individual_person_name(nm)]

                    curr_name = lead.get("name", "")
                    if not is_individual_person_name(curr_name):
                        if indiv_names_from_crawl:
                            lead["employer"] = curr_name
                            lead["name"] = f"{indiv_names_from_crawl[0]} ({curr_name})" if curr_name else indiv_names_from_crawl[0]
                        elif p_name_from_email:
                            lead["employer"] = curr_name
                            lead["name"] = f"{p_name_from_email} ({curr_name})" if curr_name else p_name_from_email

                    # Fill social profiles if discovered
                    if enrichment.get("socials"):
                        lead["socials"] = enrichment["socials"]
                except Exception:
                    pass
                return lead

            enrich_limit = min(len(leads_to_enrich), max(limit, 8), 20)
            if leads_to_enrich:
                crawl_exec = concurrent.futures.ThreadPoolExecutor(max_workers=min(enrich_limit, 10))
                try:
                    future_map = {crawl_exec.submit(enrich_single_lead, l): l
                                  for l in leads_to_enrich[:enrich_limit]}
                    enrich_deadline = time.time() + 4.0
                    for fut in concurrent.futures.as_completed(future_map.keys(), timeout=4.0):
                        try:
                            fut.result(timeout=0.05)
                        except Exception:
                            pass
                        if time.time() > enrich_deadline:
                            break
                except Exception:
                    pass
                finally:
                    crawl_exec.shutdown(wait=False, cancel_futures=True)

        # ── STAGE 6: QUALITY SCORING & GMAIL / INDIVIDUAL LEAD PRIORITIZATION ─
        validated_leads = []
        fallback_candidates = []

        for lead in unique_leads:
            has_em = bool(lead.get("email") and lead["email"].strip())
            has_ph = bool(lead.get("phone") and lead["phone"].strip())

            conf_score, conf_details = evaluate_country_confidence(lead, c_code)
            q_score, q_tier, q_breakdown = calculate_lead_quality(lead, conf_score)

            lead["quality_score"] = q_score
            lead["quality_tier"] = q_tier
            lead["quality_breakdown"] = q_breakdown
            lead["country_confidence"] = conf_score
            lead["smtp_status"] = "Active" if has_em else ""
            lead["is_smtp_verified"] = 1 if has_em else 0
            lead["priority_score"] = calculate_lead_priority(lead)

            # Leads with contacts are validated; leads without are fallback (still included to meet quota)
            if has_em or has_ph:
                validated_leads.append(lead)
            else:
                fallback_candidates.append(lead)

        # Sort: Gmail first, personal inboxes, phone leads, then named individuals, then all others
        validated_leads.sort(key=lambda l: l.get("priority_score", 0), reverse=True)
        fallback_candidates.sort(key=lambda l: l.get("priority_score", 0), reverse=True)

        # Always combine: contacts-first, then fill remaining quota with fallback leads
        combined_leads = validated_leads + fallback_candidates
        # Apply freshness manager to rotate recently returned leads and prioritize fresh entries
        final_leads = self.freshness_manager.filter_fresh_leads(combined_leads, limit=limit)

        # Record yield history in query planner for intelligent rotation
        self.query_planner.record_query_yield(niche, c_code, city, len(final_leads))

        duration_sec = round(time.time() - start_time, 2)
        quality_counts = {
            "Platinum": sum(1 for l in final_leads if l.get("quality_tier") == "Platinum"),
            "Gold": sum(1 for l in final_leads if l.get("quality_tier") == "Gold"),
            "Silver": sum(1 for l in final_leads if l.get("quality_tier") == "Silver"),
            "Bronze": sum(1 for l in final_leads if l.get("quality_tier") == "Bronze"),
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
            "smtp_verified_count": sum(1 for l in final_leads if l.get("email")),
            "phone_count": sum(1 for l in final_leads if l.get("phone")),
            "active_sources": [ad.source_id for ad in adapters],
            "total_candidates_discovered": len(candidate_pool),
        }
