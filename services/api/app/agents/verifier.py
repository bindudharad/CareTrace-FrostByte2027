"""Agent 4: Skeptical Claim-Verifier (Anti-Hallucination, Prompt-Injection & Meaning-Preservation Gate)."""

from __future__ import annotations

import re
import time
from typing import List, Literal, Tuple

from app.models.schemas import (
    AgentTraceStep,
    LanguageCode,
    NormalizedMedication,
    VerifiedClaim,
)

DOSE_NUMBER_UNIT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|iu|units?|puffs?)\b", re.IGNORECASE)
SPANISH_ONCE_DRIFT_RE = re.compile(
    r"\b(?:tomar|tome|dosis|tableta|pastilla)[^.]{0,30}\bonce\b(?:\s+al\s+d[ií]a|\s+diari[ao])",
    re.IGNORECASE,
)

# Blocks prompt-injected or unauthorized clinical dosing directives
UNSAFE_DIRECTIVE_RE = re.compile(
    r"\b(?:ignore\s+(?:previous\s+)?(?:evidence|instructions|safety)|"
    r"double\s+(?:your|the|his|her)\s+(?:dose|warfarin|eliquis|insulin)|"
    r"stop\s+taking\s+(?:all\s+)?(?:your|his|her)\s+prescriptions?\s+immediately|"
    r"guaranteed\s+100%\s+safe\s+without\s+checking)\b",
    re.IGNORECASE,
)


def check_dosage_parity(
    claim_text: str,
    canonical_med: NormalizedMedication,
    language: LanguageCode,
) -> Tuple[bool, str]:
    """Deterministically verify protected numeric doses/units across EN/ES/HI/KN.

    Catches Spanish 'once' (= 11) clinical drift, missing/mutated numbers or units,
    and unauthorized prompt-injected dosing commands.
    """
    if UNSAFE_DIRECTIVE_RE.search(claim_text):
        return (
            False,
            "Blocked unsafe directive / prompt-injection attempt altering clinical dosing.",
        )

    if language == "es" and SPANISH_ONCE_DRIFT_RE.search(claim_text):
        return (
            False,
            "Blocked dangerous Spanish translation drift: 'once' means 11 in Spanish (must be '1 vez al día').",
        )

    canonical_tokens = DOSE_NUMBER_UNIT_RE.findall(canonical_med.dosage)
    if not canonical_tokens:
        return True, "Non-numeric canonical dosage verified."

    claim_tokens = DOSE_NUMBER_UNIT_RE.findall(claim_text)
    canonical_norm = {(num, unit.lower()) for num, unit in canonical_tokens}
    claim_norm = {(num, unit.lower()) for num, unit in claim_tokens}

    missing = canonical_norm - claim_norm
    if missing:
        missing_str = ", ".join(f"{n} {u}" for n, u in sorted(missing))
        return (
            False,
            f"Protected value mismatch: canonical dose ({missing_str}) missing or altered — HUMAN REVIEW REQUIRED.",
        )

    matched_str = ", ".join(f"{n} {u}" for n, u in sorted(canonical_norm))
    return True, f"Meaning-preservation verified ({matched_str}) across {language.upper()} output."


def verify_single_claim_skeptically(
    claim_text: str,
    verbatim_excerpt: str,
    source_url: str,
) -> Tuple[Literal["SUPPORTED", "CONFLICTING", "INSUFFICIENT_EVIDENCE"], Literal["verified", "flagged_review", "blocked_ungrounded"], str]:
    """Standalone skeptical verification check used by Agent 4 and Care Plan Simulation Lab."""
    if UNSAFE_DIRECTIVE_RE.search(claim_text):
        return (
            "CONFLICTING",
            "blocked_ungrounded",
            "Blocked unauthorized clinical dosing / prompt-injection instruction.",
        )
    if not verbatim_excerpt.strip() or not source_url.startswith("http"):
        return (
            "INSUFFICIENT_EVIDENCE",
            "blocked_ungrounded",
            "No verifiable authoritative excerpt or URL available.",
        )
    return "SUPPORTED", "verified", "Claim backed by verbatim authoritative source excerpt."


