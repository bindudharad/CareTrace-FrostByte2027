import type {
  AgentTraceStep,
  CarePlanResponse,
  CollaborationComment,
  CollaborationMember,
  CollaborationState,
  EvalReport,
  FollowUpTask,
  LanguageCode,
  PatientContext,
  RawMedication,
  RedactionReceipt,
  SimulationScenarioMeta,
  SimulationScenarioResult,
  SpotCheckResponse,
  SyntheticPersona,
  TeachBackEvaluateResponse,
  TeachBackQuestion,
  WhatIfResponse,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

export async function fetchHealth(): Promise<{
  status: string;
  version: string;
  llm_router_mode: string;
  live_upstream_enabled: boolean;
}> {
  const res = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Backend health failed (${res.status})`);
  return res.json();
}

export async function fetchPersonas(): Promise<SyntheticPersona[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/personas`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to load personas (${res.status})`);
  const data = await res.json();
  return data.personas;
}

export interface StreamCarePlanPayload {
  persona_id?: string | null;
  language: LanguageCode;
  patient_context: PatientContext;
  medications: RawMedication[];
  previous_medications?: RawMedication[];
  discharge_notes: string;
  redaction_receipt: RedactionReceipt;
}

export interface StreamCallbacks {
  onPrivacyVerified?: (receipt: RedactionReceipt) => void;
  onAgentStart?: (agentId: string, name: string) => void;
  onAgentComplete?: (trace: AgentTraceStep) => void;
  onFinalResult?: (plan: CarePlanResponse) => void;
}

export async function streamCarePlan(
  payload: StreamCarePlanPayload,
  callbacks: StreamCallbacks,
): Promise<CarePlanResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/care-plan/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(payload),
  });

  if (!res.ok || !res.body) {
    throw new Error(`Care plan stream failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResult: CarePlanResponse | null = null;

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";

    for (const block of blocks) {
      const lines = block.split("\n");
      let eventType = "message";
      let dataStr = "";
      for (const line of lines) {
        if (line.startsWith("event:")) {
          eventType = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataStr += line.slice(5).trim();
        }
      }
      if (!dataStr) continue;
      const parsed = JSON.parse(dataStr);

      if (eventType === "privacy_verified" && parsed.receipt) {
        callbacks.onPrivacyVerified?.(parsed.receipt as RedactionReceipt);
      } else if (eventType === "agent_start") {
        callbacks.onAgentStart?.(parsed.agent_id, parsed.name);
      } else if (eventType === "agent_complete") {
        callbacks.onAgentComplete?.(parsed as AgentTraceStep);
      } else if (eventType === "final_result") {
        finalResult = parsed as CarePlanResponse;
        callbacks.onFinalResult?.(finalResult);
      }
    }
  }

  if (!finalResult) {
    throw new Error("Stream ended without final_result event.");
  }
  return finalResult;
}

export async function runWhatIfSimulation(payload: {
  query: string;
  language: LanguageCode;
  current_medications: RawMedication[];
  patient_context: PatientContext;
  redaction_receipt: RedactionReceipt;
}): Promise<WhatIfResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/what-if`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`What-If request failed (${res.status})`);
  return res.json();
}

export async function evaluateTeachBackQuiz(payload: {
  language: LanguageCode;
  questions: TeachBackQuestion[];
  answers: Array<{
    question_id: string;
    selected_option_index?: number | null;
    free_text_answer?: string | null;
  }>;
}): Promise<TeachBackEvaluateResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/teach-back/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Teach-Back evaluation failed (${res.status})`);
  return res.json();
}

// --- PDF Ingestion & HL7 FHIR R4 Gateway ---
export async function ingestSyntheticPdf(file: File): Promise<{
  filename: string;
  page_count: number;
  sanitized_text: string;
  privacy_receipt: RedactionReceipt;
  extracted_medications: RawMedication[];
}> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE_URL}/api/v1/ingest/pdf`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `PDF upload failed (${res.status})`);
  }
  return res.json();
}

export async function fetchSampleFhirBundle(): Promise<Record<string, unknown>> {
  const res = await fetch(`${API_BASE_URL}/api/v1/fhir/sample`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch sample FHIR bundle (${res.status})`);
  return res.json();
}

