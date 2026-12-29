"use client";

import { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronUp, Loader2, Shield, Cpu } from "lucide-react";
import type { AgentTraceStep, RedactionReceipt } from "@/lib/types";

interface AgentStepperProps {
  activeAgentId: string | null;
  traces: AgentTraceStep[];
  privacyReceipt: RedactionReceipt | null;
  totalDurationMs?: number;
  isStreaming: boolean;
}

const DEFAULT_STAGES = [
  { id: "agent_1_extractor", short: "Agent 1: RxNorm Extractor" },
  { id: "agent_2_retriever", short: "Agent 2: FDA & NIH Retriever" },
  { id: "agent_3_planner", short: "Agent 3: Multilingual Planner" },
  { id: "agent_4_verifier", short: "Agent 4: Claim Verifier" },
];

export function AgentStepper({
  activeAgentId,
  traces,
  privacyReceipt,
  totalDurationMs,
  isStreaming,
}: AgentStepperProps) {
  const [expanded, setExpanded] = useState(false);
  const traceMap = new Map(traces.map((t) => [t.agent_id, t]));

  return (
    <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-teal-600" />
          <h3 className="text-sm font-bold text-slate-900">
            Live 5-Layer Multi-Agent Execution Trace
          </h3>
          {isStreaming ? (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 bg-teal-50 px-2 py-0.5 rounded-full border border-teal-200">
              <Loader2 className="h-3 w-3 animate-spin" />
              Streaming SSE...
            </span>
          ) : totalDurationMs ? (
            <span className="font-mono-code text-[11px] font-semibold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
              Completed in {totalDurationMs} ms
            </span>
          ) : null}
        </div>
        {traces.length > 0 && (
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600 hover:text-teal-700 transition-colors cursor-pointer"
          >
            {expanded ? "Hide Agent Reasoning Logs" : "Inspect Agent Reasoning Logs"}
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
        {/* Layer 1: Browser-First Privacy Shield */}
        <div
          className={`rounded-xl border p-3 transition-all ${
            privacyReceipt
              ? "border-emerald-200 bg-emerald-50/50"
              : "border-slate-200 bg-slate-50"
          }`}
        >
          <div className="flex items-center justify-between gap-1 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">
              Layer 1 • Shield
            </span>
            <Shield className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="text-xs font-semibold text-slate-900">Browser-First PII Gate</div>
          <div className="text-[11px] text-slate-600 mt-0.5">
            {privacyReceipt
              ? `${privacyReceipt.pii_entities_detected} masked • ${privacyReceipt.pii_tokens_remaining} PII sent`
              : "Waiting for input"}
          </div>
        </div>

        {/* Agents 1..4 */}
        {DEFAULT_STAGES.map((stage) => {
          const done = traceMap.get(stage.id);
          const running = activeAgentId === stage.id && !done;
          return (
            <div
              key={stage.id}
              className={`rounded-xl border p-3 transition-all ${
                done
                  ? "border-teal-200 bg-teal-50/40"
                  : running
                    ? "border-teal-400 bg-teal-50 ring-2 ring-teal-200/70"
                    : "border-slate-200 bg-slate-50/70"
              }`}
            >
              <div className="flex items-center justify-between gap-1 mb-1">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                  {stage.id.replace("_", " ").slice(0, 7).toUpperCase()}
                </span>
                {done ? (
                  <CheckCircle2 className="h-4 w-4 text-teal-600" />
                ) : running ? (
                  <Loader2 className="h-4 w-4 text-teal-600 animate-spin" />
                ) : (
                  <span className="h-2.5 w-2.5 rounded-full bg-slate-300" />
                )}
              </div>
              <div className="text-xs font-semibold text-slate-900 leading-snug">
                {stage.short}
              </div>
              <div className="font-mono-code text-[11px] text-slate-500 mt-1">
                {done ? `${done.duration_ms} ms` : running ? "Executing..." : "Queued"}
              </div>
            </div>
          );
        })}
      </div>

      {expanded && traces.length > 0 && (
        <div className="mt-4 pt-4 border-t border-slate-200 space-y-3">
          {traces.map((t) => (
            <div key={t.agent_id} className="rounded-xl bg-slate-50 border border-slate-200 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold text-slate-900">{t.name}</span>
                <span className="font-mono-code text-[11px] bg-white border border-slate-200 px-2 py-0.5 rounded-md text-slate-600">
                  {t.model_used} • {t.duration_ms}ms
                </span>
              </div>
              <p className="text-xs text-slate-700 mt-1">{t.summary}</p>
              {t.details.length > 0 && (
                <ul className="mt-2 space-y-1">
                  {t.details.map((d, idx) => (
                    <li key={idx} className="font-mono-code text-[11px] text-slate-600 flex items-start gap-1.5">
                      <span className="text-teal-600 select-none">›</span>
                      <span>{d}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
