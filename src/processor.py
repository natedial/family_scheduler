"""
Entry point for the family scheduler pipeline.

Expected input (JSON string or dict):
{
    "metadata": {
        "sender": "someone@school.org",
        "subject": "Spring Concert May 15",
        "date": "2026-04-28"
    },
    "body": "Dear parents, ..."
}

Returns:
{
    "id": "<sha256_hex>",
    "success": true | false,
    "error": "<message if success is false>"
}
"""

import json
import logging
import sys
from pathlib import Path
from typing import Dict, Union

import yaml

from analyzer import Analyzer
from categorizer import categorize
from database import Database, _hash_body
from llm import resolve_llm_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).parent.parent / "config" / "config.yaml"


def _load_config() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def _build_domain_map(domain_categories: dict) -> Dict[str, str]:
    """Invert {category: [domain, ...]} → {domain: category}."""
    flat = {}
    for category, domains in domain_categories.items():
        if isinstance(domains, list):
            for domain in domains:
                flat[domain] = category
        else:
            # Support legacy flat format: {domain: category}
            flat[category] = domains
    return flat


def _build_analyzer(llm_config: dict) -> Analyzer:
    return Analyzer(resolve_llm_settings(llm_config))


def process(input_data: Union[dict, str]) -> dict:
    if isinstance(input_data, str):
        input_data = json.loads(input_data)

    metadata = input_data.get("metadata", {})
    body = input_data.get("body", "")
    sender = metadata.get("sender", "")
    subject = metadata.get("subject", "")
    date = metadata.get("date", "")

    config = _load_config()
    db = Database()

    if db.is_processed(body):
        logger.info("Duplicate item — already processed.")
        return {"id": _hash_body(body), "success": True, "duplicate": True}

    domain_map = _build_domain_map(config.get("domain_categories", {}))
    keyword_map = config.get("keyword_categories", {})
    category = categorize(sender, body, domain_map, keyword_map)
    logger.info(f"Category: {category}")

    try:
        analyzer = _build_analyzer(config.get("llm", {}))
    except (EnvironmentError, ImportError, ValueError) as e:
        return {"id": None, "success": False, "error": str(e)}

    try:
        result = analyzer.analyze(
            body=body,
            category=category,
            sender=sender,
            subject=subject,
            date=date,
        )
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return {"id": None, "success": False, "error": str(e)}

    analysis_dict = result.to_dict()
    analysis_dict["category"] = category

    try:
        message_id = db.save(
            body=body,
            sender=sender,
            subject=subject,
            input_date=date,
            category=category,
            analysis_result=analysis_dict,
        )
    except Exception as e:
        logger.error(f"Database save failed: {e}")
        return {"id": None, "success": False, "error": str(e)}

    return {"id": message_id, "success": True}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python processor.py '<json_input>'", file=sys.stderr)
        sys.exit(1)

    output = process(sys.argv[1])
    print(json.dumps(output))
