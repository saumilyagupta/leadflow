import importlib

import pytest
from fastapi.testclient import TestClient

from leadflow import samples


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("LEADFLOW_DB_PATH", str(tmp_path / "api.db"))
    import leadflow.api as api

    importlib.reload(api)
    return TestClient(api.app)


def test_webhooks_ingest_and_expose_lead_history(client):
    hot = samples.web_form("api-1", "Founder here, need a website, budget 2 lakh, ASAP", name="A", email="a@x.io")

    response = client.post("/webhooks/website", json=hot)
    body = response.json()

    assert response.status_code == 200 and body["success"]
    lead_id = body["data"][0]["lead_id"]
    detail = client.get("/leads/" + lead_id).json()["data"]
    assert detail["lead"]["status"] == "follow_up_sent"
    assert detail["outbox"][0]["template"] == "book_meeting"


def test_instagram_webhook_and_queues(client):
    payload = samples.ig_dm("api-m1", "can I talk to a human", user_id="ig_api")
    assert client.post("/webhooks/instagram", json=payload).status_code == 200
    assert len(client.get("/queues/human").json()["data"]) == 1
    assert client.get("/queues/errors").json()["data"] == []
    assert client.get("/leads").json()["meta"]["total"] == 1


def test_bad_payload_returns_422_and_unknown_lead_404(client):
    assert client.post("/webhooks/instagram", json={"object": "page"}).status_code == 422
    assert client.get("/leads/nope").status_code == 404


def test_jobs_endpoints(client):
    client.post("/webhooks/instagram", json=samples.ig_dm("api-m2", "hi", user_id="ig_j"))
    finalised = client.post("/jobs/finalize-unanswered").json()["data"]
    assert len(finalised) == 1
    assert client.post("/jobs/retry-deliveries").json()["data"] == {"sent": 0}


def test_dashboard_and_summary(client):
    client.post("/webhooks/website", json=samples.web_form("api-d1", "Founder, website, budget 2 lakh, ASAP", name="A", email="a@x.io"))

    page = client.get("/dashboard")
    summary = client.get("/summary").json()["data"]

    assert page.status_code == 200 and "Leadflow" in page.text
    assert summary["total_leads"] == 1 and summary["by_band"] == {"hot": 1}
    assert summary["messages_sent"] == 1 and summary["recent_outbox"][0]["template"] == "book_meeting"
