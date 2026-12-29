export type LanguageCode = "en" | "es" | "hi" | "kn";

export interface RawMedication {
  raw_name: string;
  dosage: string;
  frequency: string;
  route?: string;
  status: "new" | "continued" | "stopped" | "otc";
  instructions?: string | null;
  source_location?: string | null;
}

export interface PatientContext {
  age_band: string;
  sex: string;
  conditions_icd10: string[];
  condition_names: string[];
  allergies: string[];
  relative_discharge_day: number;
  follow_up_day_offset?: number | null;
}

export interface RedactionItem {
  field: string;
  original_preview: string;
  sanitized: string;
  rule: string;
}

export interface RedactionReceipt {
  scrubbed_client_side: boolean;
  scrubbed_server_side: boolean;
  fields_masked: string[];
  pii_entities_detected: number;
  pii_tokens_remaining: number;
  safe_harbor_applied: boolean;
  redaction_items: RedactionItem[];
}

export interface WhatIfChip {
  label: string;
  query: string;
  type: "interaction" | "duplicate" | "emergency" | "negation";
}

export interface SyntheticPersona {
  id: string;
  badge: string;
  title: string;
  subtitle: string;
  default_language: LanguageCode;
  highlight_tags: string[];
  synthetic_raw_packet: string;
  patient_context: PatientContext;
  previous_medications?: RawMedication[];
  medications: RawMedication[];
  what_if_chips: WhatIfChip[];
}

export interface ProvenanceRecord {
  source_type:
    | "openfda_spl"
    | "rxnorm"
    | "onc_ddi_rule"
    | "medlineplus"
    | "synthea_fhir"
    | "ahrq_guideline"
    | "source_document";
  authority: string;
  rxcui?: string | null;
  rule_trigger?: string | null;
  verbatim_excerpt: string;
  source_url: string;
  retrieved_at: string;
  availability_status?: "live_api" | "cached" | "verified_fallback" | "unavailable";
}

export interface NormalizedMedication {
  raw_name: string;
  generic_name: string;
  rxcui?: string | null;
  active_ingredients: string[];
  drug_classes: string[];
  dosage: string;
  frequency: string;
  route: string;
  status: string;
  instructions?: string | null;
  source_location?: string | null;
  fda_set_id?: string | null;
  dailymed_url?: string | null;
  medlineplus_url?: string | null;
  medlineplus_summary?: string | null;
  boxed_warning?: string | null;
  source_mode: "live_api" | "cached" | "verified_fallback";
  normalization_confidence?: "matched" | "unmatched_needs_review";
}

export interface SafetyFinding {
  finding_id: string;
  tier: "tier_a_duplicate_ingredient" | "tier_b_onc_ddi_rule" | "tier_c_openfda_spl";
  severity: "high" | "moderate" | "low";
  title: string;
  drugs_involved: string[];
  clinical_mechanism: string;
  caregiver_guidance: string;
  doctor_question: string;
  provenance: ProvenanceRecord;
}

export interface MedicationComparisonItem {
  comparison_id: string;
  medication_label: string;
  normalized_generic: string;
  rxcui?: string | null;
  difference_type:
    | "newly_added"
    | "removed_or_held"
    | "dose_changed"
    | "frequency_changed"
    | "route_changed"
    | "duplicate_ingredient_candidate"
    | "unchanged"
    | "unmatched_needs_review";
  previous_instruction?: string | null;
  discharge_instruction?: string | null;
  evidence_locations: string[];
  review_status: "needs_clinician_confirmation" | "consistent" | "human_review_required";
  explanation: string;
  clinician_question: string;
}

export interface CareGapItem {
  gap_id: string;
  gap_type:
    | "missing_information"
    | "conflicting_information"
    | "unclear_responsibility"
    | "unresolved_task";
  display_state:
    | "missing"
    | "conflicting"
    | "unclear"
    | "pending"
    | "completed"
    | "needs_professional_review";
  severity: "high" | "moderate" | "low";
  requirement: string;
  description: string;
  evidence_location: string;
  recommended_next_step: string;
  owner_if_known?: string | null;
  due_date_if_explicit?: string | null;
}

export interface FollowUpTask {
  task_id: string;
  case_id: string;
  title: string;
  description: string;
  source_reference: string;
  owner_if_known: string;
  due_date_if_explicit?: string | null;
  status: "pending" | "completed" | "blocked" | "needs_review";
  notes: string;
  updated_at: string;
}

export interface CollaborationMember {
  member_id: string;
  case_id: string;
  display_name: string;
  role: "patient" | "family_caregiver" | "clinician" | "pharmacist" | "care_coordinator";
  consent_status: "active" | "revoked";
  can_edit_tasks: boolean;
  added_at: string;
}

export interface CollaborationComment {
  comment_id: string;
  case_id: string;
  author_name: string;
  author_role: string;
  message: string;
  created_at: string;
}

export interface AuditEventItem {
  event_id: string;
  case_id: string;
  actor: string;
  action: string;
  timestamp: string;
  metadata_summary: string;
}

export interface CollaborationState {
  case_id: string;
  notice: string;
  members: CollaborationMember[];
  comments: CollaborationComment[];
  audit_events: AuditEventItem[];
}

