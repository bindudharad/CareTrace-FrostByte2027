"use client";

import { AlertTriangle, CheckCircle2, GitCompare, HelpCircle, ShieldAlert } from "lucide-react";
import type { MedicationComparisonItem } from "@/lib/types";

interface ReconciliationPanelProps {
  comparisons: MedicationComparisonItem[];
}

const BADGE_MAP: Record<
  MedicationComparisonItem["difference_type"],
  { label: string; style: string }
> = {
  removed_or_held: {
    label: "OMITTED / STOPPED",
    style: "bg-rose-100 text-rose-800 border-rose-300",
  },
  dose_changed: {
    label: "DOSE CHANGED",
    style: "bg-amber-100 text-amber-900 border-amber-300",
  },
  frequency_changed: {
    label: "FREQUENCY CHANGED",
    style: "bg-amber-100 text-amber-900 border-amber-300",
  },
  route_changed: {
    label: "ROUTE CHANGED",
    style: "bg-amber-100 text-amber-900 border-amber-300",
  },
  newly_added: {
    label: "NEWLY ADDED",
    style: "bg-teal-100 text-teal-900 border-teal-300",
  },
  duplicate_ingredient_candidate: {
    label: "DUPLICATE INGREDIENT",
    style: "bg-rose-100 text-rose-800 border-rose-300",
  },
  unmatched_needs_review: {
    label: "UNMATCHED — REVIEW",
    style: "bg-purple-100 text-purple-900 border-purple-300",
  },
  unchanged: {
    label: "CONSISTENT",
    style: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
};

export function ReconciliationPanel({ comparisons }: ReconciliationPanelProps) {
  const actionableCount = comparisons.filter((c) => c.difference_type !== "unchanged").length;

  return (
    <div className="space-y-5">
      {/* Clinical Safety Boundary Banner */}
      <div className="rounded-2xl bg-indigo-50/70 border border-indigo-200 p-4 flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5 max-w-3xl">
          <GitCompare className="h-5 w-5 text-indigo-700 shrink-0 mt-0.5" />
          <div>
            <h2 className="text-sm font-extrabold text-indigo-950">
              Cross-Document Medication Reconciliation ({actionableCount} Difference(s) Flagged for Confirmation)
            </h2>
            <p className="text-xs text-indigo-900/90 mt-0.5 leading-relaxed">
              <strong>Important Safety Rule:</strong> A difference between a previous medication list and a discharge
              summary is <strong>not automatically an error</strong> (changes are often intentional). CareTrace makes
              every change visible and drafts a question — never start, stop, or alter a medicine without confirming
              with a clinician or pharmacist.
            </p>
          </div>
        </div>
      </div>

      {comparisons.length === 0 ? (
        <div className="rounded-2xl bg-white border border-slate-200 p-8 text-center text-sm text-slate-600">
          No previous medication list was supplied for side-by-side comparison. Select one of the 3 synthetic personas
          or upload prior/discharge records to inspect cross-document reconciliation.
        </div>
      ) : (
        <div className="space-y-3">
          {comparisons.map((item) => {
            const badge = BADGE_MAP[item.difference_type] || BADGE_MAP.unchanged;
            const isActionable = item.difference_type !== "unchanged";
            return (
              <div
                key={item.comparison_id}
                className={`rounded-2xl bg-white border p-5 space-y-3 shadow-xs ${
                  isActionable ? "border-amber-200" : "border-slate-200"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`font-mono-code text-[11px] font-extrabold px-2.5 py-0.5 rounded-full border ${badge.style}`}
                    >
                      {badge.label}
                    </span>
                    <h3 className="text-sm font-extrabold text-slate-900">{item.medication_label}</h3>
                    <span className="font-mono-code text-[11px] text-slate-500">
                      RxNorm: {item.normalized_generic} {item.rxcui ? `(RxCUI ${item.rxcui})` : "(Unmatched)"}
                    </span>
                  </div>
                  <span
                    className={`inline-flex items-center gap-1 text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${
                      item.review_status === "consistent"
                        ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                        : item.review_status === "human_review_required"
                          ? "bg-rose-50 text-rose-800 border-rose-200"
                          : "bg-amber-50 text-amber-900 border-amber-200"
                    }`}
                  >
                    {item.review_status === "consistent" ? (
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    ) : item.review_status === "human_review_required" ? (
                      <ShieldAlert className="h-3.5 w-3.5" />
                    ) : (
                      <AlertTriangle className="h-3.5 w-3.5" />
                    )}
                    {item.review_status.replace(/_/g, " ").toUpperCase()}
                  </span>
                </div>

                {/* Side-by-side Previous vs Discharge */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1">
                      Previous Medication Record
                    </div>
                    <div className="font-medium text-slate-800">
                      {item.previous_instruction || "Not listed"}
                    </div>
                  </div>
                  <div className="rounded-xl bg-teal-50/40 border border-teal-200 p-3">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-teal-800 mb-1">
                      Discharge Medication Record
                    </div>
                    <div className="font-semibold text-slate-900">
                      {item.discharge_instruction || "Not listed"}
                    </div>
                  </div>
                </div>

                <p className="text-xs text-slate-700 leading-relaxed">{item.explanation}</p>

                {item.clinician_question && (
                  <div className="rounded-xl bg-teal-50/70 border border-teal-200 px-3.5 py-2 text-xs text-teal-950 flex items-start gap-2">
                    <HelpCircle className="h-4 w-4 text-teal-700 shrink-0 mt-0.5" />
                    <span>
                      <strong>Clinician / Pharmacist Question:</strong> {item.clinician_question}
                    </span>
                  </div>
                )}

                <div className="text-[11px] text-slate-500 font-mono-code">
                  Sources: {item.evidence_locations.join(" • ")}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
