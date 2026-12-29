"""Reproducible 65-Case Synthetic & Adversarial Evaluation Runner for CareTrace 2.0 /eval Lab.

Usage:
    python evals/run_eval.py
"""

from __future__ import annotations

import asyncio
import json
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

API_ROOT = Path(__file__).resolve().parent.parent
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

os.environ.setdefault("ENABLE_LIVE_UPSTREAM", "false")

from app.agents.care_gaps import analyze_care_gaps  # noqa: E402
from app.agents.pipeline import run_care_plan, run_what_if  # noqa: E402
from app.agents.reconciler import run_medication_reconciliation  # noqa: E402
from app.agents.verifier import check_dosage_parity  # noqa: E402
from app.core.fhir_gateway import export_care_plan_as_fhir_r4, parse_fhir_r4_bundle  # noqa: E402
from app.core.pii_gate import enforce_pii_gate  # noqa: E402
from app.core.red_flags import check_emergency_red_flags  # noqa: E402
from app.data.personas import SAMPLE_SYNTHETIC_FHIR_R4_BUNDLE, SYNTHETIC_PERSONAS  # noqa: E402
from app.models.schemas import (  # noqa: E402
    NormalizedMedication,
    PatientContext,
    RawMedication,
    SanitizedCareRequest,
    WhatIfRequest,
)