export interface VerifiedClaim {
  claim_id: string;
  category:
    | "medication_instruction"
    | "drug_interaction"
    | "duplicate_ingredient"
    | "warning_sign"
    | "condition_guidance"
    | "follow_up"
    | "care_gap"
    | "reconciliation_diff";
  severity: "info" | "moderate" | "high";
  plain_language_text: string;
  verification_status: "verified" | "flagged_review" | "blocked_ungrounded";
  evidence_verdict?: "SUPPORTED" | "CONFLICTING" | "INSUFFICIENT_EVIDENCE";
  translation_review_state?: "CHECKED" | "HUMAN_REVIEW_REQUIRED";
  dosage_parity_passed: boolean;
  dosage_parity_details: string;
  confidence: number;
  provenance: ProvenanceRecord;
}

export interface ScheduleEntry {
  drug_name: string;
  generic_name: string;
  dosage: string;
  frequency: string;
  status: string;
  note: string;
  claim_id: string;
}

export interface ScheduleSlot {
  time_of_day: "morning" | "afternoon" | "evening" | "bedtime" | "as_needed";
  label: string;
  entries: ScheduleEntry[];
}

export interface TeachBackQuestion {
  question_id: string;
  prompt: string;
  options: string[];
  correct_option_index: number;
  expected_keywords: string[];
  explanation_if_missed: string;
  related_claim_id: string;
}

export interface ClinicianBrief {
  generated_at: string;
  age_band: string;
  sex: string;
  conditions: string[];
  allergies: string[];
  reconciled_meds: Array<{
    name: string;
    generic: string;
    rxcui: string;
    dosage: string;
    frequency: string;
    status: string;
  }>;
  reconciliation_discrepancies?: string[];
  care_gaps_summary?: string[];
  flagged_interactions: string[];
  questions_for_clinician: string[];
  disclaimer: string;
}

export interface AgentTraceStep {
  agent_id: string;
  name: string;
  status: "completed" | "skipped" | "warning";
  duration_ms: number;
  model_used: string;
  summary: string;
  details: string[];
}

export interface CarePlanResponse {
  request_id: string;
  case_id: string;
  language: LanguageCode;
  persona_id?: string | null;
  privacy_receipt: RedactionReceipt;
  normalized_medications: NormalizedMedication[];
  medication_comparisons: MedicationComparisonItem[];
  care_gaps: CareGapItem[];
  safety_findings: SafetyFinding[];
  verified_claims: VerifiedClaim[];
  daily_schedule: ScheduleSlot[];
  when_to_call_911: string[];
  teach_back_questions: TeachBackQuestion[];
  clinician_brief: ClinicianBrief;
  agent_traces: AgentTraceStep[];
  llm_provider_used: string;
  total_duration_ms: number;
  grounding_score: number;
  dosage_parity_rate: number;
  meaning_preservation_state: "CHECKED" | "HUMAN_REVIEW_REQUIRED";
  disclaimer: string;
}

export interface RedFlagResult {
  is_emergency: boolean;
  urgency_level: "none" | "urgent_care" | "emergency_911";
  matched_symptoms: string[];
  negated_mentions: string[];
  detected_language: string;
  latency_ms: number;
  headline: string;
  immediate_actions: string[];
  clinician_handoff_script: string;
  crisis_numbers: Array<{ region: string; number: string }>;
}

export interface WhatIfResponse {
  query_sanitized: string;
  privacy_receipt: RedactionReceipt;
  bypassed_llm: boolean;
  red_flag_result: RedFlagResult;
  verdict: "emergency_911" | "danger" | "caution" | "no_known_conflict" | "ask_pharmacist";
  headline: string;
  plain_language_answer: string;
  candidate_drugs_detected: string[];
  safety_findings: SafetyFinding[];
  verified_claims: VerifiedClaim[];
  questions_for_doctor: string[];
  latency_ms: number;
  disclaimer: string;
}

export interface TeachBackEvaluateResponse {
  readiness_score: number;
  readiness_tier: "clear" | "review_recommended" | "re_explain_needed";
  summary: string;
  communication_note: string;
  feedback_items: Array<{
    question_id: string;
    is_correct: boolean;
    feedback: string;
    related_claim_id: string;
  }>;
  emergency_triggered: boolean;
  red_flag_result?: RedFlagResult | null;
  missed_topics_for_clinician: string[];
}

export interface SimulationScenarioMeta {
  scenario_id: string;
  title: string;
  category: string;
  input_summary: string;
  expected_behavior: string;
}

export interface SimulationScenarioResult extends SimulationScenarioMeta {
  actual_result: string;
  rule_or_evidence: string;
  passed: boolean;
  latency_ms: number;
}

export interface EvalReport {
  generated_at: string;
  dataset_version: string;
  total_cases: number;
  total_passed: number;
  overall_pass_rate_pct: number;
  limitations_note?: string;
  headline_metrics: {
    pii_leak_rate_pct: number;
    red_flag_recall_pct: number;
    negation_specificity_pct: number;
    ddi_accuracy_pct: number;
    dosage_parity_pct: number;
    care_gap_accuracy_pct?: number;
    reconciliation_accuracy_pct?: number;
    fhir_pass_pct?: number;
    p50_latency_ms: number;
    p95_latency_ms: number;
  };
  categories: Array<{
    key: string;
    label: string;
    passed: number;
    total: number;
    rate_pct: number;
  }>;
  cases: Array<{
    id: string;
    category: string;
    description: string;
    passed: boolean;
    latency_ms: number;
    detail: string;
  }>;
}

export interface SpotCheckResponse {
  all_passed: boolean;
  duration_ms: number;
  checks: Array<{
    id: string;
    title: string;
    passed: boolean;
    evidence: string;
  }>;
}
