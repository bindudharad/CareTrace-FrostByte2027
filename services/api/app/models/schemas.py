"""Pydantic v2 data contracts for CareTrace 2.0 (Core Pipeline + Care Gaps + Reconciliation + Continuity + FHIR + Collab + Simulation)."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

LanguageCode = Literal["en", "es", "hi", "kn"]


class RawMedication(BaseModel):
    raw_name: str = Field(..., min_length=1, max_length=200)
    dosage: str = Field(default="as directed", max_length=120)
    frequency: str = Field(default="once daily", max_length=120)
    route: str = Field(default="oral", max_length=60)
    status: Literal["new", "continued", "stopped", "otc"] = "continued"
    instructions: Optional[str] = Field(default=None, max_length=500)
    source_location: Optional[str] = Field(default=None, max_length=160)


class PatientContext(BaseModel):
    age_band: str = Field(default="65-69", max_length=32)
    sex: str = Field(default="U", max_length=16)
    conditions_icd10: List[str] = Field(default_factory=list)
    condition_names: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    relative_discharge_day: int = 0
    follow_up_day_offset: Optional[int] = 7


class RedactionItem(BaseModel):
    field: str
    original_preview: str
    sanitized: str
    rule: str


class RedactionReceipt(BaseModel):
    scrubbed_client_side: bool = False
    scrubbed_server_side: bool = True
    fields_masked: List[str] = Field(default_factory=list)
    pii_entities_detected: int = 0
    pii_tokens_remaining: int = 0
    safe_harbor_applied: bool = True
    redaction_items: List[RedactionItem] = Field(default_factory=list)


class SanitizedCareRequest(BaseModel):
    persona_id: Optional[str] = None
    language: LanguageCode = "en"
    patient_context: PatientContext = Field(default_factory=PatientContext)
    medications: List[RawMedication] = Field(default_factory=list)
    previous_medications: List[RawMedication] = Field(default_factory=list)
    discharge_notes: str = Field(default="", max_length=20000)
    redaction_receipt: Optional[RedactionReceipt] = None


class ProvenanceRecord(BaseModel):
    source_type: Literal[
        "openfda_spl",
        "rxnorm",
        "onc_ddi_rule",
        "medlineplus",
        "synthea_fhir",
        "ahrq_guideline",
        "source_document",
    ]
    authority: str
    rxcui: Optional[str] = None
    rule_trigger: Optional[str] = None
    verbatim_excerpt: str
    source_url: str
    retrieved_at: str
    availability_status: Literal["live_api", "cached", "verified_fallback", "unavailable"] = "live_api"


class NormalizedMedication(BaseModel):
    raw_name: str
    generic_name: str
    rxcui: Optional[str] = None
    active_ingredients: List[str] = Field(default_factory=list)
    drug_classes: List[str] = Field(default_factory=list)
    dosage: str
    frequency: str
    route: str = "oral"
    status: str = "continued"
    instructions: Optional[str] = None
    source_location: Optional[str] = None
    fda_set_id: Optional[str] = None
    dailymed_url: Optional[str] = None
    medlineplus_url: Optional[str] = None
    medlineplus_summary: Optional[str] = None
    boxed_warning: Optional[str] = None
    source_mode: Literal["live_api", "cached", "verified_fallback"] = "live_api"
    normalization_confidence: Literal["matched", "unmatched_needs_review"] = "matched"


class SafetyFinding(BaseModel):
    finding_id: str
    tier: Literal[
        "tier_a_duplicate_ingredient",
        "tier_b_onc_ddi_rule",
        "tier_c_openfda_spl",
    ]
    severity: Literal["high", "moderate", "low"]
    title: str
    drugs_involved: List[str]
    clinical_mechanism: str
    caregiver_guidance: str
    doctor_question: str
    provenance: ProvenanceRecord


class MedicationComparisonItem(BaseModel):
    comparison_id: str
    medication_label: str
    normalized_generic: str
    rxcui: Optional[str] = None
    difference_type: Literal[
        "newly_added",
        "removed_or_held",
        "dose_changed",
        "frequency_changed",
        "route_changed",
        "duplicate_ingredient_candidate",
        "unchanged",
        "unmatched_needs_review",
    ]
    previous_instruction: Optional[str] = None
    discharge_instruction: Optional[str] = None
    evidence_locations: List[str] = Field(default_factory=list)
    review_status: Literal["needs_clinician_confirmation", "consistent", "human_review_required"] = (
        "needs_clinician_confirmation"
    )
    explanation: str
    clinician_question: str


class CareGapItem(BaseModel):
    gap_id: str
    gap_type: Literal[
        "missing_information",
        "conflicting_information",
        "unclear_responsibility",
        "unresolved_task",
    ]
    display_state: Literal[
        "missing",
        "conflicting",
        "unclear",
        "pending",
        "completed",
        "needs_professional_review",
    ]
    severity: Literal["high", "moderate", "low"]
    requirement: str
    description: str
    evidence_location: str
    recommended_next_step: str
    owner_if_known: Optional[str] = None
    due_date_if_explicit: Optional[str] = None


class FollowUpTask(BaseModel):
    task_id: str
    case_id: str
    title: str
    description: str
    source_reference: str
    owner_if_known: str = "Unassigned — confirm with care team"
    due_date_if_explicit: Optional[str] = None
    status: Literal["pending", "completed", "blocked", "needs_review"] = "pending"
    notes: str = ""
    updated_at: str


class FollowUpTaskCreate(BaseModel):
    case_id: str
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=600)
    source_reference: str = Field(default="Caregiver entry", max_length=200)
    owner_if_known: str = Field(default="Unassigned — confirm with care team", max_length=120)
    due_date_if_explicit: Optional[str] = Field(default=None, max_length=60)


class FollowUpTaskUpdate(BaseModel):
    status: Optional[Literal["pending", "completed", "blocked", "needs_review"]] = None
    owner_if_known: Optional[str] = Field(default=None, max_length=120)
    due_date_if_explicit: Optional[str] = Field(default=None, max_length=60)
    notes: Optional[str] = Field(default=None, max_length=600)


class CollaborationMember(BaseModel):
    member_id: str
    case_id: str
    display_name: str
    role: Literal["patient", "family_caregiver", "clinician", "pharmacist", "care_coordinator"]
    consent_status: Literal["active", "revoked"] = "active"
    can_edit_tasks: bool = True
    added_at: str


class CollaborationMemberCreate(BaseModel):
    case_id: str
    display_name: str = Field(..., min_length=2, max_length=100)
    role: Literal["patient", "family_caregiver", "clinician", "pharmacist", "care_coordinator"]
    can_edit_tasks: bool = True


class CollaborationComment(BaseModel):
    comment_id: str
    case_id: str
    author_name: str
    author_role: str
    message: str
    created_at: str


class CollaborationCommentCreate(BaseModel):
    case_id: str
    author_name: str = Field(..., min_length=2, max_length=100)
    author_role: str = Field(..., min_length=2, max_length=60)
    message: str = Field(..., min_length=1, max_length=1000)


class AuditEventItem(BaseModel):
    event_id: str
    case_id: str
    actor: str
    action: str
    timestamp: str
    metadata_summary: str


class VerifiedClaim(BaseModel):
    claim_id: str
    category: Literal[
        "medication_instruction",
        "drug_interaction",
        "duplicate_ingredient",
        "warning_sign",
        "condition_guidance",
        "follow_up",
        "care_gap",
        "reconciliation_diff",
    ]
    severity: Literal["info", "moderate", "high"]
    plain_language_text: str
    verification_status: Literal["verified", "flagged_review", "blocked_ungrounded"]
    evidence_verdict: Literal["SUPPORTED", "CONFLICTING", "INSUFFICIENT_EVIDENCE"] = "SUPPORTED"
    translation_review_state: Literal["CHECKED", "HUMAN_REVIEW_REQUIRED"] = "CHECKED"
    dosage_parity_passed: bool = True
    dosage_parity_details: str = "All numeric dosages and units match canonical FHIR/RxNorm record."
    confidence: float = Field(ge=0.0, le=1.0)
    provenance: ProvenanceRecord


class ScheduleEntry(BaseModel):
    drug_name: str
    generic_name: str
    dosage: str
    frequency: str
    status: str
    note: str
    claim_id: str


class ScheduleSlot(BaseModel):
    time_of_day: Literal["morning", "afternoon", "evening", "bedtime", "as_needed"]
    label: str
    entries: List[ScheduleEntry] = Field(default_factory=list)


class TeachBackQuestion(BaseModel):
    question_id: str
    prompt: str
    options: List[str]
    correct_option_index: int
    expected_keywords: List[str] = Field(default_factory=list)
    explanation_if_missed: str
    related_claim_id: str


class ClinicianBrief(BaseModel):
    generated_at: str
    age_band: str
    sex: str
    conditions: List[str]
    allergies: List[str]
    reconciled_meds: List[Dict[str, Any]]
    reconciliation_discrepancies: List[str] = Field(default_factory=list)
    care_gaps_summary: List[str] = Field(default_factory=list)
    flagged_interactions: List[str]
    questions_for_clinician: List[str]
    disclaimer: str


class AgentTraceStep(BaseModel):
    agent_id: str
    name: str
    status: Literal["completed", "skipped", "warning"]
    duration_ms: int
    model_used: str
    summary: str
    details: List[str] = Field(default_factory=list)


class CarePlanResponse(BaseModel):
    request_id: str
    case_id: str
    language: LanguageCode
    persona_id: Optional[str] = None
    privacy_receipt: RedactionReceipt
    normalized_medications: List[NormalizedMedication]
    medication_comparisons: List[MedicationComparisonItem] = Field(default_factory=list)
    care_gaps: List[CareGapItem] = Field(default_factory=list)
    safety_findings: List[SafetyFinding]
    verified_claims: List[VerifiedClaim]
    daily_schedule: List[ScheduleSlot]
    when_to_call_911: List[str]
    teach_back_questions: List[TeachBackQuestion]
    clinician_brief: ClinicianBrief
    agent_traces: List[AgentTraceStep]
    llm_provider_used: str
    total_duration_ms: int
    grounding_score: float
    dosage_parity_rate: float
    meaning_preservation_state: Literal["CHECKED", "HUMAN_REVIEW_REQUIRED"] = "CHECKED"
    disclaimer: str


class RedFlagResult(BaseModel):
    is_emergency: bool
    urgency_level: Literal["none", "urgent_care", "emergency_911"]
    matched_symptoms: List[str] = Field(default_factory=list)
    negated_mentions: List[str] = Field(default_factory=list)
    detected_language: str = "en"
    latency_ms: float = 0.0
    headline: str = ""
    immediate_actions: List[str] = Field(default_factory=list)
    clinician_handoff_script: str = ""
    crisis_numbers: List[Dict[str, str]] = Field(default_factory=list)


class WhatIfRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    language: LanguageCode = "en"
    current_medications: List[RawMedication] = Field(default_factory=list)
    patient_context: PatientContext = Field(default_factory=PatientContext)
    redaction_receipt: Optional[RedactionReceipt] = None


class WhatIfResponse(BaseModel):
    query_sanitized: str
    privacy_receipt: RedactionReceipt
    bypassed_llm: bool
    red_flag_result: RedFlagResult
    verdict: Literal["emergency_911", "danger", "caution", "no_known_conflict", "ask_pharmacist"]
    headline: str
    plain_language_answer: str
    candidate_drugs_detected: List[str] = Field(default_factory=list)
    safety_findings: List[SafetyFinding] = Field(default_factory=list)
    verified_claims: List[VerifiedClaim] = Field(default_factory=list)
    questions_for_doctor: List[str] = Field(default_factory=list)
    latency_ms: int
    disclaimer: str


class TeachBackAnswerSubmission(BaseModel):
    question_id: str
    selected_option_index: Optional[int] = None
    free_text_answer: Optional[str] = None


class TeachBackEvaluateRequest(BaseModel):
    language: LanguageCode = "en"
    questions: List[TeachBackQuestion]
    answers: List[TeachBackAnswerSubmission]


class TeachBackFeedbackItem(BaseModel):
    question_id: str
    is_correct: bool
    feedback: str
    related_claim_id: str


class TeachBackEvaluateResponse(BaseModel):
    readiness_score: int = Field(ge=0, le=100)
    readiness_tier: Literal["clear", "review_recommended", "re_explain_needed"]
    summary: str
    communication_note: str = (
        "Teach-Back measures how clearly CareTrace communicated the supplied instructions — "
        "it is NOT a clinical competency assessment or guarantee of safe self-management."
    )
    feedback_items: List[TeachBackFeedbackItem]
    emergency_triggered: bool = False
    red_flag_result: Optional[RedFlagResult] = None
    missed_topics_for_clinician: List[str] = Field(default_factory=list)


class SimulationScenarioResult(BaseModel):
    scenario_id: str
    title: str
    category: str
    input_summary: str
    expected_behavior: str
    actual_result: str
    rule_or_evidence: str
    passed: bool
    latency_ms: float
