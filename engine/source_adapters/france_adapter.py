# -*- coding: utf-8 -*-
"""
France Official Enterprise Registry Adapter for LeadFinder AI.
Connects to the French Government's API Recherche d'Entreprises (DINUM / INSEE).
Free and open public data under Licence Ouverte 2.0 (Etalab).
"""

import time
import requests
from typing import List
from .base import SourceAdapter, CandidateBusiness, SourceCapabilities
from ..normalization import clean_company_name


class FranceEntreprisesAdapter(SourceAdapter):
    """
    Adapter for the official French Government company database (API Recherche d'Entreprises).
    Covers registered French businesses, SARL, SAS, professions libérales, and corporations.
    """
    def __init__(self):
        super().__init__(
            source_id="france_entreprises",
            country_codes=["FR"],
            source_type="official_api",
            enabled=True
        )

    def get_capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            can_discover_companies=True,
            provides_website=True,
            provides_email=False,
            provides_phone=False,
            provides_address=True,
            provides_industry=True,
            provides_registration_id=True,
            requires_api_key=False,
            requires_payment=False,
            rate_limit_per_minute=120,
            license_notes="Licence Ouverte 2.0 / DINUM French Republic"
        )

    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        start_time = time.time()
        candidates: List[CandidateBusiness] = []

        clean_q = query.strip() if query else "Entreprise"
        clean_city = city.strip() if city and city.lower() not in ["", "all", "whole country"] else ""

        search_term = f"{clean_q} {clean_city}".strip()
        url = "https://recherche-entreprises.api.gouv.fr/search"
        params = {
            "q": search_term,
            "per_page": min(limit, 25)
        }
        headers = {
            "User-Agent": "LeadFinder-AI/2.0 (DINUM-OpenData-Research; contact@leadfinder.local)",
            "Accept": "application/json"
        }

        try:
            r = requests.get(url, params=params, headers=headers, timeout=6.0)
            if r.status_code == 200:
                data = r.json()
                results = data.get("results", [])
                for item in results:
                    raw_name = item.get("nom_complet") or item.get("nom_raison_sociale")
                    if not raw_name:
                        continue
                    clean_name = clean_company_name(raw_name)
                    siren = item.get("siren", "")

                    siege = item.get("siege", {}) or {}
                    street = siege.get("geo_adresse") or siege.get("adresse", "")
                    postcode = siege.get("code_postal", "")
                    commune = siege.get("libelle_commune") or clean_city or "Paris"

                    address = ", ".join([p for p in [street, postcode, commune, "France"] if p])

                    # Build domain candidate guess if applicable
                    domain_guess = ""

                    candidates.append(CandidateBusiness(
                        name=clean_name,
                        website="",
                        domain=domain_guess,
                        phone="",
                        email="",
                        address=address,
                        city=commune,
                        country_code="FR",
                        industry=item.get("activite_principale", query),
                        registration_id=f"SIREN {siren}",
                        source_id="france_entreprises",
                        source_url=f"https://annuaire-entreprises.data.gouv.fr/entreprise/{siren}" if siren else "",
                        raw_data=item
                    ))

            duration_ms = (time.time() - start_time) * 1000
            if candidates:
                self.record_success(duration_ms)
            else:
                self.record_failure("No results from French Entreprises API")
        except Exception as e:
            self.record_failure(str(e))

        return candidates
