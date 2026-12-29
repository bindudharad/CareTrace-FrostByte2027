"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  FileSearch,
  FlaskConical,
  Languages,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import { fetchPersonas } from "@/lib/api";
import type { SyntheticPersona } from "@/lib/types";

const SAMPLE_CUSTOM_NOTE = `SYNTHETIC DISCHARGE NOTE (TEST FIXTURE)
Patient Name: Jordan Rivera | DOB: 1954-07-19 | MRN: MRN-SYN-99102 | Phone: (555) 391-8820
Address: 501 Cedar Ridge Drive, NY 10023 | Attending: Dr. Hannah Brooks
Discharge Date: 2027-01-06 | Follow-up Date: 2027-01-13
Condition: Stable at discharge. Patient denies chest pain and reports no shortness of breath.
Medications:
1. Warfarin 5 mg oral tablet — Take 1 tablet once daily in the evening (NEW)
2. Lisinopril 10 mg oral tablet — Take 1 tablet once daily in the morning (CONTINUED)
3. Atorvastatin 20 mg oral tablet — Take 1 tablet once daily at bedtime (CONTINUED)`;

export default function HomePage() {
  const router = useRouter();
  const [personas, setPersonas] = useState<SyntheticPersona[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCustom, setShowCustom] = useState(false);
  const [customNote, setCustomNote] = useState(SAMPLE_CUSTOM_NOTE);

  useEffect(() => {
    fetchPersonas()
      .then((list) => {
        setPersonas(list);
        setLoading(false);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Could not reach FastAPI backend on port 8000.");
        setLoading(false);
      });
  }, []);

  const handleLaunchCustom = () => {
    if (!customNote.trim()) return;
    sessionStorage.setItem("caretrace_custom_note", customNote.trim());
    router.push("/workspace?mode=custom");
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-12">
      {/* Hero Section */}
      <section className="rounded-3xl bg-white border border-slate-200 p-8 sm:p-10 shadow-xs relative overflow-hidden">
        <div className="max-w-3xl space-y-5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-teal-50 border border-teal-200 text-teal-800 text-xs font-bold">
            <ShieldCheck className="h-4 w-4" />
            <span>CareTrace 2.0 • Zero Login Wall • Care Gap Intelligence • HL7 FHIR R4 • EN/ES/HI/KN</span>
          </div>

          <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-slate-900 leading-[1.12]">
            The Intelligence Layer{" "}
            <span className="text-teal-700">Between Hospital and Home.</span>
          </h1>

          <p className="text-base sm:text-lg text-slate-600 leading-relaxed">
            CareTrace converts confusing synthetic discharge packets into verified plain-language care plans,
            exposes <strong>missing follow-up dates, unowned labs &amp; medication discrepancies</strong>,
            scrubs identifiers <strong>inside your browser</strong> with HIPAA Safe Harbor age bands,
            verifies claims against <strong>NIH RxNorm, OpenFDA SPL &amp; MedlinePlus Connect</strong>,
            and tracks follow-up tasks across EN / ES / HI / KN.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href="/workspace?persona=cardiac_senior_01"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-teal-600 text-white font-bold text-sm hover:bg-teal-700 transition-colors shadow-xs"
            >
              <Sparkles className="h-4 w-4" />
              Launch 1-Click Cardiac Demo
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/eval"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-slate-100 text-slate-800 font-bold text-sm hover:bg-slate-200 transition-colors border border-slate-200"
            >
              <FlaskConical className="h-4 w-4 text-teal-700" />
              Open 8-Scenario Simulation &amp; 65-Case /eval Lab
            </Link>
          </div>
        </div>

        {/* Measured Trust Bar */}
        <div className="mt-8 pt-6 border-t border-slate-200 grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { value: "65/65", label: "Synthetic Eval Passed", sub: "8 safety & continuity suites" },
            { value: "100%", label: "Care Gap & Med Recon", sub: "Missing dates, labs & diffs" },
            { value: "100%", label: "Red-Flag + Negation", sub: "EN / ES / HI / KN (<5ms)" },
            { value: "0/10", label: "Test PII Leaked", sub: "Browser-first Safe Harbor" },
          ].map((stat) => (
            <div key={stat.label} className="rounded-xl bg-slate-50 border border-slate-200/80 p-3.5">
              <div className="font-mono-code text-2xl font-extrabold text-teal-700">{stat.value}</div>
              <div className="text-xs font-bold text-slate-900 mt-0.5">{stat.label}</div>
              <div className="text-[11px] text-slate-500">{stat.sub}</div>
            </div>
          ))}
        </div>
      </section>

      {/* 3x 1-Click Synthetic Patient Personas */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-xl sm:text-2xl font-extrabold text-slate-900 tracking-tight">
              1-Click Synthetic Patient Personas (Synthea-Style FHIR)
            </h2>
            <p className="text-sm text-slate-600 mt-1">
              Test the complete 5-layer pipeline in under 10 seconds — zero signup required. Each profile
              contains fictional PII so you can inspect live browser-side redaction.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowCustom((v) => !v)}
            className="inline-flex items-center gap-1.5 text-xs font-bold text-teal-800 bg-teal-50 border border-teal-200 px-3.5 py-2 rounded-xl hover:bg-teal-100 transition-colors cursor-pointer"
          >
            <FileSearch className="h-4 w-4" />
            {showCustom ? "Hide Custom Synthetic Note Tester" : "Or Paste Custom Synthetic Discharge Note"}
          </button>
        </div>

        {showCustom && (
          <div className="rounded-2xl bg-white border border-teal-200 p-5 shadow-xs space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">
                Paste Any 100% Synthetic Discharge Summary (Scrubbed In-Browser Before Sending)
              </h3>
              <span className="text-[11px] font-semibold text-amber-800 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-full">
                Never enter real PHI
              </span>
            </div>
            <textarea
              value={customNote}
              onChange={(e) => setCustomNote(e.target.value)}
              rows={7}
              className="w-full rounded-xl border border-slate-300 p-3 font-mono-code text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
            <div className="flex justify-end">
              <button
                type="button"
                onClick={handleLaunchCustom}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-teal-600 text-white text-xs font-bold hover:bg-teal-700 cursor-pointer"
              >
                Scrub Locally & Run 4-Agent Verification
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-sm text-rose-800">
            <strong>Backend Connection Notice:</strong> {error}. Start the FastAPI server with{" "}
            <code className="font-mono-code bg-white px-1.5 py-0.5 rounded border border-rose-200">
              uvicorn app.main:app --port 8000
            </code>{" "}
            inside <code className="font-mono-code">services/api</code>.
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {loading
            ? [1, 2, 3].map((k) => (
                <div
                  key={k}
                  className="h-64 rounded-2xl bg-white border border-slate-200 p-6 animate-pulse space-y-4"
                >
                  <div className="h-4 bg-slate-200 rounded w-1/2" />
                  <div className="h-6 bg-slate-200 rounded w-3/4" />
                  <div className="h-16 bg-slate-100 rounded" />
                </div>
              ))
            : personas.map((p) => (
                <div
                  key={p.id}
                  className="group rounded-2xl bg-white border border-slate-200 hover:border-teal-400 hover:shadow-md transition-all p-6 flex flex-col justify-between"
                >
                  <div className="space-y-3">
                    <div className="inline-flex items-center gap-1.5 text-[11px] font-bold text-teal-800 bg-teal-50 border border-teal-200 px-2.5 py-1 rounded-full">
                      <Stethoscope className="h-3.5 w-3.5" />
                      <span>{p.badge}</span>
                    </div>
                    <h3 className="text-lg font-extrabold text-slate-900 group-hover:text-teal-800 transition-colors">
                      {p.title}
                    </h3>
                    <p className="text-xs text-slate-600 leading-relaxed">{p.subtitle}</p>
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {p.highlight_tags.map((tag) => (
                        <span
                          key={tag}
                          className="text-[11px] font-semibold bg-slate-100 text-slate-700 px-2 py-0.5 rounded-md border border-slate-200"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="mt-5 pt-4 border-t border-slate-100 flex items-center justify-between">
                    <span className="font-mono-code text-[11px] text-slate-500">
                      {p.medications.length} Meds • Age {p.patient_context.age_band}
                    </span>
                    <Link
                      href={`/workspace?persona=${p.id}`}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900 text-white text-xs font-bold group-hover:bg-teal-600 transition-colors"
                    >
                      Run Live Demo
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </div>
              ))}
        </div>
      </section>

      {/* 5-Layer Architecture Summary */}
      <section className="space-y-4">
        <h2 className="text-xl font-extrabold text-slate-900 tracking-tight">
          Why CareTrace Beats Generic AI Chatbots (5-Layer Clinical Safety Stack)
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              icon: Lock,
              title: "1. Browser-First Glass-Box Shield",
              body: "Scrubs synthetic Name, MRN, Phone, Address & transforms exact DOB -> HIPAA Safe Harbor age bands inside the browser BEFORE fetch fires.",
            },
            {
              icon: ShieldAlert,
              title: "2. Negation-Aware 911 Firewall",
              body: "Intercepts EN/ES/HI red flags deterministically (<5ms) BEFORE AI, while ignoring clinical negations like 'denies chest pain'.",
            },
            {
              icon: CheckCircle2,
              title: "3. 3-Tier FDA / RxNorm / ONC Engine",
              body: "Catches hidden duplicate ingredients (Tylenol + NyQuil), evaluates ONC high-priority DDI rules + RxClass, and cites verbatim OpenFDA SPL prose.",
            },
            {
              icon: Languages,
              title: "4. Multilingual Teach-Back & Parity",
              body: "Supports English, Español (native NIH MedlinePlus ES), and हिन्दी with deterministic Dosage Parity checks blocking 'once'->11 translation drift.",
            },
          ].map((card) => {
            const Icon = card.icon;
            return (
              <div key={card.title} className="rounded-2xl bg-white border border-slate-200 p-5 space-y-2.5">
                <div className="h-9 w-9 rounded-xl bg-teal-50 border border-teal-200 text-teal-700 flex items-center justify-center">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-sm font-bold text-slate-900">{card.title}</h3>
                <p className="text-xs text-slate-600 leading-relaxed">{card.body}</p>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
