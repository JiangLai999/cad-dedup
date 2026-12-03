# -*- coding: utf-8 -*-
"""Prometheus metrics."""
from __future__ import annotations

from prometheus_client import Counter, Histogram

HTTP_REQUESTS = Counter(
    "cad_http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
HTTP_LATENCY = Histogram(
    "cad_http_request_seconds", "HTTP request latency", ["method", "path"]
)
SEARCH_TOTAL = Counter("cad_search_total", "Total similarity search executions")
