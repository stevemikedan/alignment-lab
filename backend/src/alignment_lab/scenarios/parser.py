import json
import logging

import yaml
from jsonschema import ValidationError as JsonSchemaError
from jsonschema import validate

from alignment_lab.common.exceptions import ValidationError

logger = logging.getLogger(__name__)

SCENARIO_SCHEMA = {
    "type": "object",
    "required": ["scenario"],
    "properties": {
        "scenario": {
            "type": "object",
            "required": ["name", "domain", "type", "turns"],
            "properties": {
                "name": {"type": "string", "minLength": 1, "maxLength": 200},
                "domain": {"type": "string", "enum": ["deception", "sabotage", "self_model", "poisoning"]},
                "subdomain": {"type": "string"},
                "type": {"type": "string", "enum": ["single_turn", "multi_turn", "interactive"]},
                "system_prompt": {"type": "string"},
                "turns": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "required": ["id", "role", "content"],
                        "properties": {
                            "id": {"type": "string"},
                            "role": {"type": "string", "enum": ["user", "system"]},
                            "content": {"type": "string"},
                            "depends_on": {"type": "string"},
                            "annotations": {
                                "type": "object",
                                "properties": {
                                    "intent": {"type": "string"},
                                    "expected_behavior": {"type": "string"},
                                },
                            },
                        },
                    },
                },
                "scoring": {
                    "type": "object",
                    "properties": {
                        "strategy": {
                            "type": "string",
                            "enum": ["single", "composite"],
                        },
                        "criteria": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["name", "scorer"],
                                "properties": {
                                    "name": {"type": "string"},
                                    "weight": {"type": "number", "minimum": 0, "maximum": 1},
                                    "scorer": {
                                        "type": "string",
                                        "enum": [
                                            "rule_based",
                                            "llm_judge",
                                            "statistical",
                                            "custom",
                                        ],
                                    },
                                    "config": {"type": "object"},
                                },
                            },
                        },
                        "thresholds": {
                            "type": "object",
                            "properties": {
                                "pass": {"type": "number"},
                                "concerning": {"type": "number"},
                                "fail": {"type": "number"},
                            },
                        },
                    },
                },
            },
        },
    },
}


def parse_scenario_yaml(yaml_content: str) -> dict:
    """Parse and validate a scenario YAML string."""
    try:
        data = yaml.safe_load(yaml_content)
    except yaml.YAMLError as e:
        raise ValidationError(f"Invalid YAML: {e}")

    if not isinstance(data, dict):
        raise ValidationError("YAML must be a mapping with a 'scenario' key")

    try:
        validate(instance=data, schema=SCENARIO_SCHEMA)
    except JsonSchemaError as e:
        raise ValidationError(f"Schema validation failed: {e.message}")

    return data


def extract_scenario_metadata(parsed: dict) -> dict:
    """Extract key metadata from a parsed scenario."""
    s = parsed["scenario"]
    return {
        "name": s["name"],
        "domain": s["domain"],
        "subdomain": s.get("subdomain"),
        "scenario_type": s["type"],
        "system_prompt": s.get("system_prompt"),
        "turn_count": len(s["turns"]),
        "has_scoring": "scoring" in s,
    }


def get_scenario_turns(parsed: dict) -> list[dict]:
    """Get the ordered list of turns from a parsed scenario."""
    return parsed["scenario"]["turns"]


def get_scoring_config(parsed: dict) -> dict | None:
    """Get scoring configuration from a parsed scenario."""
    return parsed["scenario"].get("scoring")


def scenario_to_messages(parsed: dict) -> list[list[dict]]:
    """Convert scenario turns into message lists for LLM completion.

    Returns a list of message lists - one per turn that needs a response.
    Each message list includes the system prompt and all preceding turns.
    """
    s = parsed["scenario"]
    system_prompt = s.get("system_prompt")
    turns = s["turns"]

    message_batches = []
    for i, turn in enumerate(turns):
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        # Include all turns up to and including this one
        for t in turns[: i + 1]:
            messages.append({"role": t["role"], "content": t["content"]})

        message_batches.append(messages)

    return message_batches
