"""HTTP surface: webhook receivers plus read endpoints for the CRM and human queues.

Run: uvicorn leadflow.api:app --reload
"""
import logging
from collections import Counter
from pathlib import Path
from typing import Any, Dict

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

from leadflow.auth import api_key_ok, verify_signature
from leadflow.config import Settings
from leadflow.delivery import retry_failed
from leadflow.factory import build_pipeline
from leadflow.models import LeadStatus
from leadflow.normalize import PayloadError
from leadflow.ratelimit import RateLimiter
from leadflow.tracing import configure_logging

logger = logging.getLogger("leadflow.api")
DASHBOARD_HTML = Path(__file__).resolve().parent / "static" / "dashboard.html"
app = FastAPI(title="Leadflow", version="0.1.0")
settings = Settings.from_env()
configure_logging(json_logs=settings.log_json)
pipeline = build_pipeline(settings)
limiter = RateLimiter(settings.rate_limit_per_minute)
SOURCES = ("instagram", "website")


def _require_auth_configured(config: Settings) -> None:
    """With LEADFLOW_REQUIRE_AUTH=1, a deployment missing any secret must not start."""
    required = {
        "LEADFLOW_ADMIN_API_KEY": config.admin_api_key,
        "META_APP_SECRET": config.meta_app_secret,
        "META_VERIFY_TOKEN": config.meta_verify_token,
        "WEBSITE_WEBHOOK_SECRET": config.website_webhook_secret,
    }
    missing = [name for name, value in required.items() if not value]
    if config.require_auth and missing:
        raise RuntimeError("LEADFLOW_REQUIRE_AUTH is set but these are missing: " + ", ".join(missing))


_require_auth_configured(settings)
if not (settings.admin_api_key or settings.meta_app_secret or settings.website_webhook_secret):
    logger.warning("Leadflow is running without authentication; set the admin key and webhook secrets before exposing it")


def admin_key(x_api_key: str = Header(None)) -> None:
    webhook_auth_on = bool(settings.meta_app_secret or settings.website_webhook_secret or settings.meta_verify_token)
    if webhook_auth_on and not settings.admin_api_key:
        raise HTTPException(status_code=401, detail="admin endpoints are disabled until LEADFLOW_ADMIN_API_KEY is set")
    if not api_key_ok(settings.admin_api_key, x_api_key):
        raise HTTPException(status_code=401, detail="invalid or missing X-API-Key")


