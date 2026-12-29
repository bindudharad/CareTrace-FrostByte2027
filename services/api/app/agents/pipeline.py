"""CareTrace 2.0 Orchestrator: Full Pipeline, SSE Streaming, Care Gaps, Reconciliation, What-If & Teach-Back."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import AsyncGenerator, Dict, List

from app.agents.care_gaps import analyze_care_gaps
from app.agents.extractor import extract_candidate_drugs_from_query, run_agent_1_extractor
from app.agents.planner import DISCLAIMERS, run_agent_3_planner
from app.agents.reconciler import run_medication_reconciliation
from app.agents.retriever import run_hybrid_safety_engine
from app.agents.verifier import run_agent_4_verifier
from app.connectors.rxnorm import normalize_drug_rxnorm
from app.core.database import log_audit_event, seed_tasks_from_care_gaps
from app.core.pii_gate import enforce_pii_gate
from app.core.red_flags import check_emergency_red_flags
from app.models.schemas import (
    CarePlanResponse,
    NormalizedMedication,
    SanitizedCareRequest,
    TeachBackEvaluateRequest,
    TeachBackEvaluateResponse,
    TeachBackFeedbackItem,
    VerifiedClaim,
    WhatIfRequest,
    WhatIfResponse,
)


def _sse_event(event_type: str, data: Dict[str, object]) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def run_care_plan(request: SanitizedCareRequest) -> CarePlanResponse:
    """Execute the complete CareTrace 2.0 pipeline (Privacy + 4 Agents + Reconciliation + Care Gaps + Continuity)."""
    t_total = time.perf_counter()
    req_id = f"ct_{uuid.uuid4().hex[:10]}"
    case_id = request.persona_id or f"case_{uuid.uuid4().hex[:8]}"

    # Layer 1: Zero-Trust PII Assertion Gate
    sanitized_notes, privacy_receipt = enforce_pii_gate(
        request.discharge_notes,
        request.redaction_receipt,
    )
    clean_req = request.model_copy(
        update={"discharge_notes": sanitized_notes, "redaction_receipt": privacy_receipt}
    )

    # Agent 1: Extractor & RxNorm Normalizer
    norm_meds, trace_1 = await run_agent_1_extractor(clean_req)

    # Agent 2: Hybrid Evidence Retrieval + Cross-Document Medication Reconciliation (concurrent!)
    (enriched_meds, findings, cond_guides, trace_2), comparisons = await asyncio.gather(
        run_hybrid_safety_engine(
            norm_meds,
            clean_req.patient_context,
            language=clean_req.language,
        ),
        run_medication_reconciliation(
            clean_req.previous_medications,
            norm_meds,
        ),
    )

    # Care Gap Intelligence Engine (deterministic completeness & conflict audit)
    care_gaps = analyze_care_gaps(
        sanitized_notes,
        enriched_meds,
        comparisons,
        clean_req.patient_context,
    )

    # Sync actionable gaps into persistent follow-up continuity tracker
    seed_tasks_from_care_gaps(case_id, care_gaps)

    # Agent 3: Multilingual Plain-Language Caregiver Planner
    (
        candidate_claims,
        daily_schedule,
        when_to_call_911,
        teach_back_questions,
        clinician_brief,
        provider_used,
        trace_3,
    ) = await run_agent_3_planner(
        enriched_meds,
        findings,
        comparisons,
        care_gaps,
        cond_guides,
        clean_req.patient_context,
        language=clean_req.language,
    )

    # Agent 4: Skeptical Claim-Verifier & Meaning-Preservation Gate
    (
        verified_claims,
        grounding_score,
        dosage_parity_rate,
        meaning_state,
        trace_4,
    ) = await run_agent_4_verifier(
        candidate_claims,
        enriched_meds,
        language=clean_req.language,
    )

    log_audit_event(
        case_id,
        "CareTracePipeline",
        "care_plan_generated",
        f"Lang={clean_req.language.upper()}, Meds={len(enriched_meds)}, Gaps={len(care_gaps)}, Diffs={len(comparisons)}, Meaning={meaning_state}",
    )

    total_ms = max(1, int((time.perf_counter() - t_total) * 1000))
    return CarePlanResponse(
        request_id=req_id,
        case_id=case_id,
        language=clean_req.language,
        persona_id=clean_req.persona_id,
        privacy_receipt=privacy_receipt,
        normalized_medications=enriched_meds,
        medication_comparisons=comparisons,
        care_gaps=care_gaps,
        safety_findings=findings,
        verified_claims=verified_claims,
        daily_schedule=daily_schedule,
        when_to_call_911=when_to_call_911,
        teach_back_questions=teach_back_questions,
        clinician_brief=clinician_brief,
        agent_traces=[trace_1, trace_2, trace_3, trace_4],
        llm_provider_used=provider_used,
        total_duration_ms=total_ms,
        grounding_score=grounding_score,
        dosage_parity_rate=dosage_parity_rate,
        meaning_preservation_state=meaning_state,
        disclaimer=DISCLAIMERS.get(clean_req.language, DISCLAIMERS["en"]),
    )


async def stream_care_plan(request: SanitizedCareRequest) -> AsyncGenerator[str, None]:
    """Stream live 4-agent + Care Gap + Reconciliation execution events via Server-Sent Events (SSE)."""
    t_total = time.perf_counter()
    req_id = f"ct_{uuid.uuid4().hex[:10]}"
    case_id = request.persona_id or f"case_{uuid.uuid4().hex[:8]}"

    # Layer 1
    sanitized_notes, privacy_receipt = enforce_pii_gate(
        request.discharge_notes,
        request.redaction_receipt,
    )
    clean_req = request.model_copy(
        update={"discharge_notes": sanitized_notes, "redaction_receipt": privacy_receipt}
    )
    yield _sse_event(
        "privacy_verified",
        {"request_id": req_id, "receipt": privacy_receipt.model_dump()},
    )

    # Agent 1
    yield _sse_event("agent_start", {"agent_id": "agent_1_extractor", "name": "Agent 1: Extractor & NIH RxNorm Normalizer"})
    norm_meds, trace_1 = await run_agent_1_extractor(clean_req)
    yield _sse_event("agent_complete", trace_1.model_dump())

    # Agent 2 + Reconciliation
    yield _sse_event("agent_start", {"agent_id": "agent_2_retriever", "name": "Agent 2: FDA/NIH Evidence & Med Reconciliation"})
    (enriched_meds, findings, cond_guides, trace_2), comparisons = await asyncio.gather(
        run_hybrid_safety_engine(
            norm_meds,
            clean_req.patient_context,
            language=clean_req.language,
        ),
        run_medication_reconciliation(
            clean_req.previous_medications,
            norm_meds,
        ),
    )
    yield _sse_event("agent_complete", trace_2.model_dump())

    # Agent 3 + Care Gaps
    yield _sse_event("agent_start", {"agent_id": "agent_3_planner", "name": "Agent 3: Multilingual Planner & Care Gaps"})
    care_gaps = analyze_care_gaps(
        sanitized_notes,
        enriched_meds,
        comparisons,
        clean_req.patient_context,
    )
    seed_tasks_from_care_gaps(case_id, care_gaps)
    (
        candidate_claims,
        daily_schedule,
        when_to_call_911,
        teach_back_questions,
        clinician_brief,
        provider_used,
        trace_3,
    ) = await run_agent_3_planner(
        enriched_meds,
        findings,
        comparisons,
        care_gaps,
        cond_guides,
        clean_req.patient_context,
        language=clean_req.language,
    )
    yield _sse_event("agent_complete", trace_3.model_dump())

    # Agent 4
    yield _sse_event("agent_start", {"agent_id": "agent_4_verifier", "name": "Agent 4: Skeptical Claim-Verifier & Meaning Gate"})
    (
        verified_claims,
        grounding_score,
        dosage_parity_rate,
        meaning_state,
        trace_4,
    ) = await run_agent_4_verifier(
        candidate_claims,
        enriched_meds,
        language=clean_req.language,
    )
    yield _sse_event("agent_complete", trace_4.model_dump())

    total_ms = max(1, int((time.perf_counter() - t_total) * 1000))
    response = CarePlanResponse(
        request_id=req_id,
        case_id=case_id,
        language=clean_req.language,
        persona_id=clean_req.persona_id,
        privacy_receipt=privacy_receipt,
        normalized_medications=enriched_meds,
        medication_comparisons=comparisons,
        care_gaps=care_gaps,
        safety_findings=findings,
        verified_claims=verified_claims,
        daily_schedule=daily_schedule,
        when_to_call_911=when_to_call_911,
        teach_back_questions=teach_back_questions,
        clinician_brief=clinician_brief,
        agent_traces=[trace_1, trace_2, trace_3, trace_4],
        llm_provider_used=provider_used,
        total_duration_ms=total_ms,
        grounding_score=grounding_score,
        dosage_parity_rate=dosage_parity_rate,
        meaning_preservation_state=meaning_state,
        disclaimer=DISCLAIMERS.get(clean_req.language, DISCLAIMERS["en"]),
    )
    yield _sse_event("final_result", response.model_dump())


async def run_what_if(request: WhatIfRequest) -> WhatIfResponse:
    """Interactive What-If Safety Simulator: Red-Flag Firewall FIRST, then 3-Tier Drug Safety Check."""
    t0 = time.perf_counter()
    lang = request.language
    disclaimer = DISCLAIMERS.get(lang, DISCLAIMERS["en"])

    sanitized_query, privacy_receipt = enforce_pii_gate(request.query, request.redaction_receipt)

    active_med_names = [m.raw_name for m in request.current_medications]
    red_flag = check_emergency_red_flags(
        sanitized_query,
        language=lang,
        age_band=request.patient_context.age_band,
        active_meds=active_med_names,
    )
    if red_flag.is_emergency:
        latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
        return WhatIfResponse(
            query_sanitized=sanitized_query,
            privacy_receipt=privacy_receipt,
            bypassed_llm=True,
            red_flag_result=red_flag,
            verdict="emergency_911",
            headline=red_flag.headline,
            plain_language_answer=" ".join(red_flag.immediate_actions),
            candidate_drugs_detected=[],
            safety_findings=[],
            verified_claims=[],
            questions_for_doctor=[
                "Share the pre-filled Emergency Handoff Script with emergency dispatch or clinicians."
            ],
            latency_ms=latency_ms,
            disclaimer=disclaimer,
        )

    candidate_drugs = extract_candidate_drugs_from_query(sanitized_query)

    existing_norm_data = await asyncio.gather(
        *(normalize_drug_rxnorm(m.raw_name) for m in request.current_medications)
    )
    cand_norm_data = await asyncio.gather(
        *(normalize_drug_rxnorm(d) for d in candidate_drugs)
    )

    combined_meds: List[NormalizedMedication] = []
    for raw, norm in zip(request.current_medications, existing_norm_data):
        combined_meds.append(
            NormalizedMedication(
                raw_name=raw.raw_name,
                generic_name=norm["generic_name"],
                rxcui=norm.get("rxcui"),
                active_ingredients=norm.get("active_ingredients", [norm["generic_name"]]),
                drug_classes=norm.get("drug_classes", []),
                dosage=raw.dosage,
                frequency=raw.frequency,
                status=raw.status,
            )
        )

    existing_single_generics = {
        m.generic_name.lower()
        for m in combined_meds
        if len(m.active_ingredients) == 1
    }
    existing_raw_lower = {m.raw_name.lower() for m in combined_meds}
    candidate_raw_labels: List[str] = []
    for cand, norm in zip(candidate_drugs, cand_norm_data):
        cand_generic = norm["generic_name"].lower()
        cand_ingredients = norm.get("active_ingredients", [cand_generic])
        is_multi_ingredient = len(cand_ingredients) > 1

        already_referenced_same_med = (
            not is_multi_ingredient
            and cand_generic in existing_single_generics
            and any(cand.lower() in r or cand_generic in r for r in existing_raw_lower)
        )
        if already_referenced_same_med:
            continue

        label = f"{cand.title()} (Queried OTC/Rx)"
        candidate_raw_labels.append(label)
        combined_meds.append(
            NormalizedMedication(
                raw_name=label,
                generic_name=norm["generic_name"],
                rxcui=norm.get("rxcui"),
                active_ingredients=cand_ingredients,
                drug_classes=norm.get("drug_classes", []),
                dosage="queried",
                frequency="as needed",
                status="otc",
            )
        )

    _, all_findings, _, _ = await run_hybrid_safety_engine(
        combined_meds,
        request.patient_context,
        language=lang,
    )

    if candidate_drugs:
        cand_lower = set(candidate_raw_labels)
        relevant_findings = [
            f for f in all_findings if any(d in cand_lower for d in f.drugs_involved)
        ] or all_findings
    else:
        relevant_findings = []

    verified_claims: List[VerifiedClaim] = []
    for idx, f in enumerate(relevant_findings, start=1):
        verified_claims.append(
            VerifiedClaim(
                claim_id=f"wif_{idx:02d}",
                category=(
                    "duplicate_ingredient"
                    if f.tier == "tier_a_duplicate_ingredient"
                    else "drug_interaction"
                ),
                severity=f.severity,
                plain_language_text=f"{f.title}: {f.caregiver_guidance}",
                verification_status="verified",
                evidence_verdict="SUPPORTED",
                confidence=0.97,
                provenance=f.provenance,
            )
        )

    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))

    if relevant_findings:
        top = relevant_findings[0]
        verdict = "danger" if top.severity == "high" else "caution"
        headline = top.title
        plain_answer = " ".join(f.caregiver_guidance for f in relevant_findings[:2])
        questions = list(dict.fromkeys(f.doctor_question for f in relevant_findings))
    elif red_flag.negated_mentions:
        verdict = "no_known_conflict"
        neg_list = ", ".join(red_flag.negated_mentions)
        headline = "No Active Emergency Detected (Clinical Negation Verified)"
        plain_answer = (
            f"CareTrace's negation-aware safety firewall recognized that acute symptoms ({neg_list}) were explicitly denied/absent — preventing a false 911 alarm. "
            "Continue routine monitoring and contact your clinic if mild symptoms worsen."
        )
        questions = [
            "What mild recovery symptoms are expected this week, and what threshold should prompt a clinic call?"
        ]
    elif candidate_drugs:
        verdict = "no_known_conflict"
        cands_str = ", ".join(c.title() for c in candidate_drugs)
        headline = f"No Flagged Warning in Checked Rules for {cands_str} (Pharmacist Verification Still Required)"
        plain_answer = (
            f"CareTrace checked NIH RxNorm active ingredients, curated ONC rules, and OpenFDA label text for {cands_str} against the current list with no flagged rule hit. "
            "IMPORTANT: A missing warning is NOT proof of safety — always confirm dosing and personal kidney/liver safety with a pharmacist or clinician."
        )
        questions = [
            f"Given personal lab results and current prescriptions, is {cands_str} safe and what is the maximum daily dose?"
        ]
    else:
        verdict = "ask_pharmacist"
        headline = "No Specific Medication or Emergency Symptom Identified"
        plain_answer = (
            "CareTrace checked your question for configured emergency red flags (none detected) and medication names. "
            "Try naming a specific prescription or OTC product (such as Advil, Tylenol, NyQuil, aspirin, or clarithromycin) or consult a pharmacist."
        )
        questions = [
            "Can you review all over-the-counter products and supplements kept at home against this discharge list?"
        ]

    return WhatIfResponse(
        query_sanitized=sanitized_query,
        privacy_receipt=privacy_receipt,
        bypassed_llm=False,
        red_flag_result=red_flag,
        verdict=verdict,
        headline=headline,
        plain_language_answer=plain_answer,
        candidate_drugs_detected=candidate_drugs,
        safety_findings=relevant_findings,
        verified_claims=verified_claims,
        questions_for_doctor=questions,
        latency_ms=latency_ms,
        disclaimer=disclaimer,
    )


def evaluate_teach_back(request: TeachBackEvaluateRequest) -> TeachBackEvaluateResponse:
    """Evaluate Teach-Back communication clarity (explicitly NOT a clinical competency score)."""
    q_map = {q.question_id: q for q in request.questions}
    feedback_items: List[TeachBackFeedbackItem] = []
    missed_topics: List[str] = []
    correct_count = 0
    emergency_rf = None

    for ans in request.answers:
        q = q_map.get(ans.question_id)
        if not q:
            continue

        if ans.free_text_answer:
            rf = check_emergency_red_flags(ans.free_text_answer, language=request.language)
            if rf.is_emergency and emergency_rf is None:
                emergency_rf = rf

        is_correct = False
        if ans.selected_option_index is not None:
            is_correct = ans.selected_option_index == q.correct_option_index
        elif ans.free_text_answer:
            low_ans = ans.free_text_answer.lower()
            is_correct = any(kw.lower() in low_ans for kw in q.expected_keywords)

        if is_correct:
            correct_count += 1
            pos_copy = {
                "en": "Clear match! The documented instruction came through clearly.",
                "es": "¡Coincidencia clara! La instrucción documentada quedó bien comprendida.",
                "hi": "बिल्कुल सही! दस्तावेज़ का मुख्य निर्देश स्पष्ट रूप से समझ आया।",
                "kn": "ಸಂಪೂರ್ಣ ಸ್ಪಷ್ಟವಾಗಿದೆ! ದಾಖಲೆಯ ಮುಖ್ಯ ಸೂಚನೆ ಸರಿಯಾಗಿ ಅರ್ಥವಾಗಿದೆ.",
            }
            fb = pos_copy.get(request.language, pos_copy["en"])
        else:
            fb = q.explanation_if_missed
            missed_topics.append(q.prompt)

        feedback_items.append(
            TeachBackFeedbackItem(
                question_id=q.question_id,
                is_correct=is_correct,
                feedback=fb,
                related_claim_id=q.related_claim_id,
            )
        )

    total = max(1, len(request.questions))
    score = int(round((correct_count / total) * 100))

    if score >= 90:
        tier = "clear"
        summary = "Communication Check Clear — Key documented dosing, OTC checks, and emergency steps were understood."
    elif score >= 60:
        tier = "review_recommended"
        summary = "Partial Clarity — Review the simpler source-linked clarifications below and bring noted questions to your visit."
    else:
        tier = "re_explain_needed"
        summary = "Simpler Explanation Needed — Please review the highlighted clarifications below and walk through them with a pharmacist."

    return TeachBackEvaluateResponse(
        readiness_score=score,
        readiness_tier=tier,
        summary=summary,
        feedback_items=feedback_items,
        emergency_triggered=emergency_rf is not None,
        red_flag_result=emergency_rf,
        missed_topics_for_clinician=missed_topics,
    )
