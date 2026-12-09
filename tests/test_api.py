from io import BytesIO
from PIL import Image
from app.config import Settings
from app.schemas import WeatherContext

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


def test_image_upload_is_sanitized_before_model_processing(client, monkeypatch):
    image = Image.new("RGB", (12, 12), "#74dfbd")
    source = BytesIO()
    image.save(source, format="PNG")
    seen = {}

    def fake_pipeline(**kwargs):
        seen.update(kwargs)
        extraction, audit = build_demo_extraction_and_audit(kwargs["raw_text"], has_image=True)
        return extraction, audit, "demo_fallback"

    monkeypatch.setattr("app.main.run_gemini_pipeline", fake_pipeline)
    response = client.post(
        "/api/triage",
        data={"raw_text": "Fictional report with a practice image."},
        files={"image": ("scene.png", source.getvalue(), "image/png")},
    )

    assert response.status_code == 200
    assert response.json()["input_modalities"] == ["text", "image"]
    assert response.json()["privacy"]["exif_stripped"] is True
    assert seen["image_mime"] == "image/png"
    assert seen["image_bytes"] != source.getvalue()


def test_oversized_image_upload_is_rejected(client, monkeypatch):
    monkeypatch.setattr("app.main.get_settings", lambda: Settings(max_upload_mb=1))
    response = client.post(
        "/api/triage",
        data={"raw_text": "Fictional image size check."},
        files={"image": ("large.png", b"x" * (1024 * 1024 + 1), "image/png")},
    )
    assert response.status_code == 413
    assert "Image exceeds 1 MB" in response.json()["error"]


def test_audio_upload_is_validated_and_sent_to_model(client, monkeypatch):
    seen = {}

    def fake_pipeline(**kwargs):
        seen.update(kwargs)
        extraction, audit = build_demo_extraction_and_audit(
            kwargs["raw_text"], has_audio=bool(kwargs["audio_bytes"])
        )
        return extraction, audit, "demo_fallback"

    monkeypatch.setattr("app.main.run_gemini_pipeline", fake_pipeline)
    response = client.post(
        "/api/triage",
        data={"raw_text": "Fictional voice report."},
        files={"audio": ("note.webm", b"practice audio", "audio/webm")},
    )
    assert response.status_code == 200
    assert response.json()["input_modalities"] == ["text", "audio"]
    assert seen["audio_mime"] == "audio/webm"
    assert seen["audio_bytes"] == b"practice audio"


def test_audio_rejects_unsupported_mime_type(client):
    response = client.post(
        "/api/triage",
        data={"raw_text": "Fictional voice report."},
        files={"audio": ("note.bin", b"practice audio", "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "Unsupported audio media type" in response.json()["error"]


def test_oversized_audio_upload_is_rejected(client, monkeypatch):
    monkeypatch.setattr("app.main.get_settings", lambda: Settings(max_upload_mb=1))
    response = client.post(
        "/api/triage",
        data={"raw_text": "Fictional audio size check."},
        files={"audio": ("large.webm", b"x" * (1024 * 1024 + 1), "audio/webm")},
    )
    assert response.status_code == 413
    assert "Audio exceeds 1 MB" in response.json()["error"]


def test_available_weather_is_included_as_context(client, monkeypatch):
    async def fake_weather(_latitude, _longitude):
        return WeatherContext(
            available=True,
            latitude=12.97,
            longitude=77.59,
            weather_summary="Fictional test weather context.",
        )

    def fake_pipeline(**kwargs):
        assert kwargs["weather"].weather_summary == "Fictional test weather context."
        extraction, audit = build_demo_extraction_and_audit(kwargs["raw_text"])
        return extraction, audit, "demo_fallback"

    monkeypatch.setattr("app.main.fetch_live_weather", fake_weather)
    monkeypatch.setattr("app.main.run_gemini_pipeline", fake_pipeline)
    response = client.post(
        "/api/triage",
        data={"raw_text": "Fictional report with nearby weather context.", "latitude": "12.97", "longitude": "77.59"},
    )
    assert response.status_code == 200
    assert "live_weather" in response.json()["input_modalities"]


@pytest.mark.parametrize(
    ("error_name", "expected_message"),
    [("DeadlineExceeded", "Gemini took too long"), ("UnexpectedProviderError", "Gemini could not complete")],
)
def test_other_provider_failures_return_safe_actionable_messages(
    client, monkeypatch, error_name, expected_message
):
    provider_error = type(error_name, (Exception,), {})

    def fail_pipeline(**_kwargs):
        raise provider_error("internal provider detail")

    monkeypatch.setattr("app.main.run_gemini_pipeline", fail_pipeline)
    response = client.post("/api/triage", data={"raw_text": "Fictional report."})
    assert response.status_code == 502
    assert expected_message in response.json()["error"]
    assert "internal provider detail" not in response.text


def test_invalid_coordinate_form_field_returns_helpful_422(client):
    response = client.post(
        "/api/triage",
        data={"raw_text": "Fictional report.", "latitude": "not-a-coordinate"},
    )
    assert response.status_code == 422
    assert "latitude" in response.json()["error"].lower()
