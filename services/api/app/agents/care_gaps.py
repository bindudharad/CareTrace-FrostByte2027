"""Care Gap Intelligence Engine (Flagship CareTrace 2.0 Differentiator).

Audits supplied discharge notes, medication lists, and cross-document
reconciliation results for completeness, consistency, and clear ownership:
  - missing_information (missing follow-up date, incomplete dose, missing clinic contact)
  - conflicting_information (reconciliation diffs, conflicting follow-up dates)
  - unclear_responsibility (pending labs/imaging without an identified reviewing owner)
  - unresolved_task (unmatched drug review, unconfirmed caregiver monitoring steps)

NOTE: A Care Gap Report is a document-completeness aid, NOT a clinical risk score.
"""

from __future__ import annotations

import re
from typing import List

from app.models.schemas import (
    CareGapItem,
    MedicationComparisonItem,
    NormalizedMedication,
    PatientContext,
)

PENDING_TEST_TRIGGER_RE = re.compile(
    r"\b(?:pending|awaiting|preliminary|to\s+be\s+reviewed|follow\s+up\s+on)\b.*"
    r"\b(?:lab|labs|result|results|panel|bmp|cmp|a1c|inr|culture|echocardiogram|echo|x-?ray|ct|mri|test|biopsy|spirometry)\b",
    re.IGNORECASE,
)

SENTENCE_SPLIT_RE = re.compile(r"(?:\r?\n+|(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<!\bMrs)\.\s+)")

FOLLOW_UP_MENTION_RE = re.compile(
    r"([^\n.]*\b(?:follow-?up|outpatient\s+visit|return\s+visit|appointment|see\s+(?:cardiology|pediatrics|primary\s+care|endocrinology|clinic))\b[^\n.]*)",
    re.IGNORECASE,
)

EXPLICIT_DATE_OR_OFFSET_RE = re.compile(
    r"(?:\[RELATIVE_DATE:\s*DAY_\+\d+\]|\b(?:in\s+\d+\s+(?:days?|weeks?)|within\s+\d+\s+(?:days?|weeks?)|"
    r"day\s*\+\d+|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2})\b)",
    re.IGNORECASE,
)

MISSING_DATE_CUES_RE = re.compile(
    r"\b(?:date\s+(?:not\s+(?:yet\s+)?(?:scheduled|specified|provided|listed)|tbd|pending|unknown)|"
    r"to\s+be\s+scheduled|no\s+date\s+(?:listed|given|supplied)|call\s+to\s+schedule)\b",
    re.IGNORECASE,
)

OWNER_UNSPECIFIED_RE = re.compile(
    r"\b(?:reviewer\s+(?:unspecified|unclear|unknown|not\s+listed)|owner\s+(?:unspecified|unknown|unclear)|"
    r"not\s+specified\s+who|responsible\s+(?:team|clinician|provider)\s+(?:not\s+listed|unclear|unknown))\b",
    re.IGNORECASE,
)

NAMED_OWNER_RE = re.compile(
    r"\b(?:reviewed\s+by|assigned\s+to|managed\s+by|owner\s*:)\s*(?:dr\.|cardiology|pediatrics|primary\s+care|endocrinology|clinic|\[clinician_name\])",
    re.IGNORECASE,
)

MISSING_CONTACT_RE = re.compile(
    r"\b(?:clinic\s+(?:phone|contact|number)\s+(?:not\s+provided|missing|omitted)|no\s+clinic\s+contact)\b",
    re.IGNORECASE,
)

DAY_OFFSET_NUMBERS_RE = re.compile(r"\b(?:in|within)\s+(\d{1,2})\s+days?\b", re.IGNORECASE)


def _extract_location(snippet: str, fallback: str = "Discharge Summary") -> str:
    loc_match = re.search(r"\[((?:Page|Section|FHIR)[^\]]+)\]", snippet)
    if loc_match:
        return loc_match.group(1)
    return fallback


