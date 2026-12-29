"use client";

import { ExternalLink, ShieldCheck, X, CheckCircle2, AlertTriangle, FileCheck } from "lucide-react";
import type { VerifiedClaim } from "@/lib/types";

interface ProvenanceDrawerProps {
  claim: VerifiedClaim | null;
  onClose: () => void;
}

const SOURCE_LABELS: Record<string, string> = {
  openfda_spl: "U.S. FDA Drug Label (OpenFDA SPL)",
  rxnorm: "NIH RxNorm Ingredient Ontology",
  onc_ddi_rule: "ONC High-Priority DDI Clinical Rule",
  medlineplus: "NIH MedlinePlus Connect",
  synthea_fhir: "Synthea Synthetic FHIR Record",
  ahrq_guideline: "AHRQ Care-Transitions Toolkit",
};

export function ProvenanceDrawer({ claim, onClose }: ProvenanceDrawerProps) {
  if (!claim) return null;

  const pct = Math.round(claim.confidence * 100);
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/45 backdrop-blur-xs">
      <div className="bg-white w-full max-w-lg h-full shadow-2xl border-l border-slate-200 flex flex-col">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div className="flex items-center gap-2.5">
            <FileCheck className="h-5 w-5 text-teal-600" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Explainable AI (XAI) Provenance Drawer
              </h2>
              <p className="font-mono-code text-[11px] text-slate-500">
                Claim ID: {claim.claim_id} • {SOURCE_LABELS[claim.provenance.source_type] || claim.provenance.source_type}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-200 hover:text-slate-900 cursor-pointer"
            aria-label="Close provenance drawer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-5 overflow-y-auto space-y-5 flex-1">
          {/* Verification Status Badges */}
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border ${
                claim.evidence_verdict === "CONFLICTING"
                  ? "bg-rose-50 text-rose-800 border-rose-200"
                  : claim.evidence_verdict === "INSUFFICIENT_EVIDENCE"
                    ? "bg-amber-50 text-amber-900 border-amber-200"
                    : "bg-emerald-50 text-emerald-800 border-emerald-200"
              }`}
            >
              {claim.verification_status === "verified" ? (
                <CheckCircle2 className="h-3.5 w-3.5" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5" />
              )}
              Verdict: {claim.evidence_verdict || "SUPPORTED"}
            </span>

            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border ${
                claim.dosage_parity_passed && claim.translation_review_state !== "HUMAN_REVIEW_REQUIRED"
                  ? "bg-teal-50 text-teal-800 border-teal-200"
                  : "bg-rose-50 text-rose-800 border-rose-200"
              }`}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Meaning Gate: {claim.translation_review_state || (claim.dosage_parity_passed ? "CHECKED" : "HUMAN_REVIEW_REQUIRED")}
            </span>

            {claim.provenance.availability_status && (
              <span className="font-mono-code text-[11px] font-semibold bg-slate-100 text-slate-700 border border-slate-200 px-2 py-0.5 rounded-full">
                Source: {claim.provenance.availability_status}
              </span>
            )}
          </div>

          {/* Generated Plain-Language Claim */}
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">
              Generated Plain-Language Instruction
            </div>
            <p className="text-sm text-slate-900 leading-relaxed font-medium">
              {claim.plain_language_text}
            </p>
          </div>

          {/* Verbatim Official Source Excerpt */}
          <div className="rounded-xl bg-teal-50/50 border border-teal-200 p-4">
            <div className="text-[11px] font-bold uppercase tracking-wider text-teal-800 mb-1.5">
              Verbatim Authoritative Evidence Excerpt
            </div>
            <blockquote className="text-sm text-slate-800 italic leading-relaxed border-l-2 border-teal-500 pl-3">
              &ldquo;{claim.provenance.verbatim_excerpt}&rdquo;
            </blockquote>
            <div className="mt-3 pt-3 border-t border-teal-200/70 space-y-1.5 text-xs text-slate-700">
              <div>
                <span className="font-semibold text-slate-900">Authority:</span>{" "}
                {claim.provenance.authority}
              </div>
              {claim.provenance.rxcui && (
                <div className="font-mono-code text-[11px]">
                  <span className="font-sans font-semibold text-slate-900">NIH RxCUI:</span>{" "}
                  {claim.provenance.rxcui}
                </div>
              )}
              {claim.provenance.rule_trigger && (
                <div className="font-mono-code text-[11px]">
                  <span className="font-sans font-semibold text-slate-900">Deterministic Rule ID:</span>{" "}
                  {claim.provenance.rule_trigger}
                </div>
              )}
            </div>
          </div>

          {/* Confidence & Dosage Parity Audit */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-3">
            <div>
              <div className="flex items-center justify-between text-xs font-semibold text-slate-700 mb-1">
                <span>Grounding Confidence Score</span>
                <span className="font-mono-code text-teal-700">{pct}%</span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full rounded-full bg-teal-600 transition-all"
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
            <div className="text-xs text-slate-600 bg-slate-50 rounded-lg p-2.5 border border-slate-200/80">
              <strong className="text-slate-800">Dosage Parity Check:</strong> {claim.dosage_parity_details}
            </div>
          </div>

          {/* Official External URL */}
          <a
            href={claim.provenance.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-slate-900 text-white text-sm font-semibold hover:bg-slate-800 transition-colors"
          >
            <span>Open Official Source Record</span>
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      </div>
    </div>
  );
}
