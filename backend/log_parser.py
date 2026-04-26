"""Multi-format log parser for SwaggerLens.

Supports: Nginx, Apache, Spring Boot, Express/Morgan, generic JSON logs.
Auto-detects format from content.
"""
from __future__ import annotations
import json
import re
from typing import Optional
from backend.models import LogEntry

# ── Regex patterns for common log formats ──────────────────────────────────

# Nginx / Apache combined:  IP - user [time] "METHOD /path HTTP/x" status size "ref" "ua"
_COMBINED_RE = re.compile(
    r'(?P<ip>\S+)\s+\S+\s+(?P<user>\S+)\s+'
    r'\[(?P<time>[^\]]+)\]\s+'
    r'"(?P<method>[A-Z]+)\s+(?P<path>\S+)\s+\S+"\s+'
    r'(?P<status>\d{3})\s+(?P<size>\S+)'
    r'(?:\s+"(?P<referrer>[^"]*)"\s+"(?P<ua>[^"]*)")?'
)

# Spring Boot default:  timestamp INFO ... : METHOD /path status time_ms
_SPRING_RE = re.compile(
    r'(?P<time>\d{4}-\d{2}-\d{2}[\sT][\d:.,]+)\s+\S+\s+\d+\s+---\s+.*?\s*:\s*'
    r'(?P<method>[A-Z]+)\s+(?P<path>\S+)\s+(?P<status>\d{3})\s*(?:in\s+(?P<duration>\d+)ms)?'
)

# Simple request log:  METHOD /path status [duration]
_SIMPLE_RE = re.compile(
    r'(?P<method>GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s+'
    r'(?P<path>\S+)\s+(?P<status>\d{3})'
    r'(?:\s+(?P<duration>[\d.]+)\s*ms)?'
)

# Express morgan combined (same as nginx combined)
_MORGAN_RE = _COMBINED_RE


class LogParser:
    """Parse application logs into structured LogEntry objects."""

    SUPPORTED_FORMATS = ["nginx", "apache", "springboot", "express", "json", "simple"]

    def parse_text(self, text: str, force_format: Optional[str] = None) -> tuple[list[LogEntry], str]:
        """Parse log text, return (entries, detected_format)."""
        lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
        if not lines:
            return [], "empty"

        fmt = force_format or self._detect_format(lines)
        entries: list[LogEntry] = []

        for line in lines:
            entry = self._parse_line(line, fmt)
            if entry:
                entries.append(entry)

        return entries, fmt

    def parse_file(self, filepath: str, force_format: Optional[str] = None) -> tuple[list[LogEntry], str]:
        """Parse a log file."""
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        return self.parse_text(text, force_format)

    # ── Format detection ───────────────────────────────────────────────

    def _detect_format(self, lines: list[str]) -> str:
        """Auto-detect log format from first few lines."""
        sample = lines[:10]

        # Check JSON first
        json_count = 0
        for line in sample:
            try:
                json.loads(line)
                json_count += 1
            except (json.JSONDecodeError, ValueError):
                pass
        if json_count > len(sample) * 0.5:
            return "json"

        # Check combined (nginx/apache/express)
        combined_count = sum(1 for l in sample if _COMBINED_RE.match(l))
        if combined_count > len(sample) * 0.3:
            return "nginx"

        # Check Spring Boot
        spring_count = sum(1 for l in sample if _SPRING_RE.search(l))
        if spring_count > len(sample) * 0.3:
            return "springboot"

        # Check simple format
        simple_count = sum(1 for l in sample if _SIMPLE_RE.match(l))
        if simple_count > len(sample) * 0.3:
            return "simple"

        # Fallback: try combined then simple
        return "nginx"

    # ── Line parsing ───────────────────────────────────────────────────

    def _parse_line(self, line: str, fmt: str) -> Optional[LogEntry]:
        """Parse a single log line according to detected format."""
        try:
            if fmt == "json":
                return self._parse_json(line)
            elif fmt in ("nginx", "apache", "express"):
                return self._parse_combined(line)
            elif fmt == "springboot":
                return self._parse_spring(line)
            elif fmt == "simple":
                return self._parse_simple(line)
            else:
                return self._parse_combined(line) or self._parse_simple(line)
        except Exception:
            return None

    def _parse_json(self, line: str) -> Optional[LogEntry]:
        """Parse a JSON-formatted log line."""
        try:
            data = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            return None

        # Support various JSON key conventions
        method = (
            data.get("method")
            or data.get("http_method")
            or data.get("request_method")
            or data.get("verb")
            or "GET"
        )
        path = (
            data.get("path")
            or data.get("url")
            or data.get("uri")
            or data.get("request_uri")
            or data.get("request_url")
            or data.get("endpoint")
            or "/"
        )
        status = int(
            data.get("status")
            or data.get("status_code")
            or data.get("response_code")
            or data.get("http_status")
            or 200
        )

        # Clean path: remove query string
        if "?" in path:
            path = path.split("?")[0]

        return LogEntry(
            timestamp=str(data.get("timestamp") or data.get("@timestamp") or data.get("time") or ""),
            method=method.upper(),
            path=path,
            status_code=status,
            response_size=_safe_int(data.get("response_size") or data.get("bytes") or data.get("body_bytes_sent")),
            response_time_ms=_safe_float(data.get("response_time") or data.get("duration") or data.get("latency")),
            user_agent=data.get("user_agent") or data.get("http_user_agent"),
            ip=data.get("ip") or data.get("remote_addr") or data.get("client_ip"),
            request_body=data.get("request_body") if isinstance(data.get("request_body"), dict) else None,
            response_body=data.get("response_body") if isinstance(data.get("response_body"), dict) else None,
            raw_line=line,
        )

    def _parse_combined(self, line: str) -> Optional[LogEntry]:
        """Parse nginx/apache/express combined format."""
        m = _COMBINED_RE.match(line)
        if not m:
            return None

        path = m.group("path")
        if "?" in path:
            path = path.split("?")[0]

        return LogEntry(
            timestamp=m.group("time"),
            method=m.group("method").upper(),
            path=path,
            status_code=int(m.group("status")),
            response_size=_safe_int(m.group("size")),
            user_agent=m.group("ua") if m.group("ua") else None,
            ip=m.group("ip"),
            raw_line=line,
        )

    def _parse_spring(self, line: str) -> Optional[LogEntry]:
        """Parse Spring Boot log line."""
        m = _SPRING_RE.search(line)
        if not m:
            return None

        path = m.group("path")
        if "?" in path:
            path = path.split("?")[0]

        return LogEntry(
            timestamp=m.group("time"),
            method=m.group("method").upper(),
            path=path,
            status_code=int(m.group("status")),
            response_time_ms=_safe_float(m.group("duration")),
            raw_line=line,
        )

    def _parse_simple(self, line: str) -> Optional[LogEntry]:
        """Parse simple 'METHOD /path STATUS' format."""
        m = _SIMPLE_RE.search(line)
        if not m:
            return None

        path = m.group("path")
        if "?" in path:
            path = path.split("?")[0]

        return LogEntry(
            method=m.group("method").upper(),
            path=path,
            status_code=int(m.group("status")),
            response_time_ms=_safe_float(m.group("duration")),
            raw_line=line,
        )


# ── Helpers ────────────────────────────────────────────────────────────

def _safe_int(val) -> Optional[int]:
    if val is None or val == "-":
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _safe_float(val) -> Optional[float]:
    if val is None or val == "-":
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None
