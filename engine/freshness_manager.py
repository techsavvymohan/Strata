# -*- coding: utf-8 -*-
"""
Freshness & Lead Return History Manager for LeadFinder AI.
Enforces rotation cooldowns so daily and repeated searches prioritize fresh,
non-repeating leads rather than recycling previously viewed entries.
"""

import time
from typing import Dict, List, Any, Set


class FreshnessManager:
    """
    Tracks recently returned lead signatures and applies cooldown filtering.
    """
    def __init__(self, cooldown_seconds: float = 3600.0 * 24 * 7):  # Default 7 days
        self.cooldown_seconds = cooldown_seconds
        self._returned_history: Dict[str, float] = {}  # signature -> timestamp

    def filter_fresh_leads(self, leads: List[Dict[str, Any]], limit: int = 100) -> List[Dict[str, Any]]:
        """
        Sorts and filters leads, preferring entries that haven't been returned recently.
        """
        now = time.time()
        fresh_leads = []
        cooldown_leads = []

        for lead in leads:
            sig = self._get_signature(lead)
            last_returned = self._returned_history.get(sig, 0)
            if now - last_returned > self.cooldown_seconds:
                fresh_leads.append(lead)
            else:
                cooldown_leads.append(lead)

        # If fresh leads are fewer than limit, backfill with cooldown leads
        combined = fresh_leads + cooldown_leads
        final_selection = combined[:limit]

        # Mark selected leads as returned now
        if len(self._returned_history) > 10000:
            self._returned_history.clear()
        for lead in final_selection:
            sig = self._get_signature(lead)
            self._returned_history[sig] = now

        return final_selection

    def _get_signature(self, lead: Dict[str, Any]) -> str:
        domain = (lead.get("domain") or "").strip().lower()
        phone = (lead.get("phone") or "").strip()
        email = (lead.get("email") or "").strip().lower()
        name = (lead.get("name") or "").strip().lower()
        
        if domain:
            return f"dom:{domain}"
        if email:
            return f"em:{email}"
        if phone:
            return f"ph:{phone}"
        return f"name:{name}"