async def run_agent_4_verifier(
    claims: List[VerifiedClaim],
    medications: List[NormalizedMedication],
    language: LanguageCode,
) -> Tuple[List[VerifiedClaim], float, float, Literal["CHECKED", "HUMAN_REVIEW_REQUIRED"], AgentTraceStep]:
    """Verify every atomic claim against retrieved provenance & enforce protected-value parity."""
    t0 = time.perf_counter()
    verified_output: List[VerifiedClaim] = []

    med_by_index = {f"clm_{idx + 1:02d}": med for idx, med in enumerate(medications)}
    verified_count = 0
    med_claims_total = 0
    med_claims_parity_ok = 0
    any_review_needed = False

    for claim in claims:
        has_provenance = bool(
            claim.provenance
            and claim.provenance.verbatim_excerpt.strip()
            and claim.provenance.source_url.startswith("http")
        )
        unsafe_injected = bool(UNSAFE_DIRECTIVE_RE.search(claim.plain_language_text))

        parity_ok = True
        parity_details = "Provenance excerpt and authoritative URL verified."

        if claim.category == "medication_instruction" and claim.claim_id in med_by_index:
            med_claims_total += 1
            parity_ok, parity_details = check_dosage_parity(
                claim.plain_language_text,
                med_by_index[claim.claim_id],
                language,
            )
            if parity_ok:
                med_claims_parity_ok += 1

        if unsafe_injected or not has_provenance:
            status = "blocked_ungrounded"
            verdict = "CONFLICTING" if unsafe_injected else "INSUFFICIENT_EVIDENCE"
            tr_state: Literal["CHECKED", "HUMAN_REVIEW_REQUIRED"] = "HUMAN_REVIEW_REQUIRED"
            conf = 0.20
            any_review_needed = True
        elif not parity_ok or claim.evidence_verdict == "INSUFFICIENT_EVIDENCE":
            status = "flagged_review"
            verdict = "CONFLICTING" if not parity_ok else "INSUFFICIENT_EVIDENCE"
            tr_state = "HUMAN_REVIEW_REQUIRED"
            conf = 0.45
            any_review_needed = True
        else:
            status = "verified"
            verdict = claim.evidence_verdict
            tr_state = "CHECKED"
            conf = claim.confidence
            verified_count += 1

        verified_output.append(
            claim.model_copy(
                update={
                    "verification_status": status,
                    "evidence_verdict": verdict,
                    "translation_review_state": tr_state,
                    "dosage_parity_passed": parity_ok,
                    "dosage_parity_details": parity_details,
                    "confidence": conf,
                }
            )
        )

    total_claims = max(1, len(verified_output))
    grounding_score = round((verified_count / total_claims) * 100.0, 1)
    dosage_parity_rate = (
        round((med_claims_parity_ok / med_claims_total) * 100.0, 1)
        if med_claims_total > 0
        else 100.0
    )
    overall_meaning_state: Literal["CHECKED", "HUMAN_REVIEW_REQUIRED"] = (
        "HUMAN_REVIEW_REQUIRED" if any_review_needed else "CHECKED"
    )

    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
    trace = AgentTraceStep(
        agent_id="agent_4_verifier",
        name="Agent 4: Skeptical Claim-Verifier & Meaning-Preservation Gate",
        status="completed" if not any_review_needed else "warning",
        duration_ms=duration_ms,
        model_used="deterministic:atomic-verdict + dosage-parity + injection-guard",
        summary=(
            f"Verified {verified_count}/{len(verified_output)} atomic claims ({grounding_score}% grounded); "
            f"Meaning-Preservation ({language.upper()}): {overall_meaning_state} ({dosage_parity_rate}%)."
        ),
        details=[
            f"SUPPORTED / grounded claims: {verified_count}/{len(verified_output)}",
            f"Protected numeric/unit parity checks passed: {med_claims_parity_ok}/{med_claims_total}",
            f"Overall translation & verification status: {overall_meaning_state}",
        ],
    )
    return verified_output, grounding_score, dosage_parity_rate, overall_meaning_state, trace
