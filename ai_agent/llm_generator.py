"""LLM-based OpenAPI specification generator using Google Gemini.

Takes endpoint summaries and generates valid OpenAPI 3.0.3 YAML.
"""
from __future__ import annotations
import json
import yaml
import google.generativeai as genai
from typing import AsyncGenerator
from backend import config
from backend.models import EndpointSummary


# ── System prompt for OpenAPI generation ──────────────────────────────

_SYSTEM_PROMPT = """You are SwaggerLens, an expert API documentation engineer.
Your job is to generate a complete, valid OpenAPI 3.0.3 specification in YAML format
from a list of API endpoints discovered from application traffic logs.

Rules:
1. Output ONLY valid YAML — no markdown fences, no explanation, just the OpenAPI YAML.
2. Every path must have proper parameters (path params as {paramName} in the path).
3. Include realistic request/response schemas inferred from the endpoint names and sample data.
4. Group endpoints by resource using tags.
5. Include ALL status codes observed in the logs for each endpoint.
6. Add meaningful descriptions for each endpoint.
7. For POST/PUT/PATCH endpoints, include requestBody with a reasonable schema.
8. For all endpoints, include response schemas with realistic field names.
9. Include a components/schemas section with reusable schema definitions.
10. Use descriptive operationId values.

The output must start with:
openapi: '3.0.3'
"""


def _build_prompt(
    endpoints: list[EndpointSummary],
    service_name: str,
    service_description: str,
    base_url: str,
) -> str:
    """Build the user prompt with endpoint data."""
    endpoint_data = []
    for ep in endpoints:
        entry = {
            "method": ep.method,
            "path": ep.normalized_path,
            "hitCount": ep.hit_count,
            "statusCodes": ep.status_codes,
        }
        if ep.avg_response_time_ms:
            entry["avgResponseTimeMs"] = ep.avg_response_time_ms
        if ep.sample_request_bodies:
            entry["sampleRequestBodies"] = ep.sample_request_bodies[:2]
        if ep.sample_response_bodies:
            entry["sampleResponseBodies"] = ep.sample_response_bodies[:2]
        endpoint_data.append(entry)

    return f"""Generate an OpenAPI 3.0.3 specification for the following API service:

Service Name: {service_name}
Description: {service_description}
Base URL: {base_url}

Discovered Endpoints (from traffic logs):
{json.dumps(endpoint_data, indent=2)}

Generate a complete, production-quality OpenAPI 3.0.3 YAML specification.
Include realistic schemas, descriptions, and examples for each endpoint.
Output ONLY the YAML — no markdown, no explanations."""


class LLMGenerator:
    """Generate OpenAPI specs using Google Gemini."""

    def __init__(self, api_key: str | None = None):
        key = api_key or config.GEMINI_API_KEY
        if not key:
            raise ValueError("GEMINI_API_KEY is not set. Please set it in .env file.")
        genai.configure(api_key=key)
        self.model = genai.GenerativeModel(
            model_name=config.GEMINI_MODEL,
            system_instruction=_SYSTEM_PROMPT,
        )

    def generate(
        self,
        endpoints: list[EndpointSummary],
        service_name: str = "my-api",
        service_description: str = "Auto-generated API documentation",
        base_url: str = "http://localhost:8080",
    ) -> str:
        """Generate OpenAPI spec synchronously. Returns YAML string."""
        prompt = _build_prompt(endpoints, service_name, service_description, base_url)
        response = self.model.generate_content(prompt)
        yaml_text = self._clean_yaml(response.text)
        return yaml_text

    async def generate_stream(
        self,
        endpoints: list[EndpointSummary],
        service_name: str = "my-api",
        service_description: str = "Auto-generated API documentation",
        base_url: str = "http://localhost:8080",
    ) -> AsyncGenerator[str, None]:
        """Generate OpenAPI spec with streaming. Yields chunks of YAML."""
        prompt = _build_prompt(endpoints, service_name, service_description, base_url)
        response = self.model.generate_content(prompt, stream=True)

        full_text = ""
        for chunk in response:
            if chunk.text:
                full_text += chunk.text
                yield chunk.text

        # If we got nothing via streaming, try non-streaming
        if not full_text:
            result = self.model.generate_content(prompt)
            yield self._clean_yaml(result.text)

    def _clean_yaml(self, text: str) -> str:
        """Remove markdown code fences and clean up YAML output."""
        text = text.strip()

        # Remove ```yaml ... ``` wrapping
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first line (```yaml) and last line (```)
            if lines[-1].strip() == "```":
                lines = lines[1:-1]
            elif lines[0].startswith("```"):
                lines = lines[1:]
            text = "\n".join(lines)

        # Validate it's parseable YAML
        try:
            yaml.safe_load(text)
        except yaml.YAMLError:
            pass  # Return as-is, validator will catch errors

        return text.strip()

    def yaml_to_json(self, yaml_text: str) -> dict:
        """Convert YAML spec to JSON dict."""
        try:
            return yaml.safe_load(yaml_text) or {}
        except yaml.YAMLError:
            return {}
