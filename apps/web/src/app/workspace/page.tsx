"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertOctagon,
  AlertTriangle,
  BookOpenCheck,
  CheckCircle2,
  ClipboardList,
  Clock,
  Copy,
  Download,
  Eye,
  FileText,
  FileUp,
  FlaskConical,
  GitCompare,
  GraduationCap,
  HelpCircle,
  Languages,
  Loader2,
  Mic,
  MicOff,
  PhoneCall,
  Send,
  ShieldCheck,
  Sparkles,
  Users,
  Volume2,
  VolumeX,
} from "lucide-react";
import { AgentStepper } from "@/components/AgentStepper";
import { CareGapsFollowUpPanel } from "@/components/CareGapsFollowUpPanel";
import { CareTeamPanel } from "@/components/CareTeamPanel";
import { ClinicianBriefModal } from "@/components/ClinicianBriefModal";
import { IngestModal, type ImportedPayload } from "@/components/IngestModal";
import { PrivacyDiffModal } from "@/components/PrivacyDiffModal";
import { ProvenanceDrawer } from "@/components/ProvenanceDrawer";
import { ReconciliationPanel } from "@/components/ReconciliationPanel";
import {
  evaluateTeachBackQuiz,
  exportFhirBundle,
  fetchPersonas,
  runWhatIfSimulation,
  streamCarePlan,
} from "@/lib/api";
import { scrubPayloadClientSide } from "@/lib/privacy-shield";
import { speakText, startVoiceDictation, stopSpeaking } from "@/lib/speech";
import type {
  AgentTraceStep,
  CarePlanResponse,
  LanguageCode,
  PatientContext,
  RawMedication,
  RedactionReceipt,
  SyntheticPersona,
  TeachBackEvaluateResponse,
  VerifiedClaim,
  WhatIfResponse,
} from "@/lib/types";

type ActiveTab = "plan" | "reconciliation" | "caregaps" | "whatif" | "teachback" | "careteam";

const OFFLINE_CACHE_KEY = "caretrace_offline_snapshot_v2";

