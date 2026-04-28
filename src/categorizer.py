"""Deterministic categorization of family scheduler inputs."""

from typing import Dict, List, Optional


VALID_CATEGORIES = {
    "school", "rsm", "fencing", "birthday", "doctor", "other"
}


def categorize(sender: str, body: str, domain_map: Dict[str, str], keyword_map: Dict[str, List[str]]) -> str:
    """
    Return a category string for the given input.

    Strategy:
    1. Extract domain from sender and check domain_map.
    2. If no match, scan body for keyword_map entries (first match wins).
    3. Fall back to "other".
    """
    category = _match_domain(sender, domain_map)
    if category:
        return category

    category = _match_keywords(body, keyword_map)
    return category or "other"


def _match_domain(sender: str, domain_map: Dict[str, str]) -> Optional[str]:
    sender = sender.lower().strip()
    # Handle "Name <email@domain.com>" format
    if "<" in sender and ">" in sender:
        sender = sender.split("<")[1].rstrip(">").strip()

    domain = sender.split("@")[-1] if "@" in sender else sender

    # Exact match first, then suffix match for subdomains
    if domain in domain_map:
        return domain_map[domain]

    for mapped_domain, category in domain_map.items():
        if domain.endswith("." + mapped_domain):
            return category

    return None


def _match_keywords(body: str, keyword_map: Dict[str, List[str]]) -> Optional[str]:
    body_lower = body.lower()
    for category, keywords in keyword_map.items():
        if any(kw.lower() in body_lower for kw in keywords):
            return category
    return None
