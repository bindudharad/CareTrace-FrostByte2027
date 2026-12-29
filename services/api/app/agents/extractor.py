"""Agent 1: Multimodal/FHIR Medication Extractor & NIH RxNorm Normalizer."""

from __future__ import annotations

import asyncio
import re
import time
from typing import List, Tuple

from app.connectors.rxnorm import KNOWN_DRUG_KNOWLEDGE, normalize_drug_rxnorm
from app.models.schemas import (
    AgentTraceStep,
    NormalizedMedication,
    RawMedication,
    SanitizedCareRequest,
)

# Multilingual synonym mappings for What-If natural-language drug detection
MULTILINGUAL_DRUG_ALIASES = {
    "ibuprofeno": "ibuprofen",
    "naproxeno": "naproxen",
    "aspirina": "aspirin",
    "acetaminofen": "acetaminophen",
    "acetaminofén": "acetaminophen",
    "paracetamol": "acetaminophen",
    "apixabán": "apixaban",
    "metformina": "metformin",
    "glipizida": "glipizide",
    "atorvastatina": "atorvastatin",
    "fluticasona": "fluticasone",
    "claritromicina": "clarithromycin",
    "espironolactona": "spironolactone",
    "pepto bismol": "pepto-bismol",
    "pepto-bismol": "pepto-bismol",
    "bismuth": "pepto-bismol",
    "इबुप्रोफेन": "ibuprofen",
    "पैरासिटामोल": "acetaminophen",
    "एस्पिरिन": "aspirin",
}


def parse_medications_from_text(text: str) -> List[RawMedication]:
    """Deterministic fallback parser extracting medications from pasted unstructured discharge text."""
    if not text:
        return []

    found: List[RawMedication] = []
    seen: set[str] = set()
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for line in lines:
        low = line.lower()
        for drug_key in KNOWN_DRUG_KNOWLEDGE:
            if re.search(rf"\b{re.escape(drug_key)}\b", low):
                canonical = KNOWN_DRUG_KNOWLEDGE[drug_key]["generic_name"]
                if canonical in seen:
                    continue
                seen.add(canonical)
                dose_match = re.search(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|units?|puffs?)\b", line, re.IGNORECASE)
                freq_match = re.search(
                    r"\b(?:once\s+daily|twice\s+daily|three\s+times\s+daily|at\s+bedtime|"
                    r"every\s+\d+(?:-\d+)?\s*hours?|as\s+needed|daily|bid|tid|qhs|prn)\b",
                    line,
                    re.IGNORECASE,
                )
                status = "new" if "(new)" in low or "newly started" in low else "continued"
                if "(otc)" in low:
                    status = "otc"
                found.append(
                    RawMedication(
                        raw_name=f"{drug_key.title()} {dose_match.group(0)}" if dose_match else drug_key.title(),
                        dosage=dose_match.group(0) if dose_match else "as directed",
                        frequency=freq_match.group(0).lower() if freq_match else "once daily",
                        status=status,
                        instructions=line[:240],
                    )
                )
    return found


def extract_candidate_drugs_from_query(query: str) -> List[str]:
    """Extract any mentioned brand, generic, OTC, or multilingual drug names from a What-If query.

    Collapses brand+generic synonym pairs like 'Advil (ibuprofen)' or 'Eliquis (apixaban)'
    into a single candidate so parenthetical explanations don't look like two separate bottles,
    while preserving genuine multi-product combos like 'Tylenol and NyQuil' or 'Advil and Motrin'.
    """
    low = query.lower()
    raw_detected: List[str] = []

    for alias, target in MULTILINGUAL_DRUG_ALIASES.items():
        if alias in low and target not in raw_detected:
            raw_detected.append(target)

    for key in sorted(KNOWN_DRUG_KNOWLEDGE.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", low):
            if key not in raw_detected:
                raw_detected.append(key)

    # Collapse redundant (brand, exact_generic) synonym pairs (e.g., "Advil (ibuprofen)")
    deduped: List[str] = []
    single_generics_seen: set[str] = set()
    for token in raw_detected:
        info = KNOWN_DRUG_KNOWLEDGE.get(token)
        if not info:
            deduped.append(token)
            continue
        ingredients = info.get("active_ingredients", [])
        generic = info.get("generic_name", token).lower()
        if len(ingredients) == 1:
            # If the generic name was already seen (or a brand with that exact generic is present
            # and this token IS the generic synonym), collapse the duplicate synonym.
            has_other_token_same_generic = any(
                other != token
                and KNOWN_DRUG_KNOWLEDGE.get(other, {}).get("generic_name", "").lower() == generic
                and len(KNOWN_DRUG_KNOWLEDGE.get(other, {}).get("active_ingredients", [])) == 1
                for other in raw_detected
            )
            if token.lower() == generic and has_other_token_same_generic:
                # Keep the brand name instead of adding both brand + parenthetical generic
                continue
            if generic in single_generics_seen and token.lower() == generic:
                continue
            single_generics_seen.add(generic)
        deduped.append(token)

    return deduped


async def run_agent_1_extractor(
    request: SanitizedCareRequest,
) -> Tuple[List[NormalizedMedication], AgentTraceStep]:
    """Extract medications (deterministic FHIR or text parser) and normalize via NIH RxNorm/RxClass."""
    t0 = time.perf_counter()

    raw_meds = list(request.medications)
    extraction_mode = "deterministic_fhir_schema"
    if not raw_meds and request.discharge_notes:
        raw_meds = parse_medications_from_text(request.discharge_notes)
        extraction_mode = "deterministic_discharge_text_parser"

    norm_results = await asyncio.gather(
        *(normalize_drug_rxnorm(med.raw_name) for med in raw_meds)
    )

    normalized: List[NormalizedMedication] = []
    live_count = 0
    for raw, norm in zip(raw_meds, norm_results):
        if norm.get("source_mode") == "live_api":
            live_count += 1
        rxcui_val = norm.get("rxcui")
        norm_conf = (
            "matched"
            if rxcui_val or norm["generic_name"].lower() in KNOWN_DRUG_KNOWLEDGE
            else "unmatched_needs_review"
        )
        normalized.append(
            NormalizedMedication(
                raw_name=raw.raw_name,
                generic_name=norm["generic_name"],
                rxcui=rxcui_val,
                active_ingredients=norm.get("active_ingredients", [norm["generic_name"]]),
                drug_classes=norm.get("drug_classes", []),
                dosage=raw.dosage,
                frequency=raw.frequency,
                route=raw.route,
                status=raw.status,
                instructions=raw.instructions,
                source_location=raw.source_location,
                source_mode=norm.get("source_mode", "verified_fallback"),
                normalization_confidence=norm_conf,
            )
        )

    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
    trace = AgentTraceStep(
        agent_id="agent_1_extractor",
        name="Agent 1: Extractor & NIH RxNorm Normalizer",
        status="completed",
        duration_ms=duration_ms,
        model_used=f"{extraction_mode} + NIH RxNorm/RxClass REST",
        summary=f"Normalized {len(normalized)} medication(s) to RxCUIs, active ingredients, and RxClass groups ({live_count} live NIH calls).",
        details=[
            f"{m.raw_name} -> {m.generic_name} (RxCUI: {m.rxcui or 'N/A'}, Ingredients: {', '.join(m.active_ingredients)})"
            for m in normalized
        ],
    )
    return normalized, trace
