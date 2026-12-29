"""Local threat-intelligence store. New rules stay inactive until a human reviews them."""

from __future__ import annotations

import json
from pathlib import Path

INTEL_PATH = Path(__file__).resolve().parent / "knowledge" / "threat_intel.json"


def load_intel() -> dict:
    return json.loads(INTEL_PATH.read_text(encoding="utf-8"))


def reviewed_sources() -> list[dict]:
    intel = load_intel()
    return [source for source in intel["sources"] if source.get("status") == "reviewed"]


def pending_rules() -> list[dict]:
    return [rule for rule in load_intel()["pending_rules"] if rule.get("status") != "reviewed"]


def active_detection_rules() -> list[dict]:
    """Only human-reviewed rules may enter the detection knowledge base."""
    return [rule for rule in load_intel()["pending_rules"] if rule.get("status") == "reviewed"]


def company_blacklist() -> list[str]:
    """Unverified reports must never blacklist a company."""
    intel = load_intel()
    if intel.get("auto_blacklist_companies"):
        raise RuntimeError("Automatic company blacklisting is disabled.")
    return []
