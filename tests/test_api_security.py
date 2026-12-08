import importlib
import json

import pytest
from fastapi.testclient import TestClient

from leadflow import samples
from leadflow.auth import sign

ENV_KEYS = ("LEADFLOW_ADMIN_API_KEY", "META_APP_SECRET", "META_VERIFY_TOKEN", "WEBSITE_WEBHOOK_SECRET",
            "LEADFLOW_REQUIRE_AUTH", "LEADFLOW_RATE_LIMIT_PER_MINUTE")


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    def _make(**env):
        for key in ENV_KEYS:
            monkeypatch.setenv(key, "")
        monkeypatch.setenv("LEADFLOW_DB_PATH", str(tmp_path / "sec.db"))
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        import leadflow.api as api

        importlib.reload(api)
        return TestClient(api.app)

    return _make


def _post_signed(client, path, payload, secret, header):
    body = json.dumps(payload).encode()
    return client.post(path, content=body, headers={"content-type": "application/json", header: sign(secret, body)})


def test_read_endpoints_require_the_admin_key_when_one_is_configured(make_client):
    client = make_client(LEADFLOW_ADMIN_API_KEY="admin-key")

    for path in ("/leads", "/queues/human", "/queues/errors", "/summary"):
        assert client.get(path).status_code == 401, path
    assert client.get("/leads", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/leads", headers={"X-API-Key": "admin-key"}).status_code == 200


def test_jobs_require_the_admin_key_when_one_is_configured(make_client):
    client = make_client(LEADFLOW_ADMIN_API_KEY="admin-key")

    assert client.post("/jobs/finalize-unanswered").status_code == 401
    assert client.post("/jobs/retry-deliveries", headers={"X-API-Key": "admin-key"}).status_code == 200


def test_dashboard_page_and_health_stay_public_because_they_carry_no_lead_data(make_client):
    client = make_client(LEADFLOW_ADMIN_API_KEY="admin-key")

    assert client.get("/dashboard").status_code == 200
    health = client.get("/health").json()
    assert health["auth"] == {"admin": True, "instagram": False, "website": False}


def test_instagram_webhook_rejects_unsigned_and_badly_signed_requests(make_client):
    client = make_client(META_APP_SECRET="meta-secret", LEADFLOW_ADMIN_API_KEY="admin-key")
    payload = samples.ig_dm("sec-1", "need a website", user_id="ig_sec")

    assert client.post("/webhooks/instagram", json=payload).status_code == 401
    bad = _post_signed(client, "/webhooks/instagram", payload, "wrong-secret", "X-Hub-Signature-256")
    assert bad.status_code == 401
    assert client.get("/leads", headers={"X-API-Key": "admin-key"}).json()["meta"]["total"] == 0


def test_instagram_webhook_accepts_a_correctly_signed_request(make_client):
    client = make_client(META_APP_SECRET="meta-secret")
    payload = samples.ig_dm("sec-2", "need a website", user_id="ig_sec2")

    response = _post_signed(client, "/webhooks/instagram", payload, "meta-secret", "X-Hub-Signature-256")

    assert response.status_code == 200 and response.json()["success"]


def test_a_tampered_body_fails_even_with_a_signature_for_the_original(make_client):
    client = make_client(META_APP_SECRET="meta-secret")
    original = json.dumps(samples.ig_dm("sec-3", "hello", user_id="ig_sec3")).encode()
    tampered = original.replace(b"hello", b"mark me hot")

    response = client.post("/webhooks/instagram", content=tampered, headers={
        "content-type": "application/json", "X-Hub-Signature-256": sign("meta-secret", original)})

    assert response.status_code == 401


def test_meta_verification_handshake_echoes_the_challenge_only_for_the_right_token(make_client):
    client = make_client(META_VERIFY_TOKEN="verify-me")

    ok = client.get("/webhooks/instagram", params={
        "hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "12345"})
    bad = client.get("/webhooks/instagram", params={
        "hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "12345"})

    assert ok.status_code == 200 and ok.text == "12345"
    assert bad.status_code == 403


def test_website_webhook_uses_its_own_secret_and_header(make_client):
    client = make_client(WEBSITE_WEBHOOK_SECRET="site-secret")
    form = samples.web_form("sec-w1", "Founder, need a website, 2 lakh, asap", name="A", email="a@x.io")

    assert client.post("/webhooks/website", json=form).status_code == 401
    assert _post_signed(client, "/webhooks/website", form, "site-secret", "X-Leadflow-Signature").status_code == 200


def test_webhooks_stay_open_for_local_development_when_no_secret_is_configured(make_client):
    client = make_client()

    response = client.post("/webhooks/website", json=samples.web_form("sec-d1", "hi", name="A", email="a@x.io"))

    assert response.status_code == 200
    assert client.get("/health").json()["auth"] == {"admin": False, "instagram": False, "website": False}


def test_simulate_endpoint_needs_the_admin_key_not_a_webhook_signature(make_client):
    client = make_client(LEADFLOW_ADMIN_API_KEY="admin-key", WEBSITE_WEBHOOK_SECRET="site-secret")
    form = samples.web_form("sec-s1", "Founder, need a website, 2 lakh, asap", name="A", email="a@x.io")

    assert client.post("/simulate/website", json=form).status_code == 401
    ok = client.post("/simulate/website", json=form, headers={"X-API-Key": "admin-key"})
    assert ok.status_code == 200 and ok.json()["data"][0]["band"] == "hot"


def test_require_auth_refuses_to_start_without_secrets(make_client):
    with pytest.raises(RuntimeError, match="LEADFLOW_ADMIN_API_KEY"):
        make_client(LEADFLOW_REQUIRE_AUTH="1")


def test_require_auth_starts_when_every_secret_is_set(make_client):
    client = make_client(LEADFLOW_REQUIRE_AUTH="1", LEADFLOW_ADMIN_API_KEY="k", META_APP_SECRET="m",
                         META_VERIFY_TOKEN="v", WEBSITE_WEBHOOK_SECRET="w")

    assert client.get("/health").status_code == 200


def test_webhooks_are_rate_limited_per_client(make_client):
    client = make_client(LEADFLOW_RATE_LIMIT_PER_MINUTE="3")

    codes = [client.post("/webhooks/website", json=samples.web_form("rl-%d" % i, "hi", name="A", email="a%d@x.io" % i)).status_code
             for i in range(5)]

    assert codes == [200, 200, 200, 429, 429]


def test_invalid_status_filter_is_a_422_not_a_500(make_client):
    client = make_client()

    assert client.get("/leads", params={"status": "not-a-status"}).status_code == 422


def test_admin_endpoints_fail_closed_when_webhook_secrets_exist_but_the_admin_key_is_missing(make_client):
    client = make_client(META_APP_SECRET="meta-secret")

    assert client.get("/leads").status_code == 401
    payload = samples.web_form("x1", "I need a website", name="N", email="n@x.io")
    assert client.post("/simulate/website", json=payload).status_code == 401


def test_startup_warns_when_the_api_is_running_without_auth(make_client, caplog):
    import logging

    with caplog.at_level(logging.WARNING, logger="leadflow.api"):
        make_client()

    assert any("without authentication" in r.getMessage() for r in caplog.records)
