"""FastAPI entry point. Run with: uvicorn app.main:app --reload"""

import logging
import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import ai, audit, auth, health, kb, metrics, notifications, similar, tickets
from app.config import get_settings
from app.logging_config import configure_logging, request_id_var
from app.metrics import HTTP_LATENCY, HTTP_REQUESTS

settings = get_settings()
configure_logging(settings.log_level, settings.log_format)

request_logger = logging.getLogger("app.request")

REQUEST_ID_HEADER = "X-Request-ID"
# A caller's own request id is kept only if it is short and safe to log.
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
# Polled every few seconds by Docker and Prometheus; logged at DEBUG so they don't drown
# out real traffic.
_QUIET_ROUTES = {"/health", "/metrics"}

app = FastAPI(
    title=settings.app_name,
    description="AI-Powered Enterprise IT Service Management Platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[REQUEST_ID_HEADER],
)


@app.middleware("http")
async def observe_request(request: Request, call_next):
    """Give each request an id, then log it and record its count and latency."""
    incoming = request.headers.get(REQUEST_ID_HEADER, "")
    request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
    token = request_id_var.set(request_id)
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
    finally:
        elapsed = time.perf_counter() - start
        # The route template (/tickets/{ticket_id}), never the raw path, keeps the number of
        # metric series small. Paths that match no route share one label.
        route = getattr(request.scope.get("route"), "path", "unmatched")
        HTTP_REQUESTS.labels(request.method, route, str(status)).inc()
        HTTP_LATENCY.labels(request.method, route).observe(elapsed)
        request_logger.log(
            logging.DEBUG if route in _QUIET_ROUTES else logging.INFO,
            "%s %s %d",
            request.method,
            route,
            status,
            extra={
                "method": request.method,
                "route": route,
                "status": status,
                "duration_ms": round(elapsed * 1000, 1),
            },
        )
        request_id_var.reset(token)


app.include_router(health.router)
app.include_router(metrics.router)
app.include_router(auth.router)
app.include_router(similar.router)  # before tickets: /tickets/similar
app.include_router(tickets.router)
app.include_router(ai.router)
app.include_router(kb.router)
app.include_router(notifications.router)
app.include_router(audit.router)
