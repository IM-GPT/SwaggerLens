"""URL path normalizer for SwaggerLens.

Converts concrete URL paths to OpenAPI-style parameterized paths:
  /api/users/123         → /api/users/{userId}
  /api/orders/abc-def-..  → /api/orders/{orderId}
"""
from __future__ import annotations
import re
from collections import defaultdict
from typing import Optional
from backend.models import LogEntry, EndpointSummary

# ── Patterns to detect dynamic segments ────────────────────────────────

_UUID_RE = re.compile(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.IGNORECASE
)
_NUMERIC_RE = re.compile(r'^\d+$')
_HEX_ID_RE = re.compile(r'^[0-9a-f]{16,}$', re.IGNORECASE)
_EMAIL_RE = re.compile(r'^[^@]+@[^@]+\.[^@]+$')
_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_SLUG_WITH_NUMBERS_RE = re.compile(r'^[a-z0-9]+-[a-z0-9]+-[a-z0-9]+', re.IGNORECASE)

# Context-aware parameter naming based on preceding segment
_SEGMENT_PARAM_MAP = {
    "users": "userId",
    "user": "userId",
    "accounts": "accountId",
    "account": "accountId",
    "orders": "orderId",
    "order": "orderId",
    "products": "productId",
    "product": "productId",
    "items": "itemId",
    "item": "itemId",
    "posts": "postId",
    "post": "postId",
    "comments": "commentId",
    "comment": "commentId",
    "categories": "categoryId",
    "category": "categoryId",
    "payments": "paymentId",
    "payment": "paymentId",
    "invoices": "invoiceId",
    "invoice": "invoiceId",
    "merchants": "merchantId",
    "merchant": "merchantId",
    "customers": "customerId",
    "customer": "customerId",
    "sessions": "sessionId",
    "session": "sessionId",
    "transactions": "transactionId",
    "files": "fileId",
    "documents": "documentId",
    "messages": "messageId",
    "notifications": "notificationId",
    "reviews": "reviewId",
    "tags": "tagId",
    "roles": "roleId",
    "teams": "teamId",
    "projects": "projectId",
    "tasks": "taskId",
}


class PathNormalizer:
    """Normalize URL paths and aggregate endpoints."""

    def normalize_path(self, path: str) -> str:
        """Convert a concrete path to a parameterized OpenAPI path."""
        if not path or path == "/":
            return "/"

        segments = path.strip("/").split("/")
        normalized: list[str] = []
        prev_segment: Optional[str] = None

        for seg in segments:
            if self._is_dynamic(seg):
                param_name = self._get_param_name(prev_segment)
                normalized.append(f"{{{param_name}}}")
            else:
                normalized.append(seg)
                prev_segment = seg.lower()

        return "/" + "/".join(normalized)

    def aggregate(self, entries: list[LogEntry]) -> list[EndpointSummary]:
        """Aggregate log entries into endpoint summaries."""
        groups: dict[str, dict] = defaultdict(lambda: {
            "original_paths": set(),
            "status_codes": defaultdict(int),
            "response_times": [],
            "request_bodies": [],
            "response_bodies": [],
            "count": 0,
        })

        for entry in entries:
            # Skip non-API paths (static assets, health checks, etc.)
            if self._should_skip(entry.path):
                continue

            normalized = self.normalize_path(entry.path)
            key = f"{entry.method}|{normalized}"
            g = groups[key]
            g["original_paths"].add(entry.path)
            g["status_codes"][entry.status_code] += 1
            g["count"] += 1
            if entry.response_time_ms is not None:
                g["response_times"].append(entry.response_time_ms)
            if entry.request_body and len(g["request_bodies"]) < 3:
                g["request_bodies"].append(entry.request_body)
            if entry.response_body and len(g["response_bodies"]) < 3:
                g["response_bodies"].append(entry.response_body)

        summaries: list[EndpointSummary] = []
        for key, g in sorted(groups.items(), key=lambda x: -x[1]["count"]):
            method, normalized_path = key.split("|", 1)
            avg_time = (
                sum(g["response_times"]) / len(g["response_times"])
                if g["response_times"] else None
            )
            summaries.append(EndpointSummary(
                method=method,
                path=next(iter(g["original_paths"])),
                normalized_path=normalized_path,
                hit_count=g["count"],
                status_codes=dict(g["status_codes"]),
                avg_response_time_ms=round(avg_time, 2) if avg_time else None,
                sample_request_bodies=g["request_bodies"],
                sample_response_bodies=g["response_bodies"],
            ))

        return summaries

    # ── Private helpers ────────────────────────────────────────────────

    def _is_dynamic(self, segment: str) -> bool:
        """Determine if a URL segment is a dynamic parameter value."""
        if not segment:
            return False
        if _UUID_RE.match(segment):
            return True
        if _NUMERIC_RE.match(segment):
            return True
        if _HEX_ID_RE.match(segment):
            return True
        if _EMAIL_RE.match(segment):
            return True
        if _DATE_RE.match(segment):
            return True
        return False

    def _get_param_name(self, prev_segment: Optional[str]) -> str:
        """Get a meaningful parameter name based on preceding path segment."""
        if prev_segment and prev_segment in _SEGMENT_PARAM_MAP:
            return _SEGMENT_PARAM_MAP[prev_segment]
        return "id"

    def _should_skip(self, path: str) -> bool:
        """Skip non-API paths."""
        skip_prefixes = ("/static/", "/assets/", "/favicon", "/robots.txt", "/sitemap")
        skip_extensions = (".css", ".js", ".png", ".jpg", ".gif", ".ico", ".svg", ".woff", ".woff2", ".ttf", ".map")

        path_lower = path.lower()
        if any(path_lower.startswith(p) for p in skip_prefixes):
            return True
        if any(path_lower.endswith(e) for e in skip_extensions):
            return True
        return False
