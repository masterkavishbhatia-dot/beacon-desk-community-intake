from fastapi.testclient import TestClient
import pytest

from app.demo_data import build_demo_extraction_and_audit
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


def test_homepage_has_security_headers_and_product_title(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "BeaconDesk — Community Incident Intake" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_health_and_practice_presets_are_available(client):
    health = client.get("/healthz")
    presets = client.get("/api/presets")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert presets.status_code == 200
    assert len(presets.json()["presets"]) >= 3


def test_robots_and_sitemap_are_served(client):
    robots = client.get("/robots.txt")
    sitemap = client.get("/sitemap.xml")

    assert robots.status_code == 200
    assert "Disallow: /api/" in robots.text
    assert "Sitemap: https://beacon-desk-community-intake.vercel.app/sitemap.xml" in robots.text
    assert sitemap.status_code == 200
    assert "https://beacon-desk-community-intake.vercel.app/" in sitemap.text
    assert "application/xml" in sitemap.headers["content-type"]


def test_empty_report_is_rejected(client):
    response = client.post("/api/triage", data={"raw_text": " "})

    assert response.status_code == 400
    assert "Provide at least one input" in response.json()["error"]


def test_oversized_text_is_rejected_before_analysis(client):
    response = client.post("/api/triage", data={"raw_text": "x" * 12001})

    assert response.status_code == 413
    assert "maximum length" in response.json()["error"]


def test_invalid_image_upload_is_rejected(client):
    response = client.post(
        "/api/triage",
        data={"raw_text": "Report with invalid image"},
        files={"image": ("scene.png", b"not an image", "image/png")},
    )

    assert response.status_code == 400
    assert "not a valid image" in response.json()["error"]


def test_personal_identifiers_are_masked_before_model_processing(client, monkeypatch):
    seen = {}

    def fake_pipeline(**kwargs):
        seen["raw_text"] = kwargs["raw_text"]
        return (
            *build_demo_extraction_and_audit(kwargs["raw_text"]),
            "demo_fallback",
        )

    monkeypatch.setattr("app.main.run_gemini_pipeline", fake_pipeline)
    response = client.post(
        "/api/triage",
        data={
            "raw_text": (
                "Smoke reported near Oak Hall. Call 555-867-5309; "
                "email responder@example.org; ID 123-45-6789."
            )
        },
    )

    assert response.status_code == 200
    assert "555-867-5309" not in seen["raw_text"]
    assert "responder@example.org" not in seen["raw_text"]
    assert "123-45-6789" not in seen["raw_text"]
    assert set(response.json()["privacy"]["pii_types_detected"]) == {
        "phone_number",
        "email_address",
        "government_id",
    }


def test_provider_failure_does_not_leak_raw_exception(client, monkeypatch):
    class ServerError(Exception):
        pass

    def fail_pipeline(**_kwargs):
        raise ServerError("private provider trace")

    monkeypatch.setattr("app.main.run_gemini_pipeline", fail_pipeline)
    response = client.post("/api/triage", data={"raw_text": "A tree is blocking the road."})

    assert response.status_code == 502
    assert "No triage was verified" in response.json()["error"]
    assert "private provider trace" not in response.text
    assert "ServerError" not in response.text


def test_human_review_rejects_tampered_signature(client, monkeypatch):
    def fake_pipeline(**kwargs):
        extraction, audit = build_demo_extraction_and_audit(kwargs["raw_text"])
        return extraction, audit, "demo_fallback"

    monkeypatch.setattr("app.main.run_gemini_pipeline", fake_pipeline)
    result = client.post(
        "/api/triage", data={"raw_text": "A tree is blocking the road."}
    ).json()

    response = client.post(
        "/api/confirm-action",
        json={
            "audit_id": result["audit_id"],
            "audit_signature": "tampered",
            "reviewer_name": "Test reviewer",
        },
    )

    assert response.status_code == 404


def test_human_review_returns_receipt_for_valid_report(client, monkeypatch):
    def fake_pipeline(**kwargs):
        extraction, audit = build_demo_extraction_and_audit(kwargs["raw_text"])
        return extraction, audit, "demo_fallback"

    monkeypatch.setattr("app.main.run_gemini_pipeline", fake_pipeline)
    result = client.post(
        "/api/triage", data={"raw_text": "A tree is blocking the road."}
    ).json()

    response = client.post(
        "/api/confirm-action",
        json={
            "audit_id": result["audit_id"],
            "audit_signature": result["audit_signature"],
            "reviewer_name": "Test reviewer",
        },
    )

    assert response.status_code == 200
    assert response.json()["approved_by"] == "Test reviewer"
    assert response.json()["dispatch_token"].startswith("DISP-")
