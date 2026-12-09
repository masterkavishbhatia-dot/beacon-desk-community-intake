from types import SimpleNamespace

import pytest

from app.config import Settings
from app.demo_data import build_demo_extraction_and_audit
from app.gemini_service import run_gemini_pipeline


def test_missing_key_uses_explicit_offline_demo_mode():
    result = run_gemini_pipeline(
        settings=Settings(gemini_api_key="", allow_demo_fallback=True),
        raw_text="A report without a known preset.",
    )

    assert result[2] == "demo_fallback"
    assert result[0].triage_form.location.status == "missing"


def test_missing_key_can_disable_demo_mode():
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is not configured"):
        run_gemini_pipeline(
            settings=Settings(gemini_api_key="", allow_demo_fallback=False),
            raw_text="A report.",
        )


def test_live_pipeline_runs_extraction_then_independent_audit(monkeypatch):
    extraction, audit = build_demo_extraction_and_audit(
        "Smoke coming out of the basement. Someone is coughing badly."
    )
    calls = []

    class FakeModels:
        def generate_content(self, **kwargs):
            calls.append(kwargs)
            parsed = extraction if len(calls) == 1 else audit
            return SimpleNamespace(parsed=parsed, text="{}")

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("app.gemini_service.genai.Client", FakeClient)
    result = run_gemini_pipeline(
        settings=Settings(gemini_api_key="test-key", gemini_model="test-model"),
        raw_text="masked report",
    )

    assert result == (extraction, audit, "gemini_live")
    assert len(calls) == 2
    assert calls[0]["model"] == "test-model"
    assert calls[0]["config"].response_schema.__name__ == "ExtractionOutput"
    assert calls[1]["config"].response_schema.__name__ == "GeminiAuditOutput"
    assert "PASS_1_EXTRACTION_JSON" in calls[1]["contents"][-1]
