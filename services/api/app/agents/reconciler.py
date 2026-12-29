"""Cross-Document Medication Reconciliation Engine (CareTrace 2.0).

Compares Previous Medication Lists against Discharge Medication Lists using
NIH RxNorm normalized generic concepts and active ingredients.

SAFETY BOUNDARY: A difference is NOT automatically an error (a change may be
clinically intentional). CareTrace reports the discrepancy and routes it for
clinician or pharmacist confirmation rather than telling the user to alter meds.
"""

from __future__ import annotations

import asyncio
import re
from typing import Dict, List

from app.connectors.rxnorm import normalize_drug_rxnorm
from app.models.schemas import (
    MedicationComparisonItem,
    NormalizedMedication,
    RawMedication,
)


def _norm_dose(dose: str) -> str:
    return re.sub(r"\s+", " ", (dose or "").strip().lower())


def _norm_freq(freq: str) -> str:
    low = re.sub(r"\s+", " ", (freq or "").strip().lower())
    aliases = {
        "qd": "once daily",
        "1x daily": "once daily",
        "1 time daily": "once daily",
        "bid": "twice daily",
        "2x daily": "twice daily",
        "2 times daily": "twice daily",
        "tid": "three times daily",
        "qhs": "at bedtime",
        "prn": "as needed",
    }
    return aliases.get(low, low)


def _format_instr(raw_name: str, dosage: str, frequency: str, route: str = "oral") -> str:
    return f"{raw_name} — {dosage}, {frequency} ({route})"


