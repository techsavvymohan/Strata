# -*- coding: utf-8 -*-
"""
Source Adapters Package for LeadFinder AI.
Initializes and registers all free open data, OSM, search discovery,
government register, and mega-scraper adapters.
"""

from .base import SourceAdapter, CandidateBusiness, SourceCapabilities, SourceHealth
from .health_manager import SourceHealthManager
from .denue_adapter import MexicoDenueAdapter
from .ytj_adapter import FinlandYtjAdapter
from .companies_house_adapter import UkCompaniesHouseAdapter
from .japan_corp_adapter import JapanCorporateNumberAdapter
from .overpass_adapter import OverpassOsmAdapter
from .web_discovery_adapter import WebDiscoveryAdapter
from .tech_channel_adapter import TechChannelAdapter
from .directory_adapter import PublicDirectoryAdapter
from .france_adapter import FranceEntreprisesAdapter
from .sec_edgar_adapter import SecEdgarAdapter
from .mega_scraper_adapter import MegaScraperAdapter
from .local_places_adapter import LocalCommercialIndexAdapter
from .agent_reach_adapter import AgentReachAdapter

# Instantiate default global health manager with all free adapters
GLOBAL_HEALTH_MANAGER = SourceHealthManager()

# ── Country-specific official registry adapters ───────────────────────────────
GLOBAL_HEALTH_MANAGER.register_adapter(MexicoDenueAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(FinlandYtjAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(UkCompaniesHouseAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(JapanCorporateNumberAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(FranceEntreprisesAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(SecEdgarAdapter())

# ── Open geo + web discovery adapters ────────────────────────────────────────
GLOBAL_HEALTH_MANAGER.register_adapter(OverpassOsmAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(WebDiscoveryAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(PublicDirectoryAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(TechChannelAdapter())
GLOBAL_HEALTH_MANAGER.register_adapter(LocalCommercialIndexAdapter())

# ── Agent-Reach Multi-Channel Intelligence ──────────────────────────────────
GLOBAL_HEALTH_MANAGER.register_adapter(AgentReachAdapter())

# ── Mega Scraper — Scrapling + BS4 powered, 12+ sources ─────────────────────
GLOBAL_HEALTH_MANAGER.register_adapter(MegaScraperAdapter())

__all__ = [
    "SourceAdapter",
    "CandidateBusiness",
    "SourceCapabilities",
    "SourceHealth",
    "SourceHealthManager",
    "GLOBAL_HEALTH_MANAGER",
    "MexicoDenueAdapter",
    "FinlandYtjAdapter",
    "UkCompaniesHouseAdapter",
    "JapanCorporateNumberAdapter",
    "FranceEntreprisesAdapter",
    "SecEdgarAdapter",
    "OverpassOsmAdapter",
    "WebDiscoveryAdapter",
    "PublicDirectoryAdapter",
    "TechChannelAdapter",
    "LocalCommercialIndexAdapter",
    "AgentReachAdapter",
    "MegaScraperAdapter",
]
