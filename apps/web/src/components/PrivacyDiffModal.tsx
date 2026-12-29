"use client";

import { Lock, ShieldCheck, X, CheckCircle2, EyeOff } from "lucide-react";
import type { RedactionReceipt } from "@/lib/types";

interface PrivacyDiffModalProps {
  open: boolean;
  onClose: () => void;
  rawText: string;
  sanitizedText: string;
  receipt: RedactionReceipt | null;
}

export function PrivacyDiffModal({
  open,
  onClose,
  rawText,
  sanitizedText,
  receipt,
}: PrivacyDiffModalProps) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-5xl w-full max-h-[90vh] flex flex-col overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Glass-Box Local Privacy Shield — Raw vs. Wire Payload Diff
              </h2>
              <p className="text-xs text-slate-600">
                Scrubbed locally in your browser BEFORE HTTP transmission + re-verified by FastAPI Zero-Trust PII Gate.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-slate-500 hover:bg-slate-200 hover:text-slate-900 cursor-pointer"
            aria-label="Close privacy diff"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 overflow-y-auto space-y-5">
          {/* Proof Banner */}
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-sm font-semibold text-emerald-900">
              <Lock className="h-4 w-4 text-emerald-600 shrink-0" />
              <span>
                DevTools Network Proof: {receipt?.pii_entities_detected ?? 0} PII entities scrubbed in-browser •{" "}
                <strong className="underline">{receipt?.pii_tokens_remaining ?? 0} PII tokens sent to server/LLM</strong>
              </span>
            </div>
            <span className="inline-flex items-center gap-1 text-xs font-bold bg-white text-emerald-800 border border-emerald-300 px-2.5 py-1 rounded-full">
              <CheckCircle2 className="h-3.5 w-3.5" />
              HIPAA Safe Harbor Age Bands Active
            </span>
          </div>

          {/* Side-by-side Diff */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl border border-rose-200 bg-rose-50/40 overflow-hidden flex flex-col">
              <div className="px-3.5 py-2.5 bg-rose-100/70 border-b border-rose-200 flex items-center justify-between">
                <span className="text-xs font-bold text-rose-900 flex items-center gap-1.5">
                  <EyeOff className="h-3.5 w-3.5" />
                  LOCAL ONLY — Raw Synthetic Discharge Packet (Never Transmitted)
                </span>
              </div>
              <pre className="p-3.5 font-mono-code text-[11px] leading-relaxed text-slate-800 whitespace-pre-wrap overflow-x-auto max-h-64 overflow-y-auto">
                {rawText || "No raw packet loaded."}
              </pre>
            </div>

            <div className="rounded-xl border border-emerald-200 bg-emerald-50/30 overflow-hidden flex flex-col">
              <div className="px-3.5 py-2.5 bg-emerald-100/70 border-b border-emerald-200 flex items-center justify-between">
                <span className="text-xs font-bold text-emerald-900 flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  WIRE PAYLOAD — Sanitized Text Sent to FastAPI & LLM
                </span>
              </div>
              <pre className="p-3.5 font-mono-code text-[11px] leading-relaxed text-slate-900 whitespace-pre-wrap overflow-x-auto max-h-64 overflow-y-auto">
                {sanitizedText || "No sanitized payload."}
              </pre>
            </div>
          </div>

          {/* Itemized Audit Table */}
          {receipt && receipt.redaction_items.length > 0 && (
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                Itemized Redaction Audit Receipt ({receipt.redaction_items.length} Transformations)
              </h3>
              <div className="border border-slate-200 rounded-xl overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                    <tr>
                      <th className="px-3 py-2 font-semibold">Category</th>
                      <th className="px-3 py-2 font-semibold">Original Synthetic Value</th>
                      <th className="px-3 py-2 font-semibold">Sanitized Wire Token</th>
                      <th className="px-3 py-2 font-semibold">HIPAA Safe Harbor Rule</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {receipt.redaction_items.map((item, i) => (
                      <tr key={i} className="hover:bg-slate-50">
                        <td className="px-3 py-2 font-mono-code text-[11px] text-slate-700">
                          {item.field}
                        </td>
                        <td className="px-3 py-2 font-mono-code text-[11px] text-rose-700 line-through">
                          {item.original_preview}
                        </td>
                        <td className="px-3 py-2 font-mono-code text-[11px] font-semibold text-emerald-800">
                          {item.sanitized}
                        </td>
                        <td className="px-3 py-2 text-slate-600">{item.rule}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
