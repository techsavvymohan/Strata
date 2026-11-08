# -*- coding: utf-8 -*-
"""
Base classes and interfaces for the Source Adapter Architecture in LeadFinder AI.
Defines CandidateBusiness, SourceCapabilities, SourceHealth, and SourceAdapter base class.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
import time


@dataclass
class CandidateBusiness:
    """
    Standardized candidate business representation discovered by a source adapter.
    """
    name: str
    website: str = ""
    domain: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""
    city: str = ""
    region: str = ""
    postal_code: str = ""
    country_code: str = "US"
    industry: str = ""
    registration_id: str = ""
    source_id: str = ""
    source_url: str = ""
    raw_data: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0


@dataclass
class SourceCapabilities:
    """
    Metadata declaring what data attributes a source adapter actually provides.
    """
    can_discover_companies: bool = True
    provides_website: bool = True
    provides_email: bool = False
    provides_phone: bool = False
    provides_address: bool = True
    provides_industry: bool = True
    provides_coordinates: bool = False
    provides_registration_id: bool = False
    requires_api_key: bool = False
    requires_payment: bool = False  # MUST ALWAYS BE FALSE
    rate_limit_per_minute: int = 60
    license_notes: str = "Public/Open Data"


@dataclass
class SourceHealth:
    """
    Health and performance tracking for a source adapter.
    """
    source_id: str
    status: str = "healthy"  # healthy, degraded, rate_limited, cooldown, disabled
    success_count: int = 0
    failure_count: int = 0
    average_response_time_ms: float = 0.0
    last_success_at: float = 0.0
    last_failure_at: float = 0.0
    cooldown_until: float = 0.0
    last_error: str = ""


class SourceAdapter(ABC):
    """
    Abstract Base Class for all LeadFinder AI Source Adapters.
    """
    def __init__(self, source_id: str, country_codes: List[str], source_type: str = "open_data", enabled: bool = True):
        self.source_id = source_id
        self.country_codes = [c.upper() for c in country_codes]
        self.source_type = source_type
        self.enabled = enabled
        self.health = SourceHealth(source_id=source_id)

    @abstractmethod
    def discover(self, query: str, city: str, country_code: str, limit: int = 50) -> List[CandidateBusiness]:
        """
        Executes candidate discovery for given niche query and location.
        """
        pass

    @abstractmethod
    def get_capabilities(self) -> SourceCapabilities:
        """
        Returns capabilities declaration.
        """
        pass

    def supports_country(self, country_code: str) -> bool:
        """
        Checks if this adapter supports the target country.
        """
        c = (country_code or "").upper()
        return "GLOBAL" in self.country_codes or c in self.country_codes

    def is_available(self) -> bool:
        """
        Checks if source is currently enabled.
        """
        return self.enabled

    def record_success(self, duration_ms: float):
        self.health.success_count += 1
        self.health.failure_count = 0  # Reset failure count on success
        self.health.last_success_at = time.time()
        # Rolling average response time
        if self.health.average_response_time_ms == 0:
            self.health.average_response_time_ms = duration_ms
        else:
            self.health.average_response_time_ms = round((self.health.average_response_time_ms * 0.8) + (duration_ms * 0.2), 1)
        self.health.status = "healthy"

    def record_failure(self, error_msg: str, cooldown_seconds: float = 2.0):
        self.health.failure_count += 1
        self.health.last_failure_at = time.time()
        self.health.last_error = str(error_msg)
        self.health.status = "degraded"
