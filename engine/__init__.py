import os
import sys

# Ensure agent_reach_repo is in sys.path for direct imports
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENT_REACH_PATH = os.path.join(PROJECT_ROOT, "agent_reach_repo")
if os.path.isdir(AGENT_REACH_PATH) and AGENT_REACH_PATH not in sys.path:
    sys.path.insert(0, AGENT_REACH_PATH)

from . import http_client
from .country_intelligence import COUNTRY_CONFIGS, get_country_config, get_localized_synonyms
from .orchestrator import LeadFinderOrchestrator
from .source_adapters import GLOBAL_HEALTH_MANAGER
from .normalization import normalize_phone, normalize_email, normalize_domain, clean_company_name
from .deduplication import DeduplicationPool
from .country_validator import is_country_match, evaluate_country_confidence
from .website_crawler import TargetedWebsiteCrawler, verify_email_dns_mx
from .pdf_exporter import generate_leads_pdf
from .obscura_bridge import GLOBAL_OBSCURA, ObscuraStealthEngine

# Global singleton orchestrator
GLOBAL_ORCHESTRATOR = LeadFinderOrchestrator()

__all__ = [
    "COUNTRY_CONFIGS",
    "get_country_config",
    "get_localized_synonyms",
    "LeadFinderOrchestrator",
    "GLOBAL_ORCHESTRATOR",
    "GLOBAL_HEALTH_MANAGER",
    "normalize_phone",
    "normalize_email",
    "normalize_domain",
    "clean_company_name",
    "DeduplicationPool",
    "is_country_match",
    "evaluate_country_confidence",
    "TargetedWebsiteCrawler",
    "verify_email_dns_mx",
    "generate_leads_pdf",
    "GLOBAL_OBSCURA",
    "ObscuraStealthEngine",
]

