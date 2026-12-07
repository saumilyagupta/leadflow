"""HTTP surface: webhook receivers plus read endpoints for the CRM and human queues.

Run: uvicorn leadflow.api:app --reload
"""
import logging
from typing import Any, Dict

from fastapi import FastAPI, HTTPException

from leadflow.delivery import retry_failed
from leadflow.factory import build_pipeline
from leadflow.models import LeadStatus
from leadflow.normalize import PayloadError

logger = logging.getLogger("leadflow.api")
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
