"""HTTP surface: webhook receivers plus read endpoints for the CRM and human queues.

Run: uvicorn leadflow.api:app --reload
"""
import logging
from collections import Counter
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from leadflow.delivery import retry_failed
from leadflow.factory import build_pipeline
from leadflow.models import LeadStatus
from leadflow.normalize import PayloadError

logger = logging.getLogger("leadflow.api")
DASHBOARD_HTML = Path(__file__).resolve().parent / "static" / "dashboard.html"
app = FastAPI(title="Leadflow", version="0.1.0")
pipeline = build_pipeline()


def _ingest(source: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    try:
        results = pipeline.process(source, payload)
    except PayloadError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"success": True, "data": [r.model_dump() for r in results], "error": None}


@app.post("/webhooks/instagram")
def instagram_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _ingest("instagram", payload)


@app.post("/webhooks/website")
def website_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _ingest("website", payload)


@app.get("/leads")
def list_leads(status: str = None) -> Dict[str, Any]:
    wanted = LeadStatus(status) if status else None
    leads = [lead.model_dump() for lead in pipeline.repo.list_leads(wanted)]
    return {"success": True, "data": leads, "error": None, "meta": {"total": len(leads)}}


@app.get("/leads/{lead_id}")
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


@app.get("/queues/human")
def human_queue() -> Dict[str, Any]:
    leads = [lead.model_dump() for lead in pipeline.repo.list_leads(LeadStatus.HANDED_OVER)]
    return {"success": True, "data": leads, "error": None}


@app.get("/queues/errors")
def error_queue() -> Dict[str, Any]:
    return {"success": True, "data": pipeline.repo.errors(), "error": None}


@app.post("/jobs/finalize-unanswered")
def finalize_unanswered() -> Dict[str, Any]:
    results = pipeline.finalize_unanswered()
    return {"success": True, "data": [r.model_dump() for r in results], "error": None}


@app.post("/jobs/retry-deliveries")
def retry_deliveries() -> Dict[str, Any]:
    return {"success": True, "data": {"sent": retry_failed(pipeline.repo, pipeline.deliverer)}, "error": None}


@app.get("/summary")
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
