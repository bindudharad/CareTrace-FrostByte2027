"""Comprehensive Pytest Unit & Integration Suite for CareTrace 2.0 FastAPI Engine."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

API_ROOT = Path(__file__).resolve().parent.parent
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

os.environ["ENABLE_LIVE_UPSTREAM"] = "false"

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.core.pii_gate import assert_zero_pii_outbound, enforce_pii_gate
from app.core.red_flags import check_emergency_red_flags
from app.main import app

client = TestClient(app)


def test_health_and_security_headers() -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "kn" in body["supported_languages"]
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"


def test_pii_gate_safe_harbor_and_circuit_breaker() -> None:
    raw = "Patient Name: Arthur Pendelton, DOB: 1948-03-14, SSN: 123-45-6789, Phone: (555) 234-8910"
    with pytest.raises(ValueError):
        assert_zero_pii_outbound(raw)

    sanitized, receipt = enforce_pii_gate(raw)
    assert receipt.pii_tokens_remaining == 0
    assert "Arthur Pendelton" not in sanitized
    assert "123-45-6789" not in sanitized
    assert "[AGE_BAND:" in sanitized
    assert_zero_pii_outbound(sanitized)


def test_red_flag_negation_and_four_languages() -> None:
    assert check_emergency_red_flags("Sudden chest tightness and fainting").is_emergency is True
    assert check_emergency_red_flags("Tiene dolor fuerte en el pecho", language="es").is_emergency is True
    assert check_emergency_red_flags("सीने में तेज दर्द हो रहा है", language="hi").is_emergency is True
    assert check_emergency_red_flags("ಅವರಿಗೆ ತೀವ್ರ ಎದೆ ನೋವು ಇದೆ", language="kn").is_emergency is True

    # Negations across all 4 languages must NOT fire false 911 alarms
    assert check_emergency_red_flags("Patient denies chest pain and has no shortness of breath").is_emergency is False
    assert check_emergency_red_flags("Estable y sin dolor en el pecho hoy", language="es").is_emergency is False
    assert check_emergency_red_flags("रोगी को सीने में दर्द नहीं है", language="hi").is_emergency is False
    assert check_emergency_red_flags("ರೋಗಿಗೆ ಇಂದು ಎದೆ ನೋವು ಇಲ್ಲ", language="kn").is_emergency is False


def test_care_plan_reconciliation_care_gaps_and_sse() -> None:
    personas_resp = client.get("/api/v1/personas")
    assert personas_resp.status_code == 200
    cardiac = personas_resp.json()["personas"][0]

    payload = {
        "persona_id": cardiac["id"],
        "language": "kn",
        "patient_context": cardiac["patient_context"],
        "medications": cardiac["medications"],
        "previous_medications": cardiac["previous_medications"],
        "discharge_notes": cardiac["synthetic_raw_packet"],
    }
    resp = client.post("/api/v1/care-plan", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["privacy_receipt"]["pii_tokens_remaining"] == 0
    assert body["grounding_score"] == 100.0
    assert body["dosage_parity_rate"] == 100.0
    assert body["meaning_preservation_state"] == "CHECKED"

    # Cross-doc reconciliation must detect Aspirin omission + Metoprolol dose change + Eliquis addition
    diff_types = {c["difference_type"] for c in body["medication_comparisons"]}
    assert "removed_or_held" in diff_types
    assert "dose_changed" in diff_types
    assert "newly_added" in diff_types

    # Care Gap Intelligence must detect missing follow-up date + unowned pending lab
    gap_types = {g["gap_type"] for g in body["care_gaps"]}
    assert "missing_information" in gap_types
    assert "unclear_responsibility" in gap_types

    # SSE stream emits all stages
    sse_resp = client.post("/api/v1/care-plan/stream", json=payload)
    assert sse_resp.status_code == 200
    assert "event: privacy_verified" in sse_resp.text
    assert "event: final_result" in sse_resp.text


def test_what_if_ddi_duplicate_and_emergency() -> None:
    r1 = client.post(
        "/api/v1/what-if",
        json={
            "query": "Grandpa has a headache — can he take Advil (ibuprofen)?",
            "language": "en",
            "current_medications": [
                {"raw_name": "Eliquis 5 mg", "dosage": "5 mg", "frequency": "twice daily", "status": "new"}
            ],
            "patient_context": {"age_band": "75-79", "sex": "M"},
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["verdict"] == "danger"
    assert any(f["provenance"]["rule_trigger"] == "ONC_DDI_ANTICOAGULANT_NSAID" for f in d1["safety_findings"])
    assert not any(f["tier"] == "tier_a_duplicate_ingredient" for f in d1["safety_findings"])

    r2 = client.post(
        "/api/v1/what-if",
        json={
            "query": "Can I take Tylenol and NyQuil Severe together?",
            "language": "en",
            "current_medications": [
                {"raw_name": "Tylenol 500 mg", "dosage": "500 mg", "frequency": "as needed", "status": "otc"}
            ],
            "patient_context": {"age_band": "75-79", "sex": "M"},
        },
    )
    assert r2.status_code == 200
    assert any(f["tier"] == "tier_a_duplicate_ingredient" for f in r2.json()["safety_findings"])

    r3 = client.post(
        "/api/v1/what-if",
        json={
            "query": "He has sudden chest tightness and feels faint!",
            "language": "en",
            "current_medications": [],
            "patient_context": {"age_band": "75-79", "sex": "M"},
        },
    )
    assert r3.status_code == 200
    assert r3.json()["bypassed_llm"] is True
    assert r3.json()["verdict"] == "emergency_911"


def test_fhir_r4_import_and_export_roundtrip() -> None:
    sample = client.get("/api/v1/fhir/sample").json()
    imp = client.post("/api/v1/fhir/import", json=sample)
    assert imp.status_code == 200
    imp_data = imp.json()
    assert imp_data["patient_context"]["age_band"] == "75-79"
    assert len(imp_data["medications"]) == 2
    assert imp_data["privacy_receipt"]["pii_tokens_remaining"] == 0

    plan_resp = client.post(
        "/api/v1/care-plan",
        json={
            "persona_id": "fhir_test_case",
            "language": "en",
            "patient_context": imp_data["patient_context"],
            "medications": imp_data["medications"],
            "discharge_notes": imp_data["discharge_notes"],
        },
    )
    assert plan_resp.status_code == 200
    exp = client.post("/api/v1/fhir/export", json=plan_resp.json())
    assert exp.status_code == 200
    bundle = exp.json()
    assert bundle["resourceType"] == "Bundle"
    assert bundle["total"] >= 3


def test_pdf_ingestion_endpoint() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)

    resp = client.post(
        "/api/v1/ingest/pdf",
        files={"file": ("synthetic_discharge.pdf", buf.getvalue(), "application/pdf")},
    )
    assert resp.status_code == 200
    assert resp.json()["page_count"] == 1


def test_follow_up_tasks_and_collaboration_crud() -> None:
    case_id = "pytest_case_v2"
    created = client.post(
        "/api/v1/tasks",
        json={
            "case_id": case_id,
            "title": "Confirm cardiology follow-up date",
            "description": "Call clinic scheduling desk",
            "source_reference": "Discharge Page 2",
        },
    )
    assert created.status_code == 200
    task_id = created.json()["task_id"]

    patched = client.patch(
        f"/api/v1/tasks/{task_id}",
        json={"status": "completed", "notes": "Scheduled for Day +7"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "completed"

    collab = client.get(f"/api/v1/collaboration/{case_id}")
    assert collab.status_code == 200
    members = collab.json()["members"]
    assert len(members) >= 4
    first_member = members[0]["member_id"]

    toggled = client.post(f"/api/v1/collaboration/members/{first_member}/toggle-consent")
    assert toggled.status_code == 200
    assert toggled.json()["consent_status"] == "revoked"

    cmt = client.post(
        "/api/v1/collaboration/comments",
        json={
            "case_id": case_id,
            "author_name": "Synthetic Caregiver",
            "author_role": "family_caregiver",
            "message": "Confirmed appointment slot with clinic.",
        },
    )
    assert cmt.status_code == 200


def test_simulation_lab_all_8_and_live_spot_check() -> None:
    sim = client.post("/api/v1/simulation/run-all")
    assert sim.status_code == 200
    data = sim.json()
    assert data["total"] == 8
    assert data["all_passed"] is True

    spot = client.post("/api/v1/eval/spot-check")
    assert spot.status_code == 200
    assert spot.json()["all_passed"] is True
