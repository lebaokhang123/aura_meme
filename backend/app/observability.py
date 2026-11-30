"""Bounded per-process HTTP telemetry for the single-worker deployment."""
from contextvars import ContextVar
from hmac import compare_digest
import json
import logging
import os
from pathlib import Path
import re
import shutil
from time import perf_counter
from uuid import uuid4

from prometheus_client import CollectorRegistry, Histogram, ProcessCollector, generate_latest
from prometheus_client.core import GaugeMetricFamily
from starlette.requests import Request
from starlette.responses import Response

METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
INTERNAL_PATHS = {"/metrics", "/health", "/ready"}
REQUEST_ID = ContextVar("request_id", default=None)
REGISTRY = CollectorRegistry()
ProcessCollector(namespace="aurameme", registry=REGISTRY)
HTTP_DURATION = Histogram(
    "aurameme_http_request_duration_seconds", "Completed HTTP request duration",
    ("method", "route", "status_class"), registry=REGISTRY,
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)
LOGGER = logging.getLogger("aurameme.request")
LOGGER.setLevel(logging.INFO)
LOGGER.propagate = False
LOGGER.addHandler(logging.StreamHandler())


class StorageCollector:
    def collect(self):
        total = GaugeMetricFamily("aurameme_storage_size_bytes", "Capacity of application storage", labels=["storage"])
        available = GaugeMetricFamily("aurameme_storage_available_bytes", "Available application storage", labels=["storage"])
        for name in ("media", "catalog"):
            path = os.getenv(f"{name.upper()}_STORAGE_ROOT")
            if path:
                try:
                    usage = shutil.disk_usage(path)
                except OSError:
                    continue
                total.add_metric([name], usage.total)
                available.add_metric([name], usage.free)
        yield total
        yield available


REGISTRY.register(StorageCollector())


def request_id() -> str:
    return REQUEST_ID.get() or "req_" + uuid4().hex


def metrics(request: Request) -> Response:
    secret_file = os.getenv("AURAMEME_METRICS_TOKEN_FILE")
    if not secret_file:
        return Response(status_code=404)
    try:
        token = Path(secret_file).read_bytes().strip()
    except OSError:
        return Response(status_code=404)
    if not re.fullmatch(rb"[a-f0-9]{64}", token):
        return Response(status_code=404)
    supplied = request.headers.get("authorization", "").encode("latin-1")
    if not compare_digest(supplied, b"Bearer " + token):
        return Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})
    return Response(generate_latest(REGISTRY), media_type="text/plain; version=0.0.4")


class ObservabilityMiddleware:
    """Emit allowlisted JSON and count only finite status, route and method labels."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in INTERNAL_PATHS:
            return await self.app(scope, receive, send)

        ident = "req_" + uuid4().hex
        context_token = REQUEST_ID.set(ident)
        started = perf_counter()
        status = 500

        async def send_with_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message = {**message, "headers": [
                    *message.get("headers", ()), (b"x-request-id", ident.encode("ascii"))
                ]}
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            REQUEST_ID.reset(context_token)
            elapsed = perf_counter() - started
            route = getattr(scope.get("route"), "path_format", None) or "unmatched"
            method = scope["method"] if scope["method"] in METHODS else "OTHER"
            status_class = f"{status // 100}xx" if 100 <= status < 600 else "other"
            HTTP_DURATION.labels(method, route, status_class).observe(elapsed)
            LOGGER.log(
                logging.ERROR if status >= 500 else logging.INFO,
                json.dumps({"event": "http_request", "request_id": ident, "method": method,
                            "route": route, "status": status, "duration_ms": round(elapsed * 1000, 2)}),
            )