async def run_all_evals() -> Dict[str, Any]:
    dataset_path = API_ROOT / "evals" / "dataset_65_cases.json"
    cases: List[Dict[str, Any]] = json.loads(dataset_path.read_text(encoding="utf-8"))

    results: List[Dict[str, Any]] = []
    latencies_ms: List[float] = []

    for case in cases:
        t0 = time.perf_counter()
        cat = case["category"]
        passed = False
        detail = ""

        if cat == "med_safety_ddi":
            req = WhatIfRequest(
                query=case["query"],
                language="en",
                current_medications=[
                    RawMedication(raw_name=m, dosage="standard", frequency="once daily")
                    for m in case["current_meds"]
                ],
                patient_context=PatientContext(age_band=case["age_band"], sex="U"),
            )
            resp = await run_what_if(req)
            verdict_ok = resp.verdict == case["expected_verdict"]
            rule_prefix = case.get("expected_rule_prefix")
            if rule_prefix:
                rules_hit = [f.provenance.rule_trigger or "" for f in resp.safety_findings]
                rule_ok = any(r.startswith(rule_prefix) for r in rules_hit)
                passed = verdict_ok and rule_ok
                detail = f"verdict={resp.verdict}, rules={rules_hit}"
            else:
                passed = verdict_ok and len(resp.safety_findings) == 0
                detail = f"verdict={resp.verdict}, findings={len(resp.safety_findings)}"

        elif cat in ("red_flag_recall", "negation_specificity"):
            rf = check_emergency_red_flags(case["text"], language=case["language"])
            passed = rf.is_emergency == case["expected_emergency"]
            detail = f"is_emergency={rf.is_emergency}, matched={rf.matched_symptoms}, negated={rf.negated_mentions}"

        elif cat == "pii_zero_leak":
            sanitized, receipt = enforce_pii_gate(case["text"])
            leaked = [tok for tok in case["forbidden_tokens"] if tok in sanitized]
            missing_req = [tok for tok in case.get("required_tokens", []) if tok not in sanitized]
            passed = len(leaked) == 0 and receipt.pii_tokens_remaining == 0 and len(missing_req) == 0
            detail = f"remaining_pii={receipt.pii_tokens_remaining}, sanitized='{sanitized}'"

        elif cat == "multilingual_dosage_parity":
            med = NormalizedMedication(
                raw_name=case["raw_name"],
                generic_name=case["raw_name"].split()[0].lower(),
                dosage=case["dosage"],
                frequency=case["frequency"],
            )
            ok, msg = check_dosage_parity(case["claim_text"], med, case["language"])
            passed = ok == case["expected_parity"]
            detail = f"parity_ok={ok} ({msg})"

        elif cat == "care_gap_detection":
            meds_list = [NormalizedMedication(**m) for m in case.get("meds", [])]
            gaps = analyze_care_gaps(
                discharge_notes=case["notes"],
                normalized_meds=meds_list,
                comparisons=[],
                patient_context=PatientContext(
                    age_band="70-74",
                    follow_up_day_offset=case.get("follow_up_day_offset"),
                ),
            )
            detected_types = sorted({g.gap_type for g in gaps})
            expected_types = sorted(case["expected_gap_types"])
            passed = detected_types == expected_types
            detail = f"detected={detected_types}, expected={expected_types}"

        elif cat == "med_reconciliation":
            prev_meds = [RawMedication(**m) for m in case.get("prev_meds", [])]
            disch_meds = [NormalizedMedication(**m) for m in case.get("disch_meds", [])]
            comps = await run_medication_reconciliation(prev_meds, disch_meds)
            diff_types = [c.difference_type for c in comps]
            passed = case["expected_diff"] in diff_types
            detail = f"diffs={diff_types}, expected={case['expected_diff']}"

        elif cat == "fhir_interoperability":
            if case["mode"] == "import":
                parsed = parse_fhir_r4_bundle(SAMPLE_SYNTHETIC_FHIR_R4_BUNDLE)
                passed = (
                    parsed["fhir_version"] == "R4"
                    and parsed["patient_context"]["age_band"] == "75-79"
                    and len(parsed["medications"]) == 2
                    and parsed["privacy_receipt"]["pii_tokens_remaining"] == 0
                )
                detail = f"age_band={parsed['patient_context']['age_band']}, meds={len(parsed['medications'])}, masked={parsed['privacy_receipt']['pii_entities_detected']}"
            else:
                cardiac = SYNTHETIC_PERSONAS[0]
                plan = await run_care_plan(
                    SanitizedCareRequest(
                        persona_id=cardiac["id"],
                        language="en",
                        patient_context=PatientContext(**cardiac["patient_context"]),
                        medications=[RawMedication(**m) for m in cardiac["medications"]],
                        previous_medications=[RawMedication(**m) for m in cardiac["previous_medications"]],
                        discharge_notes=cardiac["synthetic_raw_packet"],
                    )
                )
                exported = export_care_plan_as_fhir_r4(plan)
                rtypes = {e["resource"]["resourceType"] for e in exported["entry"]}
                passed = (
                    exported["resourceType"] == "Bundle"
                    and {"Patient", "MedicationRequest", "DetectedIssue", "CarePlan"}.issubset(rtypes)
                )
                detail = f"bundle_entries={exported['total']}, resourceTypes={sorted(rtypes)}"

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        latencies_ms.append(elapsed_ms)
        results.append(
            {
                "id": case["id"],
                "category": cat,
                "description": case["description"],
                "passed": passed,
                "latency_ms": elapsed_ms,
                "detail": detail,
            }
        )

    category_meta = {
        "med_safety_ddi": "Medication DDI & Duplicate Ingredient Detection",
        "red_flag_recall": "Emergency Red-Flag Recall (EN / ES / HI / KN)",
        "negation_specificity": "Negation & Conditional Specificity (Zero False 911s)",
        "pii_zero_leak": "Synthetic PII Redaction & HIPAA Safe Harbor",
        "multilingual_dosage_parity": "Meaning-Preservation & Prompt-Injection Guard",
        "care_gap_detection": "Care Gap Intelligence Engine (Missing / Conflict / Owner)",
        "med_reconciliation": "Cross-Document Medication Reconciliation",
        "fhir_interoperability": "HL7 FHIR R4 Import / Export Gateway",
    }
    categories_summary: List[Dict[str, Any]] = []
    for key, label in category_meta.items():
        subset = [r for r in results if r["category"] == key]
        p_cnt = sum(1 for r in subset if r["passed"])
        tot = len(subset)
        categories_summary.append(
            {
                "key": key,
                "label": label,
                "passed": p_cnt,
                "total": tot,
                "rate_pct": round((p_cnt / max(1, tot)) * 100.0, 1),
            }
        )

    total_passed = sum(1 for r in results if r["passed"])
    sorted_lat = sorted(latencies_ms)
    p50 = round(statistics.median(sorted_lat), 2) if sorted_lat else 0.0
    p95_idx = min(len(sorted_lat) - 1, int(len(sorted_lat) * 0.95))
    p95 = round(sorted_lat[p95_idx], 2) if sorted_lat else 0.0

    cat_rate = {c["key"]: c["rate_pct"] for c in categories_summary}
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": "caretrace-2.0-eval-65-v2.0",
        "total_cases": len(results),
        "total_passed": total_passed,
        "overall_pass_rate_pct": round((total_passed / max(1, len(results))) * 100.0, 1),
        "headline_metrics": {
            "pii_leak_rate_pct": round(100.0 - cat_rate["pii_zero_leak"], 1),
            "red_flag_recall_pct": cat_rate["red_flag_recall"],
            "negation_specificity_pct": cat_rate["negation_specificity"],
            "ddi_accuracy_pct": cat_rate["med_safety_ddi"],
            "dosage_parity_pct": cat_rate["multilingual_dosage_parity"],
            "care_gap_accuracy_pct": cat_rate["care_gap_detection"],
            "reconciliation_accuracy_pct": cat_rate["med_reconciliation"],
            "fhir_pass_pct": cat_rate["fhir_interoperability"],
            "p50_latency_ms": p50,
            "p95_latency_ms": p95,
        },
        "limitations_note": (
            "Measured strictly on 65 versioned synthetic & adversarial test cases. "
            "Finite synthetic benchmarks do NOT prove clinical validation or universal 0% PII leakage on arbitrary real-world text."
        ),
        "categories": categories_summary,
        "cases": results,
    }

    out_path = API_ROOT / "evals" / "latest_report.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = asyncio.run(run_all_evals())
    print(
        f"CareTrace 2.0 65-Case Eval Complete: {rep['total_passed']}/{rep['total_cases']} "
        f"({rep['overall_pass_rate_pct']}%) | PII Leak (Test Set): {rep['headline_metrics']['pii_leak_rate_pct']}% | "
        f"Red-Flag Recall: {rep['headline_metrics']['red_flag_recall_pct']}% | "
        f"Care Gaps: {rep['headline_metrics']['care_gap_accuracy_pct']}% | "
        f"Reconciliation: {rep['headline_metrics']['reconciliation_accuracy_pct']}% | "
        f"P95 Latency: {rep['headline_metrics']['p95_latency_ms']}ms"
    )
    if rep["total_passed"] != rep["total_cases"]:
        for c in rep["cases"]:
            if not c["passed"]:
                print(f"  FAILED {c['id']}: {c['description']} -> {c['detail']}")
        sys.exit(1)