def analyze_care_gaps(
    discharge_notes: str,
    normalized_meds: List[NormalizedMedication],
    comparisons: List[MedicationComparisonItem],
    patient_context: PatientContext,
) -> List[CareGapItem]:
    """Deterministically detect missing, conflicting, unclear, and unresolved care-transition gaps."""
    gaps: List[CareGapItem] = []
    idx = 1

    notes = discharge_notes or ""

    # 1. Missing Follow-Up Appointment Date
    fu_matches = FOLLOW_UP_MENTION_RE.findall(notes)
    missing_fu_date = False
    fu_location = "Discharge Summary (Follow-Up Section)"
    if MISSING_DATE_CUES_RE.search(notes):
        missing_fu_date = True
        fu_location = _extract_location(
            next((m for m in fu_matches if MISSING_DATE_CUES_RE.search(m)), notes),
            "Discharge Summary (Follow-Up Section)",
        )
    elif fu_matches and not any(EXPLICIT_DATE_OR_OFFSET_RE.search(m) for m in fu_matches) and patient_context.follow_up_day_offset is None:
        missing_fu_date = True
        fu_location = _extract_location(fu_matches[0], "Discharge Summary (Follow-Up Section)")

    if missing_fu_date:
        gaps.append(
            CareGapItem(
                gap_id=f"gap_{idx:02d}",
                gap_type="missing_information",
                display_state="missing",
                severity="high",
                requirement="Follow-up appointment date missing",
                description="A post-discharge follow-up appointment is recommended, but no confirmed date or appointment time is supplied in the document.",
                evidence_location=fu_location,
                recommended_next_step="Contact the discharging care team or outpatient clinic to confirm the exact follow-up date and time (CareTrace will not invent a deadline).",
                owner_if_known="Unassigned — confirm with care team",
                due_date_if_explicit=None,
            )
        )
        idx += 1

    # 2. Conflicting Follow-Up Timelines inside supplied documents
    day_offsets = sorted({int(d) for d in DAY_OFFSET_NUMBERS_RE.findall(notes)})
    if len(day_offsets) >= 2:
        gaps.append(
            CareGapItem(
                gap_id=f"gap_{idx:02d}",
                gap_type="conflicting_information",
                display_state="conflicting",
                severity="moderate",
                requirement="Conflicting follow-up timelines across document sections",
                description=(
                    f"Supplied documents list conflicting follow-up windows ({', '.join(f'{d} days' for d in day_offsets)}). "
                    "Clarify which appointment window applies first."
                ),
                evidence_location="Discharge Summary (Multiple Sections)",
                recommended_next_step="Ask the outpatient clinic which follow-up timeframe takes priority.",
                owner_if_known="Outpatient Clinic Scheduling",
                due_date_if_explicit=None,
            )
        )
        idx += 1

    # 3. Pending Laboratory / Diagnostic Results Without Clear Reviewer Ownership
    sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(notes) if s.strip()]
    for cleaned in sentences:
        if not PENDING_TEST_TRIGGER_RE.search(cleaned):
            continue
        loc = _extract_location(cleaned, "Discharge Summary (Pending Results)")
        unclear_owner = bool(OWNER_UNSPECIFIED_RE.search(cleaned) or not NAMED_OWNER_RE.search(cleaned))
        gaps.append(
            CareGapItem(
                gap_id=f"gap_{idx:02d}",
                gap_type="unclear_responsibility" if unclear_owner else "unresolved_task",
                display_state="unclear" if unclear_owner else "pending",
                severity="high" if unclear_owner else "moderate",
                requirement="Pending lab or diagnostic result requires reviewer confirmation",
                description=(
                    f"Source mentions pending result: \"{cleaned[:190]}\". "
                    + (
                        "No responsible clinician or clinic is identified to review and communicate the result."
                        if unclear_owner
                        else "Result is still pending completion and follow-up review."
                    )
                ),
                evidence_location=loc,
                recommended_next_step="Confirm which clinician or clinic will review the pending result and how the patient/caregiver will be notified.",
                owner_if_known=None if unclear_owner else "Outpatient Care Team",
                due_date_if_explicit=None,
            )
        )
        idx += 1

    # 4. Missing Clinic Contact Details
    if MISSING_CONTACT_RE.search(notes):
        gaps.append(
            CareGapItem(
                gap_id=f"gap_{idx:02d}",
                gap_type="missing_information",
                display_state="missing",
                severity="moderate",
                requirement="Outpatient clinic contact details missing",
                description="Discharge instructions mention calling the clinic for questions or non-emergency symptoms, but no callback phone number or portal link is included.",
                evidence_location=_extract_location(notes, "Discharge Summary (Contacts)"),
                recommended_next_step="Obtain the after-hours nurse line and clinic callback number before leaving or via the hospital discharge desk.",
                owner_if_known="Discharging Care Team",
                due_date_if_explicit=None,
            )
        )
        idx += 1

    # 5. Cross-Document Medication Discrepancies -> Conflicting / Needs Professional Review Gaps
    for comp in comparisons:
        if comp.difference_type in ("removed_or_held", "dose_changed", "frequency_changed", "route_changed"):
            gaps.append(
                CareGapItem(
                    gap_id=f"gap_{idx:02d}",
                    gap_type="conflicting_information",
                    display_state="needs_professional_review",
                    severity="high" if comp.difference_type in ("removed_or_held", "dose_changed") else "moderate",
                    requirement=f"Medication discrepancy: {comp.medication_label} ({comp.difference_type.replace('_', ' ')})",
                    description=comp.explanation,
                    evidence_location=" vs. ".join(comp.evidence_locations) or "Previous vs. Discharge List",
                    recommended_next_step=comp.clinician_question,
                    owner_if_known="Prescribing Clinician / Pharmacist",
                    due_date_if_explicit=None,
                )
            )
            idx += 1
        elif comp.difference_type == "unmatched_needs_review":
            gaps.append(
                CareGapItem(
                    gap_id=f"gap_{idx:02d}",
                    gap_type="missing_information",
                    display_state="needs_professional_review",
                    severity="high",
                    requirement=f"Unrecognized medication entry: {comp.medication_label}",
                    description=comp.explanation,
                    evidence_location=", ".join(comp.evidence_locations) or "Uploaded Document",
                    recommended_next_step=comp.clinician_question,
                    owner_if_known="Pharmacist Verification Required",
                    due_date_if_explicit=None,
                )
            )
            idx += 1

    # 6. Incomplete Medication Instructions (Missing explicit dose or frequency)
    for med in normalized_meds:
        if med.dosage.lower() in ("as directed", "unknown", "unspecified", ""):
            gaps.append(
                CareGapItem(
                    gap_id=f"gap_{idx:02d}",
                    gap_type="missing_information",
                    display_state="missing",
                    severity="moderate",
                    requirement=f"Incomplete dose instruction for {med.raw_name}",
                    description=(
                        f"'{med.raw_name}' is listed without an explicit numeric dose/unit in the source document. "
                        "CareTrace will never guess missing doses."
                    ),
                    evidence_location=med.source_location or "Discharge Medication List",
                    recommended_next_step=f"Confirm the exact strength and dose for {med.raw_name} on the pharmacy bottle label or with the pharmacist.",
                    owner_if_known="Pharmacist / Prescribing Clinician",
                    due_date_if_explicit=None,
                )
            )
            idx += 1

    # Sort high -> moderate -> low
    order = {"high": 0, "moderate": 1, "low": 2}
    gaps.sort(key=lambda g: order.get(g.severity, 9))
    return gaps
