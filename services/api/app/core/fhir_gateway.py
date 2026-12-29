"""HL7 FHIR R4 Interoperability Gateway (Synthetic Bundle Import & Validated Export).

Supports importing Patient (generalized immediately to HIPAA Safe Harbor age band),
MedicationRequest, Condition, Observation, DiagnosticReport, and CarePlan resources,
and exporting a CareTrace CarePlan + Reconciliation + Gap summary as a FHIR R4 Bundle.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.core.pii_gate import dob_to_safe_harbor_age_band, enforce_pii_gate
from app.models.schemas import (
    CarePlanResponse,
    PatientContext,
    RawMedication,
    RedactionItem,
    RedactionReceipt,
)


def parse_fhir_r4_bundle(bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Parse a synthetic HL7 FHIR R4 Bundle into CareTrace's de-identified schema."""
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        raise ValueError("Invalid HL7 FHIR R4 payload: root resourceType must be 'Bundle'.")

    entries = bundle.get("entry") or []
    age_band = "65-69"
    sex = "U"
    conditions_icd10: List[str] = []
    condition_names: List[str] = []
    allergies: List[str] = []
    medications: List[RawMedication] = []
    notes_lines: List[str] = []
    redaction_items: List[RedactionItem] = []
    fields_masked: List[str] = []
    resource_counts: Dict[str, int] = {}

    for idx, entry in enumerate(entries, start=1):
        res = entry.get("resource") if isinstance(entry, dict) else None
        if not isinstance(res, dict):
            continue
        rtype = res.get("resourceType", "Unknown")
        rid = res.get("id", f"entry-{idx}")
        resource_counts[rtype] = resource_counts.get(rtype, 0) + 1

        if rtype == "Patient":
            # Immediately generalize DOB and discard name/address/telecom!
            if res.get("name"):
                fields_masked.append("fhir_patient_name")
                redaction_items.append(
                    RedactionItem(
                        field="fhir_patient_name",
                        original_preview="[FHIR Patient.name object]",
                        sanitized="[PATIENT_NAME]",
                        rule="HIPAA Safe Harbor #1 (FHIR Patient.name stripped)",
                    )
                )
            if res.get("telecom") or res.get("address"):
                fields_masked.append("fhir_contact_address")
                redaction_items.append(
                    RedactionItem(
                        field="fhir_contact_address",
                        original_preview="[FHIR telecom/address]",
                        sanitized="[REDACTED]",
                        rule="HIPAA Safe Harbor #2/#4 (FHIR contact/address stripped)",
                    )
                )
            if res.get("birthDate"):
                raw_dob = str(res["birthDate"])
                band_token = dob_to_safe_harbor_age_band(raw_dob)
                age_band = band_token.replace("[AGE_BAND:", "").replace("]", "").strip()
                fields_masked.append("dob_to_age_band")
                redaction_items.append(
                    RedactionItem(
                        field="dob_to_age_band",
                        original_preview=raw_dob,
                        sanitized=band_token,
                        rule="HIPAA Safe Harbor #3 (FHIR birthDate -> Age Band)",
                    )
                )
            if res.get("gender"):
                sex = str(res["gender"])[0].upper()

        elif rtype == "Condition":
            code_obj = res.get("code", {})
            codings = code_obj.get("coding") or []
            display = code_obj.get("text")
            for c in codings:
                if c.get("code"):
                    conditions_icd10.append(str(c["code"]))
                if not display and c.get("display"):
                    display = str(c["display"])
            if display:
                condition_names.append(display)

        elif rtype == "AllergyIntolerance":
            code_obj = res.get("code", {})
            text = code_obj.get("text") or (
                code_obj.get("coding", [{}])[0].get("display") if code_obj.get("coding") else None
            )
            if text:
                allergies.append(str(text))

        elif rtype == "MedicationRequest":
            med_cc = res.get("medicationCodeableConcept", {})
            med_name = med_cc.get("text") or (
                med_cc.get("coding", [{}])[0].get("display") if med_cc.get("coding") else "Unknown Medication"
            )
            dosage_list = res.get("dosageInstruction") or []
            dosage_text = dosage_list[0].get("text", "") if dosage_list else ""
            dose_qty = ""
            if dosage_list and dosage_list[0].get("doseAndRate"):
                dq = dosage_list[0]["doseAndRate"][0].get("doseQuantity", {})
                if dq.get("value") is not None:
                    dose_qty = f"{dq['value']} {dq.get('unit', 'mg')}".strip()

            raw_status = str(res.get("status", "active")).lower()
            mapped_status = "stopped" if raw_status in ("stopped", "cancelled") else "continued"
            if res.get("intent") == "order" and "new" in dosage_text.lower():
                mapped_status = "new"

            medications.append(
                RawMedication(
                    raw_name=str(med_name),
                    dosage=dose_qty or "as directed",
                    frequency=dosage_text[:80] if dosage_text else "once daily",
                    status=mapped_status,  # type: ignore[arg-type]
                    instructions=dosage_text or None,
                    source_location=f"FHIR MedicationRequest/{rid}",
                )
            )

        elif rtype in ("DiagnosticReport", "Observation"):
            status = res.get("status", "unknown")
            code_text = res.get("code", {}).get("text") or (
                res.get("code", {}).get("coding", [{}])[0].get("display")
                if res.get("code", {}).get("coding")
                else rtype
            )
            if status in ("preliminary", "registered", "partial"):
                notes_lines.append(
                    f"[FHIR {rtype}/{rid}] Pending test result: {code_text} (status: {status}; reviewing clinician unspecified)."
                )
            else:
                notes_lines.append(f"[FHIR {rtype}/{rid}] {code_text} (status: {status}).")

        elif rtype == "CarePlan":
            title = res.get("title") or res.get("description") or "Discharge Care Plan"
            notes_lines.append(f"[FHIR CarePlan/{rid}] {title}")
            for act in res.get("activity") or []:
                detail = act.get("detail", {})
                desc = detail.get("description")
                if desc:
                    notes_lines.append(f"[FHIR CarePlan/{rid}] Follow-up instruction: {desc}")

    notes_raw = "\n".join(notes_lines)
    sanitized_notes, text_receipt = enforce_pii_gate(notes_raw)
    combined_items = redaction_items + text_receipt.redaction_items
    combined_fields = list(dict.fromkeys(fields_masked + text_receipt.fields_masked))

    receipt = RedactionReceipt(
        scrubbed_client_side=False,
        scrubbed_server_side=True,
        fields_masked=combined_fields,
        pii_entities_detected=len(combined_items),
        pii_tokens_remaining=text_receipt.pii_tokens_remaining,
        safe_harbor_applied=True,
        redaction_items=combined_items,
    )

    return {
        "fhir_version": "R4",
        "resource_counts": resource_counts,
        "patient_context": PatientContext(
            age_band=age_band,
            sex=sex,
            conditions_icd10=list(dict.fromkeys(conditions_icd10)),
            condition_names=list(dict.fromkeys(condition_names)),
            allergies=list(dict.fromkeys(allergies)),
        ).model_dump(),
        "medications": [m.model_dump() for m in medications],
        "discharge_notes": sanitized_notes,
        "privacy_receipt": receipt.model_dump(),
    }