async def run_medication_reconciliation(
    previous_meds: List[RawMedication],
    discharge_meds: List[NormalizedMedication],
) -> List[MedicationComparisonItem]:
    """Compare previous medication records against normalized discharge medications."""
    comparisons: List[MedicationComparisonItem] = []
    comp_idx = 1

    # Normalize previous medications concurrently
    prev_norm_results = await asyncio.gather(
        *(normalize_drug_rxnorm(m.raw_name) for m in previous_meds)
    )
    prev_entries = [
        (raw, norm)
        for raw, norm in zip(previous_meds, prev_norm_results)
    ]

    prev_by_generic: Dict[str, tuple[RawMedication, Dict[str, object]]] = {}
    for raw, norm in prev_entries:
        g = str(norm["generic_name"]).lower()
        prev_by_generic[g] = (raw, norm)

    disch_by_generic: Dict[str, NormalizedMedication] = {}
    for med in discharge_meds:
        disch_by_generic[med.generic_name.lower()] = med

    # 1. Check duplicate active ingredients inside discharge list
    ing_to_meds: Dict[str, List[NormalizedMedication]] = {}
    for med in discharge_meds:
        for ing in med.active_ingredients:
            ing_to_meds.setdefault(ing.lower(), []).append(med)

    for ing, meds_list in ing_to_meds.items():
        if len(meds_list) >= 2:
            labels = [m.raw_name for m in meds_list]
            comparisons.append(
                MedicationComparisonItem(
                    comparison_id=f"rec_{comp_idx:02d}",
                    medication_label=" + ".join(labels),
                    normalized_generic=ing,
                    rxcui=meds_list[0].rxcui,
                    difference_type="duplicate_ingredient_candidate",
                    previous_instruction=None,
                    discharge_instruction="; ".join(
                        _format_instr(m.raw_name, m.dosage, m.frequency, m.route) for m in meds_list
                    ),
                    evidence_locations=[m.source_location or "Discharge Medication List" for m in meds_list],
                    review_status="needs_clinician_confirmation",
                    explanation=(
                        f"Duplicate-ingredient candidate detected: multiple listed products contain '{ing}'. "
                        "Confirm with a pharmacist before taking together."
                    ),
                    clinician_question=f"Should both products containing {ing} be taken, or is one intended to replace the other?",
                )
            )
            comp_idx += 1

    # 2. Check every discharge medication vs previous list
    for med in discharge_meds:
        g = med.generic_name.lower()
        disch_loc = med.source_location or "Discharge Medication List"
        disch_instr = _format_instr(med.raw_name, med.dosage, med.frequency, med.route)

        # Unrecognized medication concept check
        if med.rxcui is None and med.normalization_confidence == "unmatched_needs_review":
            comparisons.append(
                MedicationComparisonItem(
                    comparison_id=f"rec_{comp_idx:02d}",
                    medication_label=med.raw_name,
                    normalized_generic=med.generic_name,
                    rxcui=None,
                    difference_type="unmatched_needs_review",
                    previous_instruction=None,
                    discharge_instruction=disch_instr,
                    evidence_locations=[disch_loc],
                    review_status="human_review_required",
                    explanation=(
                        f"'{med.raw_name}' could not be confidently matched to a standard NIH RxNorm concept. "
                        "CareTrace will not guess its clinical class or safety — pharmacist review required."
                    ),
                    clinician_question=f"Can you verify the exact spelling, generic name, and dosing instructions for '{med.raw_name}'?",
                )
            )
            comp_idx += 1
            continue

        if g not in prev_by_generic:
            if previous_meds or med.status == "new":
                comparisons.append(
                    MedicationComparisonItem(
                        comparison_id=f"rec_{comp_idx:02d}",
                        medication_label=med.raw_name,
                        normalized_generic=med.generic_name,
                        rxcui=med.rxcui,
                        difference_type="newly_added",
                        previous_instruction="Not listed on previous medication record",
                        discharge_instruction=disch_instr,
                        evidence_locations=["Previous Medication List", disch_loc],
                        review_status="needs_clinician_confirmation",
                        explanation=(
                            f"Newly added on discharge record ({med.dosage}, {med.frequency}). "
                            "Confirm start timing and whether any prior medication should be paused."
                        ),
                        clinician_question=f"When should we start {med.raw_name} ({med.dosage}), and does it replace any home medicine?",
                    )
                )
                comp_idx += 1
            continue

        prev_raw, _ = prev_by_generic[g]
        prev_loc = prev_raw.source_location or "Previous Medication List"
        prev_instr = _format_instr(prev_raw.raw_name, prev_raw.dosage, prev_raw.frequency, prev_raw.route)

        if _norm_dose(prev_raw.dosage) != _norm_dose(med.dosage):
            comparisons.append(
                MedicationComparisonItem(
                    comparison_id=f"rec_{comp_idx:02d}",
                    medication_label=med.raw_name,
                    normalized_generic=med.generic_name,
                    rxcui=med.rxcui,
                    difference_type="dose_changed",
                    previous_instruction=prev_instr,
                    discharge_instruction=disch_instr,
                    evidence_locations=[prev_loc, disch_loc],
                    review_status="needs_clinician_confirmation",
                    explanation=(
                        f"Dose difference detected between previous record ({prev_raw.dosage}) and discharge record ({med.dosage}). "
                        "A change may be intentional — confirm the current pill strength before taking."
                    ),
                    clinician_question=f"Was {med.generic_name.title()} intentionally changed from {prev_raw.dosage} to {med.dosage}, and do we need a new bottle?",
                )
            )
            comp_idx += 1
        elif _norm_freq(prev_raw.frequency) != _norm_freq(med.frequency):
            comparisons.append(
                MedicationComparisonItem(
                    comparison_id=f"rec_{comp_idx:02d}",
                    medication_label=med.raw_name,
                    normalized_generic=med.generic_name,
                    rxcui=med.rxcui,
                    difference_type="frequency_changed",
                    previous_instruction=prev_instr,
                    discharge_instruction=disch_instr,
                    evidence_locations=[prev_loc, disch_loc],
                    review_status="needs_clinician_confirmation",
                    explanation=(
                        f"Schedule difference detected: previous record says '{prev_raw.frequency}', discharge record says '{med.frequency}'. "
                        "Confirm intended daily schedule with the clinician or pharmacist."
                    ),
                    clinician_question=f"Should {med.generic_name.title()} now be taken {med.frequency} instead of {prev_raw.frequency}?",
                )
            )
            comp_idx += 1
        elif (prev_raw.route or "oral").lower() != (med.route or "oral").lower():
            comparisons.append(
                MedicationComparisonItem(
                    comparison_id=f"rec_{comp_idx:02d}",
                    medication_label=med.raw_name,
                    normalized_generic=med.generic_name,
                    rxcui=med.rxcui,
                    difference_type="route_changed",
                    previous_instruction=prev_instr,
                    discharge_instruction=disch_instr,
                    evidence_locations=[prev_loc, disch_loc],
                    review_status="needs_clinician_confirmation",
                    explanation=f"Route changed from '{prev_raw.route}' to '{med.route}'. Confirm administration method.",
                    clinician_question=f"Please confirm the correct administration route for {med.raw_name}.",
                )
            )
            comp_idx += 1
        else:
            comparisons.append(
                MedicationComparisonItem(
                    comparison_id=f"rec_{comp_idx:02d}",
                    medication_label=med.raw_name,
                    normalized_generic=med.generic_name,
                    rxcui=med.rxcui,
                    difference_type="unchanged",
                    previous_instruction=prev_instr,
                    discharge_instruction=disch_instr,
                    evidence_locations=[prev_loc, disch_loc],
                    review_status="consistent",
                    explanation="Dose, frequency, and route match consistently across both documents.",
                    clinician_question="",
                )
            )
            comp_idx += 1

    # 3. Check medications on previous list absent from discharge list (omitted / stopped / held)
    for g, (prev_raw, prev_norm) in prev_by_generic.items():
        if g not in disch_by_generic:
            prev_loc = prev_raw.source_location or "Previous Medication List"
            comparisons.append(
                MedicationComparisonItem(
                    comparison_id=f"rec_{comp_idx:02d}",
                    medication_label=prev_raw.raw_name,
                    normalized_generic=g,
                    rxcui=str(prev_norm.get("rxcui")) if prev_norm.get("rxcui") else None,
                    difference_type="removed_or_held",
                    previous_instruction=_format_instr(
                        prev_raw.raw_name, prev_raw.dosage, prev_raw.frequency, prev_raw.route
                    ),
                    discharge_instruction="Not listed on discharge medication summary",
                    evidence_locations=[prev_loc, "Discharge Medication List"],
                    review_status="needs_clinician_confirmation",
                    explanation=(
                        f"'{prev_raw.raw_name}' appears on the previous medication list but is absent from the discharge list. "
                        "This may be an intentional stop (for example, to prevent interaction with a new prescription) or an omission — confirm before restarting or stopping."
                    ),
                    clinician_question=f"Was {prev_raw.raw_name} intentionally stopped at discharge, or should it be continued?",
                )
            )
            comp_idx += 1

    # Sort actionable discrepancies first
    priority = {
        "duplicate_ingredient_candidate": 0,
        "unmatched_needs_review": 1,
        "removed_or_held": 2,
        "dose_changed": 3,
        "frequency_changed": 4,
        "route_changed": 5,
        "newly_added": 6,
        "unchanged": 7,
    }
    comparisons.sort(key=lambda c: priority.get(c.difference_type, 9))
    return comparisons
