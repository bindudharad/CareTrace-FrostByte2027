"use client";

import { Printer, X, FileText, AlertTriangle, HelpCircle } from "lucide-react";
import type { ClinicianBrief } from "@/lib/types";

interface ClinicianBriefModalProps {
  open: boolean;
  onClose: () => void;
  brief: ClinicianBrief | null;
  extraQuestions?: string[];
  missedTeachBackTopics?: string[];
}

export function ClinicianBriefModal({
  open,
  onClose,
  brief,
  extraQuestions = [],
  missedTeachBackTopics = [],
}: ClinicianBriefModalProps) {
  if (!open || !brief) return null;

  const allQuestions = Array.from(new Set([...brief.questions_for_clinician, ...extraQuestions]));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-4xl w-full max-h-[90vh] flex flex-col overflow-hidden">
        <div className="no-print px-6 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div className="flex items-center gap-2.5">
            <FileText className="h-5 w-5 text-teal-600" />
            <div>
              <h2 className="text-base font-bold text-slate-900">
                1-Page Pre-Visit Clinician Brief (Zero-PHI Safe Harbor)
              </h2>
              <p className="text-xs text-slate-500">
                Designed to bring to your Day +7 outpatient follow-up or pharmacy visit.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-teal-600 text-white text-xs font-bold hover:bg-teal-700 transition-colors cursor-pointer"
            >
              <Printer className="h-4 w-4" />
              Print / Save PDF
            </button>
            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-lg text-slate-500 hover:bg-slate-200 cursor-pointer"
              aria-label="Close brief"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        <div id="clinician-brief-printable" className="p-6 overflow-y-auto space-y-6 bg-white">
          {/* Header Block */}
          <div className="flex flex-wrap items-start justify-between gap-4 border-b-2 border-slate-900 pb-4">
            <div>
              <div className="text-xs font-bold uppercase tracking-widest text-teal-700">
                CareTrace Care-Transition Summary
              </div>
              <h1 className="text-xl font-extrabold text-slate-900 mt-0.5">
                Pre-Visit Medication Reconciliation & Caregiver Brief
              </h1>
            </div>
            <div className="text-right text-xs text-slate-600 font-mono-code">
              <div>Age Band: {brief.age_band} | Sex: {brief.sex}</div>
              <div>De-identified (HIPAA Safe Harbor)</div>
              <div>Generated: {new Date(brief.generated_at).toLocaleDateString()}</div>
            </div>
          </div>

          {/* Conditions & Allergies */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
            <div className="rounded-xl border border-slate-200 p-3.5">
              <div className="font-bold uppercase tracking-wider text-slate-500 mb-1">
                Active Conditions
              </div>
              <div className="text-sm font-semibold text-slate-900">
                {brief.conditions.join(" • ") || "See discharge record"}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 p-3.5">
              <div className="font-bold uppercase tracking-wider text-slate-500 mb-1">
                Documented Allergies
              </div>
              <div className="text-sm font-semibold text-slate-900">
                {brief.allergies.join(" • ")}
              </div>
            </div>
          </div>

          {/* Reconciled Medication Table */}
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 mb-2">
              Reconciled Medication List (Normalized via NIH RxNorm)
            </h3>
            <div className="border border-slate-200 rounded-xl overflow-hidden">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-100 text-slate-700 border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-2 font-bold">Medication</th>
                    <th className="px-3 py-2 font-bold">Generic / RxCUI</th>
                    <th className="px-3 py-2 font-bold">Dose & Schedule</th>
                    <th className="px-3 py-2 font-bold">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {brief.reconciled_meds.map((m, idx) => (
                    <tr key={idx}>
                      <td className="px-3 py-2 font-semibold text-slate-900">{m.name}</td>
                      <td className="px-3 py-2 font-mono-code text-[11px] text-slate-600">
                        {m.generic} (RxCUI: {m.rxcui})
                      </td>
                      <td className="px-3 py-2 text-slate-800">
                        {m.dosage} — {m.frequency}
                      </td>
                      <td className="px-3 py-2">
                        <span className="font-mono-code text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 border border-slate-300">
                          {m.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Cross-Document Reconciliation Discrepancies */}
          {brief.reconciliation_discrepancies && brief.reconciliation_discrepancies.length > 0 && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-indigo-900 mb-2">
                Cross-Document Medication Reconciliation Differences (Confirm Intended Plan)
              </h3>
              <ul className="list-disc list-inside space-y-1 text-xs text-slate-800">
                {brief.reconciliation_discrepancies.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Care Gaps Summary */}
          {brief.care_gaps_summary && brief.care_gaps_summary.length > 0 && (
            <div className="rounded-xl border border-rose-200 bg-rose-50/50 p-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-rose-900 mb-2">
                Unresolved Care Gaps Identified (Missing Dates / Pending Labs / Ownership)
              </h3>
              <ul className="list-disc list-inside space-y-1 text-xs text-slate-800">
                {brief.care_gaps_summary.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Flagged Interactions */}
          {brief.flagged_interactions.length > 0 && (
            <div className="rounded-xl border border-amber-300 bg-amber-50/70 p-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-amber-900 flex items-center gap-1.5 mb-2">
                <AlertTriangle className="h-4 w-4" />
                Flagged Drug Interactions / Safety Checks
              </h3>
              <ul className="list-disc list-inside space-y-1 text-xs text-slate-800">
                {brief.flagged_interactions.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Teach-Back Gaps if any */}
          {missedTeachBackTopics.length > 0 && (
            <div className="rounded-xl border border-teal-200 bg-teal-50/50 p-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-teal-900 mb-1.5">
                Caregiver Teach-Back Review Topics (Needs Clinician Reinforcement)
              </h3>
              <ul className="list-disc list-inside space-y-1 text-xs text-slate-800">
                {missedTeachBackTopics.map((topic, i) => (
                  <li key={i}>{topic}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Questions for Clinician */}
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 flex items-center gap-1.5 mb-2">
              <HelpCircle className="h-4 w-4 text-teal-600" />
              Prioritized Questions for Follow-Up Visit
            </h3>
            <ol className="list-decimal list-inside space-y-1.5 text-sm text-slate-800">
              {allQuestions.map((q, i) => (
                <li key={i}>{q}</li>
              ))}
            </ol>
          </div>

          {/* Safety Disclaimer */}
          <div className="pt-3 border-t border-slate-200 text-[11px] text-slate-500">
            {brief.disclaimer}
          </div>
        </div>
      </div>
    </div>
  );
}