def export_care_plan_as_fhir_r4(plan: CarePlanResponse) -> Dict[str, Any]:
    """Export a CareTrace care plan, reconciliation diffs, and care gaps as a valid HL7 FHIR R4 Bundle."""
    now_iso = datetime.now(timezone.utc).isoformat()
    bundle_id = f"caretrace-r4-{uuid.uuid4().hex[:8]}"
    entries: List[Dict[str, Any]] = []

    # 1. De-identified Synthetic Patient Stub (HIPAA Safe Harbor)
    entries.append(
        {
            "fullUrl": f"urn:uuid:patient-{plan.case_id}",
            "resource": {
                "resourceType": "Patient",
                "id": f"synthetic-{plan.case_id}",
                "meta": {
                    "security": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/v3-Confidentiality",
                            "code": "L",
                            "display": "De-identified Synthetic Record (HIPAA Safe Harbor)",
                        }
                    ]
                },
                "extension": [
                    {
                        "url": "https://caretrace.demo/fhir/StructureDefinition/safe-harbor-age-band",
                        "valueString": plan.clinician_brief.age_band,
                    }
                ],
            },
        }
    )

    # 2. Normalized MedicationRequest Resources (with NIH RxNorm coding)
    for idx, med in enumerate(plan.normalized_medications, start=1):
        coding = []
        if med.rxcui:
            coding.append(
                {
                    "system": "http://www.nlm.nih.gov/research/umls/rxnorm",
                    "code": med.rxcui,
                    "display": med.generic_name,
                }
            )
        entries.append(
            {
                "fullUrl": f"urn:uuid:medreq-{idx}",
                "resource": {
                    "resourceType": "MedicationRequest",
                    "id": f"medreq-{idx}",
                    "status": "stopped" if med.status == "stopped" else "active",
                    "intent": "plan",
                    "subject": {"reference": f"Patient/synthetic-{plan.case_id}"},
                    "medicationCodeableConcept": {
                        "coding": coding,
                        "text": med.raw_name,
                    },
                    "dosageInstruction": [
                        {
                            "text": f"{med.dosage} — {med.frequency} ({med.route})",
                        }
                    ],
                },
            }
        )

    # 3. DetectedIssue Resources for Safety Findings & Medication Reconciliation Discrepancies
    for idx, finding in enumerate(plan.safety_findings, start=1):
        entries.append(
            {
                "fullUrl": f"urn:uuid:issue-safety-{idx}",
                "resource": {
                    "resourceType": "DetectedIssue",
                    "id": f"safety-{idx}",
                    "status": "preliminary",
                    "severity": finding.severity,
                    "detail": f"{finding.title}: {finding.caregiver_guidance}",
                    "reference": finding.provenance.source_url,
                },
            }
        )

    for idx, comp in enumerate(plan.medication_comparisons, start=1):
        if comp.difference_type == "unchanged":
            continue
        entries.append(
            {
                "fullUrl": f"urn:uuid:issue-recon-{idx}",
                "resource": {
                    "resourceType": "DetectedIssue",
                    "id": f"reconciliation-{idx}",
                    "status": "preliminary",
                    "code": {"text": f"Medication Reconciliation Difference: {comp.difference_type}"},
                    "detail": f"{comp.medication_label} — {comp.explanation} (Question: {comp.clinician_question})",
                },
            }
        )

    # 4. FHIR CarePlan & Task Resources for Care Gaps
    entries.append(
        {
            "fullUrl": f"urn:uuid:careplan-{plan.case_id}",
            "resource": {
                "resourceType": "CarePlan",
                "id": f"careplan-{plan.case_id}",
                "status": "draft",
                "intent": "proposal",
                "title": "CareTrace Verified Post-Discharge Care Plan (Synthetic Prototype)",
                "description": plan.disclaimer,
                "created": now_iso,
                "subject": {"reference": f"Patient/synthetic-{plan.case_id}"},
                "activity": [
                    {
                        "detail": {
                            "status": "not-started",
                            "description": f"[{gap.display_state.upper()}] {gap.requirement}: {gap.recommended_next_step}",
                        }
                    }
                    for gap in plan.care_gaps
                ],
            },
        }
    )

    return {
        "resourceType": "Bundle",
        "id": bundle_id,
        "type": "collection",
        "timestamp": now_iso,
        "meta": {
            "tag": [
                {
                    "system": "https://caretrace.demo/fhir/tags",
                    "code": "synthetic-educational-prototype",
                    "display": "100% Synthetic CareTrace 2.0 Export (Not Clinical Advice)",
                }
            ]
        },
        "total": len(entries),
        "entry": entries,
    }
