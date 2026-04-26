"""Pydantic models for SwaggerLens data flow."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class LogEntry(BaseModel):
    """Single parsed log entry."""
    timestamp: Optional[str] = None
    method: str = "GET"
    path: str = "/"
    status_code: int = 200
    response_size: Optional[int] = None
    response_time_ms: Optional[float] = None
    user_agent: Optional[str] = None
    ip: Optional[str] = None
    request_body: Optional[dict] = None
    response_body: Optional[dict] = None
    raw_line: Optional[str] = None


class EndpointSummary(BaseModel):
    """Aggregated info for a single API endpoint."""
    method: str
    path: str
    normalized_path: str
    hit_count: int = 0
    status_codes: dict[int, int] = Field(default_factory=dict)  # code → count
    avg_response_time_ms: Optional[float] = None
    sample_request_bodies: list[dict] = Field(default_factory=list)
    sample_response_bodies: list[dict] = Field(default_factory=list)


class ParseResult(BaseModel):
    """Result of log parsing + normalization."""
    total_lines: int = 0
    parsed_lines: int = 0
    detected_format: str = "unknown"
    endpoints: list[EndpointSummary] = Field(default_factory=list)


class GenerationRequest(BaseModel):
    """Request to generate OpenAPI spec."""
    service_name: str = "my-api"
    service_description: str = "Auto-generated API documentation"
    base_url: str = "http://localhost:8080"
    endpoints: list[EndpointSummary] = Field(default_factory=list)


class GenerationResult(BaseModel):
    """Result of OpenAPI spec generation."""
    spec_yaml: str = ""
    spec_json: dict = Field(default_factory=dict)
    is_valid: bool = False
    validation_errors: list[str] = Field(default_factory=list)
    confidence_score: float = 0.0
    spec_id: Optional[str] = None
    spec_url: Optional[str] = None


class OpenMetadataStatus(BaseModel):
    """Status of OpenMetadata operations."""
    connected: bool = False
    server_version: Optional[str] = None
    service_name: Optional[str] = None
    service_id: Optional[str] = None
    ingestion_status: Optional[str] = None
    error: Optional[str] = None
    api_collections_count: int = 0
    api_endpoints_count: int = 0