function WorkspaceContent() {
  const searchParams = useSearchParams();
  const personaParam = searchParams.get("persona");
  const modeParam = searchParams.get("mode");

  const [personas, setPersonas] = useState<SyntheticPersona[]>([]);
  const [selectedPersona, setSelectedPersona] = useState<SyntheticPersona | null>(null);
  const [activeContext, setActiveContext] = useState<PatientContext | null>(null);
  const [activeSourceLabel, setActiveSourceLabel] = useState<string>("");
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [activeTab, setActiveTab] = useState<ActiveTab>("plan");

  // Privacy Shield state
  const [rawPacketText, setRawPacketText] = useState<string>("");
  const [sanitizedPacketText, setSanitizedPacketText] = useState<string>("");
  const [privacyReceipt, setPrivacyReceipt] = useState<RedactionReceipt | null>(null);
  const [privacyModalOpen, setPrivacyModalOpen] = useState(false);

  // Streaming pipeline state
  const [isStreaming, setIsStreaming] = useState(false);
  const [activeAgentId, setActiveAgentId] = useState<string | null>(null);
  const [agentTraces, setAgentTraces] = useState<AgentTraceStep[]>([]);
  const [carePlan, setCarePlan] = useState<CarePlanResponse | null>(null);
  const [pipelineError, setPipelineError] = useState<string | null>(null);
  const [servingOfflineSnapshot, setServingOfflineSnapshot] = useState<string | null>(null);

  // Drawers & Modals
  const [selectedClaim, setSelectedClaim] = useState<VerifiedClaim | null>(null);
  const [briefModalOpen, setBriefModalOpen] = useState(false);
  const [ingestModalOpen, setIngestModalOpen] = useState(false);
  const [exportingFhir, setExportingFhir] = useState(false);

  // Voice TTS / STT
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [voiceNotice, setVoiceNotice] = useState<string | null>(null);

  // What-If Safety Simulator state
  const [whatIfQuery, setWhatIfQuery] = useState("");
  const [whatIfLoading, setWhatIfLoading] = useState(false);
  const [whatIfResult, setWhatIfResult] = useState<WhatIfResponse | null>(null);
  const [copiedHandoff, setCopiedHandoff] = useState(false);
  const [extraDoctorQuestions, setExtraDoctorQuestions] = useState<string[]>([]);

  // Teach-Back state
  const [tbSelectedOptions, setTbSelectedOptions] = useState<Record<string, number>>({});
  const [tbFreeText, setTbFreeText] = useState<Record<string, string>>({});
  const [tbResult, setTbResult] = useState<TeachBackEvaluateResponse | null>(null);
  const [tbLoading, setTbLoading] = useState(false);

  const executePipeline = useCallback(
    async (opts: {
      personaId: string | null;
      sourceLabel: string;
      targetLang: LanguageCode;
      patientContext: PatientContext;
      medications: RawMedication[];
      previousMedications: RawMedication[];
      rawNotes: string;
      preScrubbedReceipt?: RedactionReceipt;
    }) => {
      stopSpeaking();
      setIsSpeaking(false);
      setPipelineError(null);
      setServingOfflineSnapshot(null);
      setIsStreaming(true);
      setActiveAgentId("agent_1_extractor");
      setAgentTraces([]);
      setCarePlan(null);
      setWhatIfResult(null);
      setTbResult(null);
      setTbSelectedOptions({});
      setTbFreeText({});
      setActiveContext(opts.patientContext);
      setActiveSourceLabel(opts.sourceLabel);

      // Browser-First Client-Side PII Scrubbing BEFORE network fetch!
      const clientScrub = scrubPayloadClientSide(opts.rawNotes);
      const effectiveReceipt = opts.preScrubbedReceipt || clientScrub.receipt;
      setRawPacketText(clientScrub.rawText);
      setSanitizedPacketText(clientScrub.sanitizedText);
      setPrivacyReceipt(effectiveReceipt);

      try {
        await streamCarePlan(
          {
            persona_id: opts.personaId,
            language: opts.targetLang,
            patient_context: opts.patientContext,
            medications: opts.medications,
            previous_medications: opts.previousMedications,
            discharge_notes: clientScrub.sanitizedText,
            redaction_receipt: effectiveReceipt,
          },
          {
            onPrivacyVerified: (serverReceipt) => setPrivacyReceipt(serverReceipt),
            onAgentStart: (agentId) => setActiveAgentId(agentId),
            onAgentComplete: (trace) => {
              setAgentTraces((prev) => [...prev.filter((t) => t.agent_id !== trace.agent_id), trace]);
            },
            onFinalResult: (plan) => {
              setCarePlan(plan);
              setPrivacyReceipt(plan.privacy_receipt);
              setAgentTraces(plan.agent_traces);
              setActiveAgentId(null);
              setIsStreaming(false);
              // Persist synthetic snapshot for explicit Offline Care Mode transparency
              try {
                localStorage.setItem(
                  OFFLINE_CACHE_KEY,
                  JSON.stringify({ savedAt: new Date().toISOString(), plan }),
                );
              } catch {
                // Ignore storage quota issues
              }
            },
          },
        );
      } catch (err) {
        // Explicit Offline Care Mode fallback (never disguised as live!)
        try {
          const cachedRaw = localStorage.getItem(OFFLINE_CACHE_KEY);
          if (cachedRaw) {
            const parsed = JSON.parse(cachedRaw);
            setCarePlan(parsed.plan as CarePlanResponse);
            setServingOfflineSnapshot(parsed.savedAt);
            setActiveAgentId(null);
            setIsStreaming(false);
            return;
          }
        } catch {
          // ignore
        }
        setPipelineError(err instanceof Error ? err.message : "Pipeline execution failed.");
        setIsStreaming(false);
        setActiveAgentId(null);
      }
    },
    [],
  );

  useEffect(() => {
    fetchPersonas()
      .then((list) => {
        setPersonas(list);
        if (modeParam === "custom") {
          const saved = sessionStorage.getItem("caretrace_custom_note");
          const fallbackPersona = list[0];
          if (saved && fallbackPersona) {
            setSelectedPersona(fallbackPersona);
            setLanguage("en");
            executePipeline({
              personaId: "custom_synthetic_note",
              sourceLabel: "Custom Synthetic Discharge Note",
              targetLang: "en",
              patientContext: fallbackPersona.patient_context,
              medications: [],
              previousMedications: [],
              rawNotes: saved,
            });
            return;
          }
        }
        const match = list.find((p) => p.id === personaParam) || list[0];
        if (match) {
          setSelectedPersona(match);
          setLanguage(match.default_language);
          executePipeline({
            personaId: match.id,
            sourceLabel: match.title,
            targetLang: match.default_language,
            patientContext: match.patient_context,
            medications: match.medications,
            previousMedications: match.previous_medications || [],
            rawNotes: match.synthetic_raw_packet,
          });
        }
      })
      .catch((err) => {
        try {
          const cachedRaw = localStorage.getItem(OFFLINE_CACHE_KEY);
          if (cachedRaw) {
            const parsed = JSON.parse(cachedRaw);
            setCarePlan(parsed.plan as CarePlanResponse);
            setServingOfflineSnapshot(parsed.savedAt);
            return;
          }
        } catch {
          // ignore
        }
        setPipelineError(err instanceof Error ? err.message : "Unable to connect to CareTrace API.");
      });
  }, [personaParam, modeParam, executePipeline]);

  const handlePersonaChange = (personaId: string) => {
    const next = personas.find((p) => p.id === personaId);
    if (!next) return;
    setSelectedPersona(next);
    setLanguage(next.default_language);
    setExtraDoctorQuestions([]);
    executePipeline({
      personaId: next.id,
      sourceLabel: next.title,
      targetLang: next.default_language,
      patientContext: next.patient_context,
      medications: next.medications,
      previousMedications: next.previous_medications || [],
      rawNotes: next.synthetic_raw_packet,
    });
  };

  const handleLanguageChange = (nextLang: LanguageCode) => {
    setLanguage(nextLang);
    if (selectedPersona) {
      executePipeline({
        personaId: selectedPersona.id,
        sourceLabel: selectedPersona.title,
        targetLang: nextLang,
        patientContext: selectedPersona.patient_context,
        medications: selectedPersona.medications,
        previousMedications: selectedPersona.previous_medications || [],
        rawNotes: selectedPersona.synthetic_raw_packet,
      });
    }
  };

  const handleImportedDocument = (imp: ImportedPayload) => {
    setActiveTab("plan");
    executePipeline({
      personaId: `imported_${Date.now().toString(36)}`,
      sourceLabel: imp.sourceLabel,
      targetLang: language,
      patientContext: imp.patient_context,
      medications: imp.medications,
      previousMedications: selectedPersona?.previous_medications || [],
      rawNotes: imp.discharge_notes,
      preScrubbedReceipt: imp.privacy_receipt,
    });
  };

  const handleExportFhir = async () => {
    if (!carePlan) return;
    setExportingFhir(true);
    try {
      const bundle = await exportFhirBundle(carePlan);
      const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: "application/fhir+json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `caretrace-${carePlan.case_id}-fhir-r4.json`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setExportingFhir(false);
    }
  };

  const handleSpeakPlan = () => {
    if (isSpeaking) {
      stopSpeaking();
      setIsSpeaking(false);
      return;
    }
    if (!carePlan) return;
    const summaryText = carePlan.verified_claims
      .slice(0, 5)
      .map((c) => c.plain_language_text)
      .join(". ");
    setIsSpeaking(true);
    speakText(summaryText, language, () => setIsSpeaking(false));
  };

  const handleRunWhatIf = async (queryOverride?: string) => {
    const rawQ = (queryOverride ?? whatIfQuery).trim();
    if (!rawQ || !carePlan || !activeContext) return;
    setWhatIfQuery(rawQ);
    setWhatIfLoading(true);
    setCopiedHandoff(false);

    const scrubbed = scrubPayloadClientSide(rawQ);
    try {
      const res = await runWhatIfSimulation({
        query: scrubbed.sanitizedText,
        language,
        current_medications: carePlan.normalized_medications.map((m) => ({
          raw_name: m.raw_name,
          dosage: m.dosage,
          frequency: m.frequency,
          route: m.route,
          status: (m.status as "new" | "continued" | "stopped" | "otc") || "continued",
        })),
        patient_context: activeContext,
        redaction_receipt: scrubbed.receipt,
      });
      setWhatIfResult(res);
      if (res.questions_for_doctor.length > 0 && res.verdict !== "emergency_911") {
        setExtraDoctorQuestions((prev) => Array.from(new Set([...prev, ...res.questions_for_doctor])));
      }
    } catch (err) {
      setPipelineError(err instanceof Error ? err.message : "What-If simulator failed.");
    } finally {
      setWhatIfLoading(false);
    }
  };

  const handleDictateWhatIf = () => {
    setVoiceNotice(null);
    startVoiceDictation(
      language,
      (transcript) => {
        setWhatIfQuery(transcript);
        handleRunWhatIf(transcript);
      },
      (listening, err) => {
        setIsListening(listening);
        if (err) setVoiceNotice(err);
      },
    );
  };

  const handleSubmitTeachBack = async () => {
    if (!carePlan) return;
    setTbLoading(true);
    try {
      const answers = carePlan.teach_back_questions.map((q) => ({
        question_id: q.question_id,
        selected_option_index:
          tbSelectedOptions[q.question_id] !== undefined ? tbSelectedOptions[q.question_id] : null,
        free_text_answer: tbFreeText[q.question_id]?.trim() || null,
      }));
      const res = await evaluateTeachBackQuiz({
        language,
        questions: carePlan.teach_back_questions,
        answers,
      });
      setTbResult(res);
    } catch (err) {
      setPipelineError(err instanceof Error ? err.message : "Teach-Back evaluation failed.");
    } finally {
      setTbLoading(false);
    }
  };

  const openClaimById = (claimId: string) => {
    const found =
      carePlan?.verified_claims.find((c) => c.claim_id === claimId) ||
      whatIfResult?.verified_claims.find((c) => c.claim_id === claimId) ||
      null;
    if (found) setSelectedClaim(found);
  };

  const actionableDiffs = carePlan
    ? carePlan.medication_comparisons.filter((c) => c.difference_type !== "unchanged").length
    : 0;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-5">
      {servingOfflineSnapshot && (
        <div className="rounded-xl bg-amber-50 border-2 border-amber-300 p-3.5 text-xs font-bold text-amber-950">
          OFFLINE CACHED SNAPSHOT — Last retrieved {new Date(servingOfflineSnapshot).toLocaleString()}. External FDA/NIH
          live verification is currently unreachable.
        </div>
      )}

      {/* Top Clinical Command Bar */}
      <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-xs flex flex-col xl:flex-row xl:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <label htmlFor="persona-select" className="block text-[10px] font-bold uppercase tracking-wider text-slate-500">
              Active Synthetic Case ({activeSourceLabel || "Loading..."})
            </label>
            <select
              id="persona-select"
              value={selectedPersona?.id || ""}
              onChange={(e) => handlePersonaChange(e.target.value)}
              className="mt-0.5 rounded-xl border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-bold text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
            >
              {personas.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title} (Age {p.patient_context.age_band})
                </option>
              ))}
            </select>
          </div>

          {/* 4-Language Switcher (EN / ES / HI / KN) */}
          <div>
            <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1">
              <Languages className="h-3 w-3 text-teal-600" />
              Language (Meaning-Preservation Gate)
            </div>
            <div className="mt-0.5 inline-flex rounded-xl border border-slate-200 bg-slate-100 p-0.5">
              {(
                [
                  { code: "en", label: "English" },
                  { code: "es", label: "Español" },
                  { code: "hi", label: "हिन्दी" },
                  { code: "kn", label: "ಕನ್ನಡ" },
                ] as const
              ).map((langOpt) => (
                <button
                  key={langOpt.code}
                  type="button"
                  onClick={() => handleLanguageChange(langOpt.code)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                    language === langOpt.code
                      ? "bg-white text-teal-800 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {langOpt.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setIngestModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-teal-50 border border-teal-200 text-teal-900 text-xs font-bold hover:bg-teal-100 transition-colors cursor-pointer"
          >
            <FileUp className="h-4 w-4" />
            <span>Import PDF / FHIR</span>
          </button>

          <button
            type="button"
            onClick={() => setPrivacyModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold hover:bg-emerald-100 transition-colors cursor-pointer"
          >
            <Eye className="h-4 w-4" />
            <span>
              Privacy ({privacyReceipt?.pii_entities_detected ?? 0} Masked •{" "}
              {privacyReceipt?.pii_tokens_remaining ?? 0} Sent)
            </span>
          </button>

          <button
            type="button"
            onClick={handleSpeakPlan}
            disabled={!carePlan}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 border border-slate-200 text-slate-800 text-xs font-bold hover:bg-slate-200 disabled:opacity-50 transition-colors cursor-pointer"
          >
            {isSpeaking ? <VolumeX className="h-4 w-4 text-rose-600" /> : <Volume2 className="h-4 w-4 text-teal-600" />}
            <span>{isSpeaking ? "Stop" : "Audio"}</span>
          </button>

          <button
            type="button"
            onClick={handleExportFhir}
            disabled={!carePlan || exportingFhir}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 border border-slate-200 text-slate-800 text-xs font-bold hover:bg-slate-200 disabled:opacity-50 transition-colors cursor-pointer"
          >
            <Download className="h-4 w-4 text-indigo-700" />
            <span>Export FHIR R4</span>
          </button>

          <button
            type="button"
            onClick={() => setBriefModalOpen(true)}
            disabled={!carePlan}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900 text-white text-xs font-bold hover:bg-teal-700 disabled:opacity-50 transition-colors cursor-pointer"
          >
            <FileText className="h-4 w-4" />
            <span>Clinician Brief</span>
          </button>
        </div>
      </div>

      {pipelineError && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-sm text-rose-800">
          <strong>Error:</strong> {pipelineError}
        </div>
      )}

      {/* Live 5-Layer SSE Stepper */}
      <AgentStepper
        activeAgentId={activeAgentId}
        traces={agentTraces}
        privacyReceipt={privacyReceipt}
        totalDurationMs={carePlan?.total_duration_ms}
        isStreaming={isStreaming}
      />

      {/* Focused 6-Tab Workspace Navigation */}
      <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-200 pb-2.5">
        {(
          [
            {
              id: "plan",
              label: "Care Plan",
              icon: BookOpenCheck,
              badge: carePlan ? `${carePlan.verified_claims.length}` : undefined,
            },
            {
              id: "reconciliation",
              label: "Med Reconciliation",
              icon: GitCompare,
              badge: carePlan ? `${actionableDiffs} Diffs` : undefined,
            },
            {
              id: "caregaps",
              label: "Care Gaps & Follow-Up",
              icon: ClipboardList,
              badge: carePlan ? `${carePlan.care_gaps.length} Gaps` : undefined,
            },
            {
              id: "whatif",
              label: '"What-If" & 911 Guard',
              icon: FlaskConical,
              badge: "Live",
            },
            {
              id: "teachback",
              label: "Teach-Back",
              icon: GraduationCap,
              badge: tbResult ? `${tbResult.readiness_score}%` : "3 Qs",
            },
            {
              id: "careteam",
              label: "Care Team",
              icon: Users,
              badge: "RBAC",
            },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs sm:text-sm font-bold transition-all cursor-pointer ${
                active
                  ? "bg-teal-600 text-white shadow-xs"
                  : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50"
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{tab.label}</span>
              {tab.badge && (
                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    active ? "bg-white/20 text-white" : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* TAB 1: VERIFIED CARE PLAN & SCHEDULE */}
      {activeTab === "plan" && (
        <div className="space-y-6">
          {!carePlan ? (
            <div className="rounded-2xl bg-white border border-slate-200 p-10 text-center space-y-3">
              <Loader2 className="h-8 w-8 animate-spin text-teal-600 mx-auto" />
              <div className="text-sm font-bold text-slate-800">
                Scrubbing PII locally &amp; running 4-agent verification, reconciliation &amp; care-gap pipeline...
              </div>
            </div>
          ) : (
            <>
              {/* Trust & Grounding Summary Strip */}
              <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
                <div className="rounded-xl bg-white border border-slate-200 p-3.5">
                  <div className="text-[11px] font-bold uppercase text-slate-500">Claim Grounding</div>
                  <div className="font-mono-code text-xl font-extrabold text-emerald-700 mt-0.5">
                    {carePlan.grounding_score}%
                  </div>
                  <div className="text-[11px] text-slate-500">Click any badge for source</div>
                </div>
                <div className="rounded-xl bg-white border border-slate-200 p-3.5">
                  <div className="text-[11px] font-bold uppercase text-slate-500">Meaning ({language.toUpperCase()})</div>
                  <div className="font-mono-code text-sm font-extrabold text-teal-700 mt-1.5">
                    {carePlan.meaning_preservation_state}
                  </div>
                  <div className="text-[11px] text-slate-500">Parity: {carePlan.dosage_parity_rate}%</div>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveTab("reconciliation")}
                  className="text-left rounded-xl bg-white border border-slate-200 hover:border-indigo-400 p-3.5 cursor-pointer"
                >
                  <div className="text-[11px] font-bold uppercase text-slate-500">Med Diffs</div>
                  <div className="font-mono-code text-xl font-extrabold text-indigo-700 mt-0.5">
                    {actionableDiffs} Flagged
                  </div>
                  <div className="text-[11px] text-indigo-700 font-semibold">Inspect Diff →</div>
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("caregaps")}
                  className="text-left rounded-xl bg-white border border-slate-200 hover:border-rose-400 p-3.5 cursor-pointer"
                >
                  <div className="text-[11px] font-bold uppercase text-slate-500">Care Gaps</div>
                  <div className="font-mono-code text-xl font-extrabold text-rose-700 mt-0.5">
                    {carePlan.care_gaps.length} Found
                  </div>
                  <div className="text-[11px] text-rose-700 font-semibold">Open Gap Report →</div>
                </button>
                <div className="rounded-xl bg-white border border-slate-200 p-3.5">
                  <div className="text-[11px] font-bold uppercase text-slate-500">Safe Harbor</div>
                  <div className="font-mono-code text-xl font-extrabold text-slate-900 mt-0.5">
                    Age {activeContext?.age_band}
                  </div>
                  <div className="text-[11px] text-slate-500">0 test PII sent over wire</div>
                </div>
              </div>

              {/* Baseline Safety Findings */}
              {carePlan.safety_findings.length > 0 && (
                <div className="rounded-2xl border-2 border-amber-300 bg-amber-50/70 p-5 space-y-3">
                  <div className="flex items-center gap-2 text-amber-900 font-extrabold text-sm">
                    <AlertTriangle className="h-5 w-5 text-amber-600" />
                    <span>Active Regimen Safety Alert(s) Detected by 3-Tier Hybrid Engine</span>
                  </div>
                  <div className="space-y-3">
                    {carePlan.safety_findings.map((finding) => {
                      const matchedClaim = carePlan.verified_claims.find(
                        (c) => c.provenance.rule_trigger === finding.provenance.rule_trigger,
                      );
                      return (
                        <div
                          key={finding.finding_id}
                          className="rounded-xl bg-white border border-amber-200 p-4 space-y-2"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-bold text-sm text-slate-900">{finding.title}</span>
                            {matchedClaim && (
                              <button
                                type="button"
                                onClick={() => setSelectedClaim(matchedClaim)}
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-teal-50 border border-teal-300 text-teal-800 text-[11px] font-bold hover:bg-teal-100 cursor-pointer"
                              >
                                <ShieldCheck className="h-3.5 w-3.5" />
                                Inspect Verbatim FDA Proof
                              </button>
                            )}
                          </div>
                          <p className="text-xs text-slate-700 leading-relaxed">{finding.caregiver_guidance}</p>
                          <div className="text-[11px] font-medium text-teal-900 bg-teal-50/60 border border-teal-100 rounded-lg px-3 py-1.5">
                            <strong>Ask Your Doctor:</strong> {finding.doctor_question}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Daily Medication Schedule */}
              <div className="space-y-3">
                <h2 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                  <Clock className="h-4 w-4 text-teal-600" />
                  Daily Medication Schedule (Click Any Provenance Badge for XAI Proof)
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {carePlan.daily_schedule.map((slot) => (
                    <div
                      key={slot.time_of_day}
                      className="rounded-2xl bg-white border border-slate-200 p-5 space-y-3 shadow-xs"
                    >
                      <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                        <h3 className="text-sm font-extrabold text-slate-900">{slot.label}</h3>
                        <span className="font-mono-code text-[11px] font-semibold text-slate-500">
                          {slot.entries.length} med(s)
                        </span>
                      </div>
                      <div className="space-y-3">
                        {slot.entries.map((entry, idx) => (
                          <div
                            key={`${slot.time_of_day}-${idx}`}
                            className="rounded-xl bg-slate-50 border border-slate-200/80 p-3.5 space-y-1.5"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex items-center gap-2">
                                <span className="text-sm font-bold text-slate-900">{entry.drug_name}</span>
                                <span
                                  className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${
                                    entry.status === "new"
                                      ? "bg-teal-600 text-white"
                                      : entry.status === "otc"
                                        ? "bg-amber-100 text-amber-900"
                                        : "bg-slate-200 text-slate-700"
                                  }`}
                                >
                                  {entry.status}
                                </span>
                              </div>
                              <button
                                type="button"
                                onClick={() => openClaimById(entry.claim_id)}
                                className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-800 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full hover:bg-emerald-100 cursor-pointer"
                              >
                                <CheckCircle2 className="h-3 w-3" />
                                Verified XAI Source
                              </button>
                            </div>
                            <div className="font-mono-code text-xs font-semibold text-teal-800">
                              {entry.dosage} • {entry.frequency}
                            </div>
                            {entry.note && (
                              <p className="text-xs text-slate-600 leading-relaxed">{entry.note}</p>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Atomic Claim Ledger + When to Call 911 */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-base font-extrabold text-slate-900">
                      Atomic Claim Verification Ledger (SUPPORTED / CONFLICTING / INSUFFICIENT)
                    </h2>
                    <span className="text-xs text-slate-500">Click any card for XAI Drawer</span>
                  </div>
                  <div className="space-y-2.5">
                    {carePlan.verified_claims.map((claim) => (
                      <button
                        key={claim.claim_id}
                        type="button"
                        onClick={() => setSelectedClaim(claim)}
                        className="w-full text-left rounded-xl border border-slate-200 hover:border-teal-400 hover:bg-teal-50/30 p-3.5 transition-all space-y-2 cursor-pointer"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span
                              className={`inline-flex items-center gap-1 text-[11px] font-bold border px-2 py-0.5 rounded-full ${
                                claim.evidence_verdict === "CONFLICTING"
                                  ? "bg-amber-50 text-amber-900 border-amber-300"
                                  : claim.evidence_verdict === "INSUFFICIENT_EVIDENCE"
                                    ? "bg-rose-50 text-rose-800 border-rose-200"
                                    : "bg-emerald-50 text-emerald-800 border-emerald-200"
                              }`}
                            >
                              <CheckCircle2 className="h-3 w-3" />
                              {claim.evidence_verdict || "SUPPORTED"} | {claim.provenance.source_type.toUpperCase()}
                            </span>
                            {claim.category === "medication_instruction" && (
                              <span className="text-[11px] font-bold bg-teal-50 text-teal-800 border border-teal-200 px-2 py-0.5 rounded-full">
                                {claim.translation_review_state || "CHECKED"}
                              </span>
                            )}
                          </div>
                          <span className="font-mono-code text-[11px] text-slate-500">Inspect →</span>
                        </div>
                        <p className="text-xs sm:text-sm text-slate-800 leading-relaxed">
                          {claim.plain_language_text}
                        </p>
                      </button>
                    ))}
                  </div>
                </div>

                {/* When to Call 911 Reference Card */}
                <div className="rounded-2xl bg-rose-50/60 border-2 border-rose-200 p-5 space-y-3 h-fit">
                  <div className="flex items-center gap-2 text-rose-900">
                    <PhoneCall className="h-5 w-5 text-rose-600" />
                    <h2 className="text-sm font-extrabold uppercase tracking-wide">
                      When to Call Emergency Services
                    </h2>
                  </div>
                  <p className="text-xs text-rose-800">
                    Documented warning signs (parsed safely without triggering a false alarm):
                  </p>
                  <ul className="space-y-2 text-xs text-slate-800">
                    {carePlan.when_to_call_911.map((item, idx) => (
                      <li key={idx} className="flex items-start gap-2 bg-white/80 border border-rose-200/80 rounded-lg p-2.5">
                        <AlertOctagon className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                  <button
                    type="button"
                    onClick={() => setActiveTab("whatif")}
                    className="w-full mt-2 px-3.5 py-2.5 rounded-xl bg-rose-600 text-white text-xs font-bold hover:bg-rose-700 transition-colors cursor-pointer"
                  >
                    Test Live Emergency &amp; OTC What-If Simulator →
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 2: CROSS-DOCUMENT MEDICATION RECONCILIATION */}
      {activeTab === "reconciliation" && carePlan && (
        <ReconciliationPanel comparisons={carePlan.medication_comparisons} />
      )}

      {/* TAB 3: CARE GAP INTELLIGENCE & FOLLOW-UP TIMELINE */}
      {activeTab === "caregaps" && carePlan && (
        <CareGapsFollowUpPanel caseId={carePlan.case_id} careGaps={carePlan.care_gaps} />
      )}

      {/* TAB 4: INTERACTIVE WHAT-IF SAFETY SIMULATOR */}
      {activeTab === "whatif" && (
        <div className="space-y-6">
          <div className="rounded-2xl bg-white border border-slate-200 p-6 shadow-xs space-y-4">
            <div>
              <h2 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-teal-600" />
                Interactive &ldquo;What-If&rdquo; Medication &amp; Symptom Safety Simulator
              </h2>
              <p className="text-xs sm:text-sm text-slate-600 mt-1">
                Test OTC/Rx conflicts against this patient&apos;s prescriptions, or enter acute symptoms in EN / ES / HI / KN
                to verify the deterministic emergency firewall bypasses generative AI.
              </p>
            </div>

            {selectedPersona && (
              <div className="space-y-1.5">
                <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                  1-Click Demo Scenarios
                </div>
                <div className="flex flex-wrap gap-2">
                  {selectedPersona.what_if_chips.map((chip) => (
                    <button
                      key={chip.label}
                      type="button"
                      onClick={() => handleRunWhatIf(chip.query)}
                      className={`text-xs font-bold px-3 py-2 rounded-xl border transition-colors cursor-pointer ${
                        chip.type === "emergency"
                          ? "bg-rose-50 text-rose-800 border-rose-200 hover:bg-rose-100"
                          : chip.type === "interaction" || chip.type === "duplicate"
                            ? "bg-amber-50 text-amber-900 border-amber-200 hover:bg-amber-100"
                            : "bg-emerald-50 text-emerald-800 border-emerald-200 hover:bg-emerald-100"
                      }`}
                    >
                      {chip.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleRunWhatIf();
              }}
              className="flex flex-col sm:flex-row gap-2.5"
            >
              <input
                type="text"
                value={whatIfQuery}
                onChange={(e) => setWhatIfQuery(e.target.value)}
                placeholder='Example: "Grandpa has a headache — can he take Advil (ibuprofen)?"'
                className="flex-1 rounded-xl border border-slate-300 px-4 py-3 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={handleDictateWhatIf}
                  className={`inline-flex items-center justify-center gap-1.5 px-4 py-3 rounded-xl border text-xs font-bold transition-colors cursor-pointer ${
                    isListening
                      ? "bg-rose-600 text-white border-rose-600 animate-pulse"
                      : "bg-slate-100 text-slate-800 border-slate-200 hover:bg-slate-200"
                  }`}
                >
                  {isListening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  <span>{isListening ? "Listening..." : "Voice"}</span>
                </button>
                <button
                  type="submit"
                  disabled={whatIfLoading || !whatIfQuery.trim()}
                  className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-teal-600 text-white text-sm font-bold hover:bg-teal-700 disabled:opacity-50 cursor-pointer"
                >
                  {whatIfLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  <span>Check Safety</span>
                </button>
              </div>
            </form>

            {voiceNotice && (
              <div className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
                {voiceNotice}
              </div>
            )}
          </div>

          {whatIfResult && (
            <>
              {whatIfResult.verdict === "emergency_911" ? (
                <div className="rounded-2xl bg-rose-600 text-white p-6 shadow-lg space-y-5 border-4 border-rose-800">
                  <div className="flex items-start gap-3">
                    <AlertOctagon className="h-8 w-8 shrink-0 mt-0.5" />
                    <div>
                      <div className="inline-flex items-center gap-2 text-[11px] font-bold uppercase tracking-wider bg-rose-800 px-2.5 py-0.5 rounded-full mb-1.5">
                        Deterministic Safety Firewall • Bypassed LLM in {whatIfResult.red_flag_result.latency_ms} ms
                      </div>
                      <h3 className="text-xl font-extrabold">{whatIfResult.headline}</h3>
                    </div>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="rounded-xl bg-white/10 border border-white/20 p-4 space-y-2">
                      <div className="text-xs font-bold uppercase tracking-wider text-rose-100">Immediate Steps</div>
                      <ul className="space-y-2 text-sm">
                        {whatIfResult.red_flag_result.immediate_actions.map((act, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="font-bold">{i + 1}.</span>
                            <span>{act}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-xl bg-white text-slate-900 p-4 space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold uppercase tracking-wider text-rose-700">
                          Pre-Filled Emergency Handoff Script
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            navigator.clipboard?.writeText(whatIfResult.red_flag_result.clinician_handoff_script);
                            setCopiedHandoff(true);
                          }}
                          className="inline-flex items-center gap-1 text-xs font-bold text-slate-700 bg-slate-100 hover:bg-slate-200 px-2.5 py-1 rounded-lg cursor-pointer"
                        >
                          <Copy className="h-3.5 w-3.5" />
                          {copiedHandoff ? "Copied!" : "Copy Script"}
                        </button>
                      </div>
                      <p className="font-mono-code text-xs bg-slate-50 border border-slate-200 p-3 rounded-lg leading-relaxed">
                        {whatIfResult.red_flag_result.clinician_handoff_script}
                      </p>
                      <div className="grid grid-cols-2 gap-2 text-xs">
                        {whatIfResult.red_flag_result.crisis_numbers.map((c) => (
                          <div key={c.region} className="rounded-lg bg-rose-50 border border-rose-200 px-2.5 py-1.5">
                            <div className="text-[10px] text-rose-700 font-semibold">{c.region}</div>
                            <div className="font-mono-code font-extrabold text-rose-900">{c.number}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div
                  className={`rounded-2xl border-2 p-6 space-y-4 bg-white shadow-xs ${
                    whatIfResult.verdict === "danger"
                      ? "border-rose-300"
                      : whatIfResult.verdict === "caution"
                        ? "border-amber-300"
                        : "border-emerald-300"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <span
                        className={`px-3 py-1 rounded-full text-xs font-extrabold uppercase tracking-wider ${
                          whatIfResult.verdict === "danger"
                            ? "bg-rose-100 text-rose-800"
                            : whatIfResult.verdict === "caution"
                              ? "bg-amber-100 text-amber-900"
                              : "bg-emerald-100 text-emerald-800"
                        }`}
                      >
                        {whatIfResult.verdict.replace(/_/g, " ")}
                      </span>
                      <span className="font-mono-code text-xs text-slate-500">
                        Verified in {whatIfResult.latency_ms} ms • 0 PII Sent
                      </span>
                    </div>
                    {whatIfResult.red_flag_result.negated_mentions.length > 0 && (
                      <span className="inline-flex items-center gap-1 text-xs font-bold bg-emerald-50 text-emerald-800 border border-emerald-200 px-2.5 py-1 rounded-full">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Negation Filter Passed (No False 911)
                      </span>
                    )}
                  </div>
                  <h3 className="text-lg font-extrabold text-slate-900">{whatIfResult.headline}</h3>
                  <p className="text-sm text-slate-700 leading-relaxed">{whatIfResult.plain_language_answer}</p>

                  {whatIfResult.verified_claims.length > 0 && (
                    <div className="space-y-2.5 pt-2">
                      {whatIfResult.verified_claims.map((claim) => (
                        <div
                          key={claim.claim_id}
                          className="rounded-xl bg-slate-50 border border-slate-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                        >
                          <div className="space-y-1">
                            <div className="text-xs font-bold text-slate-900">{claim.provenance.authority}</div>
                            <p className="text-xs text-slate-600 italic">
                              &ldquo;{claim.provenance.verbatim_excerpt}&rdquo;
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => setSelectedClaim(claim)}
                            className="shrink-0 inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-teal-600 text-white text-xs font-bold hover:bg-teal-700 cursor-pointer"
                          >
                            <ShieldCheck className="h-4 w-4" />
                            Open XAI Drawer
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  {whatIfResult.questions_for_doctor.length > 0 && (
                    <div className="rounded-xl bg-teal-50/70 border border-teal-200 p-4 space-y-2">
                      <div className="text-xs font-bold uppercase tracking-wider text-teal-900 flex items-center gap-1.5">
                        <HelpCircle className="h-4 w-4" />
                        Questions to Ask Your Doctor or Pharmacist (Auto-Added to Clinician Brief)
                      </div>
                      <ul className="list-disc list-inside text-xs sm:text-sm text-slate-800 space-y-1">
                        {whatIfResult.questions_for_doctor.map((q, idx) => (
                          <li key={idx}>{q}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* TAB 5: TEACH-BACK COMMUNICATION CHECK */}
      {activeTab === "teachback" && carePlan && (
        <div className="rounded-2xl bg-white border border-slate-200 p-6 shadow-xs space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
                <GraduationCap className="h-5 w-5 text-teal-600" />
                Teach-Back Communication Clarity Check
              </h2>
              <p className="text-xs sm:text-sm text-slate-600 mt-1">
                Checks whether CareTrace explained the supplied instructions clearly (communication-support feature —{" "}
                <strong>not</strong> a clinical competency score or guarantee of safe self-management).
              </p>
            </div>
            {tbResult && (
              <div className="rounded-2xl bg-teal-50 border border-teal-200 px-4 py-2.5 text-center">
                <div className="text-[10px] font-bold uppercase text-teal-800">Communication Clarity</div>
                <div className="font-mono-code text-2xl font-extrabold text-teal-700">
                  {tbResult.readiness_score}%
                </div>
              </div>
            )}
          </div>

          <div className="space-y-5">
            {carePlan.teach_back_questions.map((q, qIdx) => {
              const feedback = tbResult?.feedback_items.find((f) => f.question_id === q.question_id);
              return (
                <div key={q.question_id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-sm font-bold text-slate-900">
                      {qIdx + 1}. {q.prompt}
                    </h3>
                    <button
                      type="button"
                      onClick={() => openClaimById(q.related_claim_id)}
                      className="shrink-0 text-[11px] font-bold text-teal-700 hover:underline cursor-pointer"
                    >
                      Source Proof →
                    </button>
                  </div>
                  <div className="space-y-2">
                    {q.options.map((opt, optIdx) => {
                      const selected = tbSelectedOptions[q.question_id] === optIdx;
                      return (
                        <button
                          key={optIdx}
                          type="button"
                          onClick={() =>
                            setTbSelectedOptions((prev) => ({ ...prev, [q.question_id]: optIdx }))
                          }
                          className={`w-full text-left px-3.5 py-2.5 rounded-xl border text-xs sm:text-sm transition-all cursor-pointer ${
                            selected
                              ? "bg-teal-50 border-teal-500 text-teal-950 font-semibold ring-2 ring-teal-200/70"
                              : "bg-white border-slate-200 text-slate-700 hover:border-slate-300"
                          }`}
                        >
                          {opt}
                        </button>
                      );
                    })}
                  </div>
                  <input
                    type="text"
                    value={tbFreeText[q.question_id] || ""}
                    onChange={(e) =>
                      setTbFreeText((prev) => ({ ...prev, [q.question_id]: e.target.value }))
                    }
                    placeholder="Optional: explain in your own words"
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                  {feedback && (
                    <div
                      className={`rounded-xl p-3 text-xs font-medium border ${
                        feedback.is_correct
                          ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                          : "bg-amber-50 border-amber-200 text-amber-950"
                      }`}
                    >
                      <strong>{feedback.is_correct ? "✓ Clear:" : "Simpler Explanation:"}</strong> {feedback.feedback}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <button
              type="button"
              onClick={handleSubmitTeachBack}
              disabled={tbLoading}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-teal-600 text-white text-sm font-bold hover:bg-teal-700 disabled:opacity-50 cursor-pointer"
            >
              {tbLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
              Check Communication Clarity
            </button>
            {tbResult && <p className="text-xs font-semibold text-slate-700 max-w-xl">{tbResult.summary}</p>}
          </div>
        </div>
      )}

      {/* TAB 6: CAREGIVER COLLABORATION NETWORK */}
      {activeTab === "careteam" && carePlan && <CareTeamPanel caseId={carePlan.case_id} />}

      {/* Modals & XAI Drawer */}
      <PrivacyDiffModal
        open={privacyModalOpen}
        onClose={() => setPrivacyModalOpen(false)}
        rawText={rawPacketText}
        sanitizedText={sanitizedPacketText}
        receipt={privacyReceipt}
      />

      <ProvenanceDrawer claim={selectedClaim} onClose={() => setSelectedClaim(null)} />

      <ClinicianBriefModal
        open={briefModalOpen}
        onClose={() => setBriefModalOpen(false)}
        brief={carePlan?.clinician_brief || null}
        extraQuestions={extraDoctorQuestions}
        missedTeachBackTopics={tbResult?.missed_topics_for_clinician || []}
      />

      <IngestModal
        open={ingestModalOpen}
        onClose={() => setIngestModalOpen(false)}
        onImported={handleImportedDocument}
      />
    </div>
  );
}

export default function WorkspacePage() {
  return (
    <Suspense
      fallback={
        <div className="max-w-7xl mx-auto px-4 py-16 text-center text-sm text-slate-600">
          Loading CareTrace 2.0 Clinical Workspace...
        </div>
      }
    >
      <WorkspaceContent />
    </Suspense>
  );
}
