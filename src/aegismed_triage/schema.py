"""
AegisMed Triage — Lightweight JSON Schema Validator
Validates metadata registries and exports against formal Draft 2020-12 schemas
under schemas/ without requiring third-party schema packages at runtime.
"""

import json
import os
import re
from typing import Any, Dict, List


def _validate_node(data: Any, schema: Dict[str, Any], path: str) -> List[str]:
    errors: List[str] = []
    expected_type = schema.get("type")

    if expected_type == "array":
        if not isinstance(data, list):
            return [f"{path}: expected array, got {type(data).__name__}."]
        min_items = schema.get("minItems")
        if min_items is not None and len(data) < min_items:
            errors.append(f"{path}: expected at least {min_items} items, got {len(data)}.")
        item_schema = schema.get("items", {})
        for idx, item in enumerate(data):
            errors.extend(_validate_node(item, item_schema, f"{path}[{idx}]"))
        return errors

    if expected_type == "object":
        if not isinstance(data, dict):
            return [f"{path}: expected object, got {type(data).__name__}."]
        required = schema.get("required", [])
        for key in required:
            if key not in data:
                errors.append(f"{path}: missing required property '{key}'.")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = set(data.keys()) - set(props.keys())
            for key in sorted(extra):
                errors.append(f"{path}: unexpected property '{key}' (additionalProperties=false).")
        for key, prop_schema in props.items():
            if key in data:
                errors.extend(_validate_node(data[key], prop_schema, f"{path}.{key}"))
        return errors

    if expected_type == "string":
        if not isinstance(data, str):
            return [f"{path}: expected string, got {type(data).__name__}."]
        min_len = schema.get("minLength")
        max_len = schema.get("maxLength")
        if min_len is not None and len(data) < min_len:
            errors.append(f"{path}: string length {len(data)} < minLength {min_len}.")
        if max_len is not None and len(data) > max_len:
            errors.append(f"{path}: string length {len(data)} > maxLength {max_len}.")
        pattern = schema.get("pattern")
        if pattern and not re.match(pattern, data):
            errors.append(f"{path}: value {data!r} does not match pattern '{pattern}'.")
        enum_vals = schema.get("enum")
        if enum_vals is not None and data not in enum_vals:
            errors.append(f"{path}: value {data!r} not in allowed enum {enum_vals}.")
        return errors

    if expected_type == "boolean":
        if not isinstance(data, bool):
            return [f"{path}: expected boolean, got {type(data).__name__}."]
        return errors

    if expected_type == "integer":
        if isinstance(data, bool) or not isinstance(data, int):
            return [f"{path}: expected integer, got {type(data).__name__}."]
        return errors

    if expected_type == "number":
        if isinstance(data, bool) or not isinstance(data, (int, float)):
            return [f"{path}: expected number, got {type(data).__name__}."]
        return errors

    return errors


def validate_against_schema(data: Any, schema_path: str) -> List[str]:
    """Validates parsed JSON data against a schema file and returns a list of errors."""
    if not os.path.exists(schema_path):
        return [f"Schema file not found: {schema_path}"]
    with open(schema_path, "r", encoding="utf-8") as f:
        schema = json.load(f)

    try:
        import jsonschema  # type: ignore[import-untyped]

        validator = jsonschema.Draft202012Validator(schema)
        schema_errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
        if schema_errors:
            return [
                f"$.{'.'.join(str(p) for p in err.path) or '<root>'}: {err.message}"
                for err in schema_errors
            ]
        return []
    except ImportError:
        return _validate_node(data, schema, "$")


def validate_repository_schemas(base_dir: str = ".") -> List[str]:
    """Validates metadata/tasks.json and metadata/phase1_submission.json against schemas/."""
    errors: List[str] = []
    checks = [
        ("metadata/tasks.json", "schemas/task.schema.json"),
        ("metadata/phase1_submission.json", "schemas/phase1_submission.schema.json"),
    ]
    for data_rel, schema_rel in checks:
        data_path = os.path.join(base_dir, data_rel)
        schema_path = os.path.join(base_dir, schema_rel)
        if not os.path.exists(data_path):
            errors.append(f"Data file not found: {data_rel}")
            continue
        with open(data_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        errors.extend(validate_against_schema(data, schema_path))
    return errors