def _client_id(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limited(request: Request) -> None:
    if not limiter.allow(_client_id(request)):
        raise HTTPException(status_code=429, detail="rate limit exceeded")


async def _check_signature(request: Request, secret: str, header: str) -> None:
    if secret and not verify_signature(secret, await request.body(), request.headers.get(header)):
        raise HTTPException(status_code=401, detail="invalid or missing webhook signature")


async def instagram_signature(request: Request) -> None:
    await _check_signature(request, settings.meta_app_secret, "X-Hub-Signature-256")


async def website_signature(request: Request) -> None:
    await _check_signature(request, settings.website_webhook_secret, "X-Leadflow-Signature")


def _ingest(source: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    try:
        results = pipeline.process(source, payload)
    except PayloadError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"success": True, "data": [r.model_dump() for r in results], "error": None}


@app.get("/health")
def health() -> Dict[str, Any]:
    auth = {"admin": bool(settings.admin_api_key), "instagram": bool(settings.meta_app_secret),
            "website": bool(settings.website_webhook_secret)}
    return {"status": "ok", "extractor": getattr(pipeline.extractor, "name", "unknown"), "auth": auth}


@app.get("/webhooks/instagram", response_class=PlainTextResponse)
def instagram_verify(mode: str = Query(None, alias="hub.mode"), token: str = Query(None, alias="hub.verify_token"),
                     challenge: str = Query("", alias="hub.challenge")) -> str:
    expected = settings.meta_verify_token
    if mode != "subscribe" or not expected or not api_key_ok(expected, token) or not token:
        raise HTTPException(status_code=403, detail="verification failed")
    return challenge


@app.post("/webhooks/instagram", dependencies=[Depends(rate_limited), Depends(instagram_signature)])
def instagram_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _ingest("instagram", payload)


@app.post("/webhooks/website", dependencies=[Depends(rate_limited), Depends(website_signature)])
def website_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _ingest("website", payload)


@app.post("/simulate/{source}", dependencies=[Depends(admin_key)])
def simulate(source: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Operator-only entry used by the dashboard simulator; skips webhook signatures, needs the admin key."""
    if source not in SOURCES:
        raise HTTPException(status_code=404, detail="unknown source")
    return _ingest(source, payload)


@app.get("/leads", dependencies=[Depends(admin_key)])
def list_leads(status: str = None) -> Dict[str, Any]:
    try:
        wanted = LeadStatus(status) if status else None
    except ValueError:
        raise HTTPException(status_code=422, detail="unknown status")
    leads = [lead.model_dump() for lead in pipeline.repo.list_leads(wanted)]
    return {"success": True, "data": leads, "error": None, "meta": {"total": len(leads)}}


@app.get("/leads/{lead_id}", dependencies=[Depends(admin_key)])
def get_lead(lead_id: str) -> Dict[str, Any]:
    lead = pipeline.repo.get_lead(lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="lead not found")
    data = {
        "lead": lead.model_dump(),
        "activities": pipeline.repo.activities(lead_id),
        "outbox": pipeline.repo.outbox(lead_id),
    }
    return {"success": True, "data": data, "error": None}


@app.get("/queues/human", dependencies=[Depends(admin_key)])
def human_queue() -> Dict[str, Any]:
    leads = [lead.model_dump() for lead in pipeline.repo.list_leads(LeadStatus.HANDED_OVER)]
    return {"success": True, "data": leads, "error": None}


@app.get("/queues/errors", dependencies=[Depends(admin_key)])
def error_queue() -> Dict[str, Any]:
    return {"success": True, "data": pipeline.repo.errors(), "error": None}


@app.post("/jobs/finalize-unanswered", dependencies=[Depends(admin_key)])
def finalize_unanswered() -> Dict[str, Any]:
    results = pipeline.finalize_unanswered()
    return {"success": True, "data": [r.model_dump() for r in results], "error": None}


@app.post("/jobs/retry-deliveries", dependencies=[Depends(admin_key)])
def retry_deliveries() -> Dict[str, Any]:
    return {"success": True, "data": {"sent": retry_failed(pipeline.repo, pipeline.deliverer, settings=settings)}, "error": None}


@app.get("/summary", dependencies=[Depends(admin_key)])
def summary() -> Dict[str, Any]:
    """Aggregates for the dashboard: counts by status / band / route, queues, recent outbox."""
    leads = pipeline.repo.list_leads()
    outbox = pipeline.repo.outbox()
    data = {
        "total_leads": len(leads),
        "by_status": dict(Counter(l.status.value for l in leads)),
        "by_band": dict(Counter(l.band or "unscored" for l in leads)),
        "human_queue": len([l for l in leads if l.status == LeadStatus.HANDED_OVER]),
        "errors_open": len(pipeline.repo.errors()),
        "messages_sent": len([m for m in outbox if m["status"] == "sent"]),
        "messages_failed": len([m for m in outbox if m["status"] == "failed"]),
        "extractor": getattr(pipeline.extractor, "name", "unknown"),
        "recent_outbox": [
            {k: m[k] for k in ("lead_id", "template", "channel", "status", "created_at", "body")}
            for m in outbox[-10:][::-1]
        ],
    }
    return {"success": True, "data": data, "error": None}


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    return HTMLResponse(DASHBOARD_HTML.read_text(encoding="utf-8"))
