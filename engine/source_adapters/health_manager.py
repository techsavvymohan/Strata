# -*- coding: utf-8 -*-
"""
Source Health Manager for LeadFinder AI.
Tracks health metrics, manages circuit breakers, and enforces cooldowns across all source adapters.
"""

from typing import Dict, List, Any, Optional
from .base import SourceAdapter, SourceHealth


class SourceHealthManager:
    """
    Central registry and health monitor for source adapters.
    """
    def __init__(self):
        self._adapters: Dict[str, SourceAdapter] = {}

    def register_adapter(self, adapter: SourceAdapter):
        self._adapters[adapter.source_id] = adapter

    def get_adapter(self, source_id: str) -> Optional[SourceAdapter]:
        return self._adapters.get(source_id)

    def get_available_adapters_for_country(self, country_code: str) -> List[SourceAdapter]:
        c = (country_code or "GLOBAL").upper()
        available = []
        for adapter in self._adapters.values():
            if adapter.supports_country(c) and adapter.is_available():
                available.append(adapter)
        return available

    def get_all_health_reports(self) -> Dict[str, Any]:
        """
        Returns structured health dictionary for monitoring and REST API.
        """
        reports = {}
        for s_id, adapter in self._adapters.items():
            caps = adapter.get_capabilities()
            reports[s_id] = {
                "source_id": s_id,
                "source_type": adapter.source_type,
                "enabled": adapter.enabled,
                "status": adapter.health.status,
                "countries": adapter.country_codes,
                "success_count": adapter.health.success_count,
                "failure_count": adapter.health.failure_count,
                "avg_response_time_ms": adapter.health.average_response_time_ms,
                "last_error": adapter.health.last_error,
                "capabilities": {
                    "can_discover_companies": caps.can_discover_companies,
                    "provides_website": caps.provides_website,
                    "provides_email": caps.provides_email,
                    "provides_phone": caps.provides_phone,
                    "provides_address": caps.provides_address,
                    "provides_registration_id": caps.provides_registration_id,
                    "license_notes": caps.license_notes
                }
            }
        return reports
