"""OpenAPI specification validator and auto-repairer for SwaggerLens."""
from __future__ import annotations
import yaml
from openapi_spec_validator import validate


def validate_spec(spec, **kwargs):
    """Validate an OpenAPI spec.

    Args:
        spec: OpenAPI spec as dict or YAML string

    Returns:
        dict with keys: valid (bool), errors (list[str]), spec (dict)
    """
    # Parse YAML string if needed
    if isinstance(spec, str):
        try:
            spec = yaml.safe_load(spec)
        except yaml.YAMLError as e:
            return {"valid": False, "errors": [f"YAML parse error: {e}"], "spec": {}}

    if not isinstance(spec, dict):
        return {"valid": False, "errors": ["Spec is not a valid dict/object"], "spec": {}}

    # Auto-repair common issues
    spec = _auto_repair(spec)

    # Validate
    errors = []
    try:
        validate(spec)
    except Exception as e:
        error_msg = str(e).split("\n")[0] if str(e) else "Unknown validation error"
        errors.append(error_msg)

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "spec": spec,
    }


def _auto_repair(spec: dict) -> dict:
    """Fix common LLM-generated spec issues."""
    # Ensure required top-level fields
    if "openapi" not in spec:
        spec["openapi"] = "3.0.3"

    if "info" not in spec:
        spec["info"] = {}
    if "title" not in spec["info"]:
        spec["info"]["title"] = "Auto-generated API"
    if "version" not in spec["info"]:
        spec["info"]["version"] = "1.0.0"

    if "paths" not in spec:
        spec["paths"] = {}

    # Fix paths: ensure all path params have matching parameter definitions
    for path, methods in spec.get("paths", {}).items():
        if not isinstance(methods, dict):
            continue
        # Extract path parameters from the path template
        import re
        path_params = re.findall(r'\{(\w+)\}', path)

        for method, operation in methods.items():
            if method.startswith("x-") or method == "parameters":
                continue
            if not isinstance(operation, dict):
                continue

            # Ensure parameters list exists and includes all path params
            params = operation.get("parameters", [])
            existing_param_names = {
                p.get("name") for p in params
                if isinstance(p, dict) and p.get("in") == "path"
            }

            for param_name in path_params:
                if param_name not in existing_param_names:
                    params.append({
                        "name": param_name,
                        "in": "path",
                        "required": True,
                        "schema": {"type": "string"},
                        "description": f"The {param_name} parameter",
                    })

            if params:
                operation["parameters"] = params

            # Ensure responses exist
            if "responses" not in operation:
                operation["responses"] = {
                    "200": {"description": "Successful response"},
                }

    return spec


def spec_to_yaml(spec: dict) -> str:
    """Convert spec dict to clean YAML string."""
    return yaml.dump(spec, default_flow_style=False, sort_keys=False, allow_unicode=True)


def spec_to_json(spec: dict) -> dict:
    """Ensure spec is a clean JSON-serializable dict."""
    # Round-trip through YAML to clean up any non-serializable types
    yaml_str = yaml.dump(spec, default_flow_style=False)
    return yaml.safe_load(yaml_str) or {}