export async function importFhirBundle(bundle: Record<string, unknown>): Promise<{
  fhir_version: string;
  resource_counts: Record<string, number>;
  patient_context: PatientContext;
  medications: RawMedication[];
  discharge_notes: string;
  privacy_receipt: RedactionReceipt;
}> {
  const res = await fetch(`${API_BASE_URL}/api/v1/fhir/import`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(bundle),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `FHIR R4 import failed (${res.status})`);
  }
  return res.json();
}

export async function exportFhirBundle(plan: CarePlanResponse): Promise<Record<string, unknown>> {
  const res = await fetch(`${API_BASE_URL}/api/v1/fhir/export`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(plan),
  });
  if (!res.ok) throw new Error(`FHIR R4 export failed (${res.status})`);
  return res.json();
}

// --- Smart Follow-Up Companion Tasks ---
export async function fetchTasks(caseId: string): Promise<FollowUpTask[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/tasks/${encodeURIComponent(caseId)}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Failed to load tasks (${res.status})`);
  return res.json();
}

export async function createFollowUpTask(payload: {
  case_id: string;
  title: string;
  description: string;
  source_reference?: string;
  owner_if_known?: string;
  due_date_if_explicit?: string | null;
}): Promise<FollowUpTask> {
  const res = await fetch(`${API_BASE_URL}/api/v1/tasks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Failed to create task (${res.status})`);
  return res.json();
}

export async function updateFollowUpTask(
  taskId: string,
  patch: Partial<Pick<FollowUpTask, "status" | "owner_if_known" | "due_date_if_explicit" | "notes">>,
): Promise<FollowUpTask> {
  const res = await fetch(`${API_BASE_URL}/api/v1/tasks/${encodeURIComponent(taskId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(`Failed to update task (${res.status})`);
  return res.json();
}

// --- Caregiver Collaboration Network ---
export async function fetchCollaboration(caseId: string): Promise<CollaborationState> {
  const res = await fetch(`${API_BASE_URL}/api/v1/collaboration/${encodeURIComponent(caseId)}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Failed to load collaboration (${res.status})`);
  return res.json();
}

export async function addCollaborationMember(payload: {
  case_id: string;
  display_name: string;
  role: CollaborationMember["role"];
  can_edit_tasks?: boolean;
}): Promise<CollaborationMember> {
  const res = await fetch(`${API_BASE_URL}/api/v1/collaboration/members`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Failed to invite member (${res.status})`);
  return res.json();
}

export async function toggleMemberConsent(memberId: string): Promise<CollaborationMember> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/collaboration/members/${encodeURIComponent(memberId)}/toggle-consent`,
    { method: "POST" },
  );
  if (!res.ok) throw new Error(`Failed to toggle consent (${res.status})`);
  return res.json();
}

export async function postCollaborationComment(payload: {
  case_id: string;
  author_name: string;
  author_role: string;
  message: string;
}): Promise<CollaborationComment> {
  const res = await fetch(`${API_BASE_URL}/api/v1/collaboration/comments`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Failed to post comment (${res.status})`);
  return res.json();
}

// --- Care Plan Simulation Lab & /eval ---
export async function fetchSimulationScenarios(): Promise<SimulationScenarioMeta[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/simulation/scenarios`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to load simulations (${res.status})`);
  const data = await res.json();
  return data.scenarios;
}

export async function runSimulationScenarioApi(scenarioId: string): Promise<SimulationScenarioResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/simulation/run/${encodeURIComponent(scenarioId)}`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`Simulation run failed (${res.status})`);
  return res.json();
}

export async function runAllSimulationsApi(): Promise<{
  total: number;
  passed: number;
  all_passed: boolean;
  results: SimulationScenarioResult[];
}> {
  const res = await fetch(`${API_BASE_URL}/api/v1/simulation/run-all`, { method: "POST" });
  if (!res.ok) throw new Error(`Run-all simulations failed (${res.status})`);
  return res.json();
}

export async function fetchEvalReport(): Promise<EvalReport> {
  const res = await fetch(`${API_BASE_URL}/api/v1/eval/report`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Eval report unavailable (${res.status})`);
  return res.json();
}

export async function runLiveSpotCheck(): Promise<SpotCheckResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/eval/spot-check`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`Live spot-check failed (${res.status})`);
  return res.json();
}
