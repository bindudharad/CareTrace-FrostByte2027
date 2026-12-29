"use client";

import { useState } from "react";
import { FileCode2, FileUp, Loader2, Sparkles, X } from "lucide-react";
import { fetchSampleFhirBundle, importFhirBundle, ingestSyntheticPdf } from "@/lib/api";
import type { PatientContext, RawMedication, RedactionReceipt } from "@/lib/types";

export interface ImportedPayload {
  sourceLabel: string;
  patient_context: PatientContext;
  medications: RawMedication[];
  discharge_notes: string;
  privacy_receipt: RedactionReceipt;
}

interface IngestModalProps {
  open: boolean;
  onClose: () => void;
  onImported: (payload: ImportedPayload) => void;
}

export function IngestModal({ open, onClose, onImported }: IngestModalProps) {
  const [tab, setTab] = useState<"fhir" | "pdf">("fhir");
  const [fhirText, setFhirText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleLoadSampleFhir = async () => {
    setBusy(true);
    setError(null);
    try {
      const sample = await fetchSampleFhirBundle();
      setFhirText(JSON.stringify(sample, null, 2));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load sample FHIR R4 bundle.");
    } finally {
      setBusy(false);
    }
  };

  const handleImportFhir = async () => {
    if (!fhirText.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const parsedJson = JSON.parse(fhirText);
      const res = await importFhirBundle(parsedJson);
      onImported({
        sourceLabel: `HL7 FHIR ${res.fhir_version} Bundle (${Object.keys(res.resource_counts).join(", ")})`,
        patient_context: res.patient_context,
        medications: res.medications,
        discharge_notes: res.discharge_notes,
        privacy_receipt: res.privacy_receipt,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid FHIR R4 JSON.");
    } finally {
      setBusy(false);
    }
  };

  const handlePdfUpload = async (file: File | undefined) => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const res = await ingestSyntheticPdf(file);
      onImported({
        sourceLabel: `PDF: ${res.filename} (${res.page_count} page(s))`,
        patient_context: {
          age_band: "65-69",
          sex: "U",
          conditions_icd10: [],
          condition_names: ["Uploaded Synthetic Discharge PDF"],
          allergies: [],
          relative_discharge_day: 0,
          follow_up_day_offset: null,
        },
        medications: res.extracted_medications,
        discharge_notes: res.sanitized_text,
        privacy_receipt: res.privacy_receipt,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF extraction failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-2xl w-full overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Multimodal Import — Synthetic HL7 FHIR R4 or PDF Discharge Packet
            </h2>
            <p className="text-xs text-slate-500">
              100% synthetic test files only. Direct identifiers are immediately generalized via HIPAA Safe Harbor.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-slate-500 hover:bg-slate-200 cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-4">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setTab("fhir")}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border cursor-pointer ${
                tab === "fhir"
                  ? "bg-teal-600 text-white border-teal-600"
                  : "bg-slate-50 text-slate-700 border-slate-200"
              }`}
            >
              <FileCode2 className="h-4 w-4" />
              HL7 FHIR R4 Bundle (.json)
            </button>
            <button
              type="button"
              onClick={() => setTab("pdf")}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border cursor-pointer ${
                tab === "pdf"
                  ? "bg-teal-600 text-white border-teal-600"
                  : "bg-slate-50 text-slate-700 border-slate-200"
              }`}
            >
              <FileUp className="h-4 w-4" />
              Synthetic PDF Upload (.pdf)
            </button>
          </div>

          {error && (
            <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-800">
              {error}
            </div>
          )}

          {tab === "fhir" ? (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-700">
                  Paste HL7 FHIR R4 Bundle JSON (Patient, MedicationRequest, Condition, DiagnosticReport, CarePlan)
                </span>
                <button
                  type="button"
                  onClick={handleLoadSampleFhir}
                  disabled={busy}
                  className="inline-flex items-center gap-1 text-xs font-bold text-teal-800 bg-teal-50 border border-teal-200 px-2.5 py-1 rounded-lg hover:bg-teal-100 cursor-pointer"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  Load Sample Synthea FHIR R4
                </button>
              </div>
              <textarea
                rows={10}
                value={fhirText}
                onChange={(e) => setFhirText(e.target.value)}
                placeholder='{"resourceType": "Bundle", "entry": [...]}'
                className="w-full rounded-xl border border-slate-300 p-3 font-mono-code text-[11px] text-slate-800 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={handleImportFhir}
                  disabled={busy || !fhirText.trim()}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-teal-600 text-white text-xs font-bold hover:bg-teal-700 disabled:opacity-50 cursor-pointer"
                >
                  {busy && <Loader2 className="h-4 w-4 animate-spin" />}
                  Import FHIR R4 &amp; Run 4-Agent Pipeline
                </button>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 p-8 text-center space-y-3">
              <FileUp className="h-8 w-8 text-teal-600 mx-auto" />
              <div className="text-sm font-bold text-slate-900">
                Upload a 100% Synthetic Discharge Summary PDF
              </div>
              <p className="text-xs text-slate-600 max-w-md mx-auto">
                Extracts text with exact <code className="font-mono-code">[Page N, Line M]</code> source coordinates,
                scrubs direct identifiers immediately, and runs Care Gap &amp; Medication Extraction.
              </p>
              <label className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-slate-900 text-white text-xs font-bold hover:bg-teal-700 cursor-pointer">
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
                <span>{busy ? "Extracting PDF..." : "Choose Synthetic .pdf File"}</span>
                <input
                  type="file"
                  accept=".pdf,application/pdf"
                  className="hidden"
                  onChange={(e) => handlePdfUpload(e.target.files?.[0])}
                />
              </label>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
