"""Elasticsearch log reader for SwaggerLens.

Reads JSON-formatted API logs from Elasticsearch indices.
Falls back gracefully when ES is not available.
"""
from __future__ import annotations
import httpx
from typing import Optional
from backend import config


class ESReader:
    """Read API logs from Elasticsearch."""

    def __init__(
        self,
        host: Optional[str] = None,
        index: Optional[str] = None,
    ):
        self.host = (host or config.ELASTICSEARCH_HOST).rstrip("/")
        self.index = index or config.ELASTICSEARCH_INDEX

    async def health_check(self) -> dict:
        """Check Elasticsearch connectivity."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.host}/_cluster/health")
                if resp.status_code == 200:
                    data = resp.json()
                    return {
                        "connected": True,
                        "cluster_name": data.get("cluster_name"),
                        "status": data.get("status"),
                        "number_of_nodes": data.get("number_of_nodes"),
                    }
                return {"connected": False, "error": f"HTTP {resp.status_code}"}
        except Exception as e:
            return {"connected": False, "error": str(e)}

    async def list_indices(self, pattern: Optional[str] = None) -> list[dict]:
        """List available indices matching pattern."""
        pat = pattern or self.index
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{self.host}/_cat/indices/{pat}",
                    params={"format": "json", "h": "index,docs.count,store.size,status"},
                )
                if resp.status_code == 200:
                    return resp.json()
                return []
        except Exception:
            return []

    async def fetch_logs(
        self,
        index: Optional[str] = None,
        size: int = 500,
        query: Optional[dict] = None,
    ) -> list[dict]:
        """Fetch log documents from Elasticsearch.

        Args:
            index: Index name/pattern to query
            size: Max number of documents to fetch
            query: Optional ES query body, defaults to match_all

        Returns:
            List of log document dicts (the _source fields)
        """
        idx = index or self.index
        body = query or {"query": {"match_all": {}}, "size": size, "sort": [{"@timestamp": {"order": "desc", "unmapped_type": "date"}}]}

        if "size" not in body:
            body["size"] = size

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.host}/{idx}/_search",
                    json=body,
                    headers={"Content-Type": "application/json"},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    hits = data.get("hits", {}).get("hits", [])
                    return [hit["_source"] for hit in hits]
                return []
        except Exception:
            return []

    async def fetch_logs_as_text(
        self,
        index: Optional[str] = None,
        size: int = 500,
    ) -> str:
        """Fetch logs and convert each to a JSON line (for the log parser)."""
        import json
        docs = await self.fetch_logs(index, size)
        lines = []
        for doc in docs:
            lines.append(json.dumps(doc, default=str))
        return "\n".join(lines)
