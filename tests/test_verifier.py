from app.demo_data import build_demo_extraction_and_audit
from app.schemas import PrivacyReport
from app.verifier import run_verification_gate


def verify(text):
    extraction, audit = build_demo_extraction_and_audit(text)
    return run_verification_gate(
        raw_text=text,
        extraction=extraction,
        ai_audit=audit,
        privacy=PrivacyReport(),
    )


def test_unknown_report_is_blocked_until_location_and_facts_are_confirmed():
    report = verify("Smoke coming out of the basement!! Someone is coughing badly hurry!!")
    issue_codes = {issue.code for issue in report.issues}

    assert report.overall_status == "blocked"
    assert report.action_gate_unlocked is False
    assert "MISSING_LOCATION" in issue_codes
    assert "MEDIUM_HALLUCINATION_RISK" in issue_codes


def test_flood_report_includes_matching_safety_guidance():
    report = verify(
        "Water rising at 4th St underpass near Central Rail Bridge; a sedan is submerged."
    )

    assert "Flood safety guidance verified" in report.checks_passed
    assert report.readiness_score >= 85


def test_down_wire_report_requires_clear_perimeter_guidance():
    report = verify(
        "Sparking wires and a downed power pole behind Oak Elementary; children nearby."
    )

    assert "Electrical hazard isolation warning verified" in report.checks_passed
    assert "MISSING_ELECTRICAL_SAFETY" not in {issue.code for issue in report.issues}


def test_gas_report_includes_ignition_prevention_guidance():
    report = verify(
        "Strong gas odor at 412 Elm; families are inside and do not know whether to evacuate."
    )

    assert "Gas leak ignition-prevention warning verified" in report.checks_passed
    assert "MISSING_GAS_SAFETY" not in {issue.code for issue in report.issues}
