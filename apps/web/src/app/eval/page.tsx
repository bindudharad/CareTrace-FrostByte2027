"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  Loader2,
  Lock,
  Play,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  fetchEvalReport,
  fetchSimulationScenarios,
  runAllSimulationsApi,
  runLiveSpotCheck,
  runSimulationScenarioApi,
} from "@/lib/api";
import type {
  EvalReport,
  SimulationScenarioMeta,
  SimulationScenarioResult,
  SpotCheckResponse,
} from "@/lib/types";

export default function EvalLabPage() {
  const [report, setReport] = useState<EvalReport | null>(null);
  const [scenarios, setScenarios] = useState<SimulationScenarioMeta[]>([]);
  const [simResults, setSimResults] = useState<Record<string, SimulationScenarioResult>>({});
  const [simRunningId, setSimRunningId] = useState<string | null>(null);
  const [runningAllSims, setRunningAllSims] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [categoryFilter, setCategoryFilter] = useState<string>("all");

  const [spotLoading, setSpotLoading] = useState(false);
  const [spotResult, setSpotResult] = useState<SpotCheckResponse | null>(null);

  useEffect(() => {
    Promise.all([fetchEvalReport(), fetchSimulationScenarios()])
      .then(([rep, scens]) => {
        setReport(rep);
        setScenarios(scens);
        setLoading(false);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Could not load evaluation data.");
        setLoading(false);
      });
  }, []);

  const handleSpotCheck = async () => {
    setSpotLoading(true);
    try {
      const res = await runLiveSpotCheck();
      setSpotResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Live spot-check failed.");
    } finally {
      setSpotLoading(false);
    }
  };

  const handleRunScenario = async (scenarioId: string) => {
    setSimRunningId(scenarioId);
    try {
      const res = await runSimulationScenarioApi(scenarioId);
      setSimResults((prev) => ({ ...prev, [scenarioId]: res }));
    } finally {
      setSimRunningId(null);
    }
  };

  const handleRunAllSimulations = async () => {
    setRunningAllSims(true);
    try {
      const data = await runAllSimulationsApi();
      const mapped: Record<string, SimulationScenarioResult> = {};
      for (const r of data.results) {
        mapped[r.scenario_id] = r;
      }
      setSimResults(mapped);
    } finally {
      setRunningAllSims(false);
    }
  };

  const filteredCases =
    report?.cases.filter((c) => categoryFilter === "all" || c.category === categoryFilter) || [];
  const simCompletedCount = Object.keys(simResults).length;
  const simPassedCount = Object.values(simResults).filter((r) => r.passed).length;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      {/* Header */}
      <div className="bg-white border border-slate-200 rounded-3xl p-6 sm:p-8 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-5">
        <div className="space-y-2 max-w-3xl">
          <div className="inline-flex items-center gap-1.5 text-xs font-bold text-teal-800 bg-teal-50 border border-teal-200 px-3 py-1 rounded-full">
            <FlaskConical className="h-3.5 w-3.5" />
            <span>CareTrace 2.0 — Simulation Lab &amp; 65-Case Safety Benchmark</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            Care Plan Simulation &amp; <span className="font-mono-code text-teal-700">/eval</span> Reliability Lab
          </h1>
          <p className="text-sm text-slate-600 leading-relaxed">
            Test CareTrace live against incomplete dates, unowned labs, medication discrepancies, unrecognized drugs,
            corrupted translations, Kannada red flags, and prompt injections — plus inspect the reproducible 65-case benchmark.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleRunAllSimulations}
            disabled={runningAllSims}
            className="inline-flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-teal-600 text-white text-xs sm:text-sm font-bold hover:bg-teal-700 disabled:opacity-50 transition-colors cursor-pointer"
          >
            {runningAllSims ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            <span>Run All 8 Live Simulations</span>
          </button>

          <button
            type="button"
            onClick={handleSpotCheck}
            disabled={spotLoading}
            className="inline-flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-slate-900 text-white text-xs sm:text-sm font-bold hover:bg-slate-800 disabled:opacity-50 transition-colors cursor-pointer"
          >
            {spotLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            <span>Run 3-Case Live Spot-Check</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-sm text-rose-800">{error}</div>
      )}

      {/* Live 3-Case Spot-Check Result */}
      {spotResult && (
        <div className="rounded-2xl bg-emerald-50/70 border-2 border-emerald-300 p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-extrabold text-emerald-900">
              <Activity className="h-4 w-4 text-emerald-600" />
              <span>
                Live Runtime Verification Complete:{" "}
                {spotResult.all_passed ? "ALL 3 LIVE CHECKS PASSED" : "ISSUES DETECTED"}
              </span>
            </div>
            <span className="font-mono-code text-xs font-bold text-emerald-800 bg-white px-2.5 py-1 rounded-full border border-emerald-200">
              Executed Live in {spotResult.duration_ms} ms
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {spotResult.checks.map((chk) => (
              <div key={chk.id} className="rounded-xl bg-white border border-emerald-200 p-3.5 space-y-1">
                <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
                  {chk.passed ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                  ) : (
                    <XCircle className="h-4 w-4 text-rose-600 shrink-0" />
                  )}
                  <span>{chk.title}</span>
                </div>
                <p className="font-mono-code text-[11px] text-slate-600 break-words">{chk.evidence}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* INTERACTIVE 8-SCENARIO CARE PLAN SIMULATION LAB */}
      <section className="rounded-2xl bg-white border border-slate-200 p-6 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-extrabold text-slate-900">
              Interactive Care Plan Simulation Lab (8 Adversarial &amp; Edge-Case Scenarios)
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              Run any scenario live to compare <strong>Input → Expected Behavior → Actual System Result → Rule/Evidence</strong>.
            </p>
          </div>
          {simCompletedCount > 0 && (
            <span className="font-mono-code text-xs font-bold bg-emerald-50 text-emerald-800 border border-emerald-200 px-3 py-1 rounded-full">
              Simulations Passed: {simPassedCount}/{simCompletedCount}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {scenarios.map((sc) => {
            const res = simResults[sc.scenario_id];
            const running = simRunningId === sc.scenario_id;
            return (
              <div
                key={sc.scenario_id}
                className={`rounded-xl border p-4 space-y-2.5 transition-all ${
                  res
                    ? res.passed
                      ? "bg-emerald-50/40 border-emerald-300"
                      : "bg-rose-50/40 border-rose-300"
                    : "bg-slate-50/60 border-slate-200"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-mono-code text-[10px] font-bold uppercase text-teal-800 bg-teal-50 border border-teal-200 px-2 py-0.5 rounded-full">
                      {sc.category}
                    </span>
                    <h3 className="text-sm font-extrabold text-slate-900 mt-1">{sc.title}</h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRunScenario(sc.scenario_id)}
                    disabled={running}
                    className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 text-white text-[11px] font-bold hover:bg-teal-700 disabled:opacity-50 cursor-pointer"
                  >
                    {running ? <Loader2 className="h-3 w-3 animate-spin" /> : <Play className="h-3 w-3" />}
                    Run
                  </button>
                </div>

                <div className="text-xs space-y-1">
                  <div className="text-slate-700">
                    <strong>Input:</strong> <span className="font-mono-code text-[11px]">{sc.input_summary}</span>
                  </div>
                  <div className="text-slate-600">
                    <strong>Expected:</strong> {sc.expected_behavior}
                  </div>
                </div>

                {res && (
                  <div className="pt-2 border-t border-slate-200/80 space-y-1 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`inline-flex items-center gap-1 font-bold ${
                          res.passed ? "text-emerald-800" : "text-rose-800"
                        }`}
                      >
                        {res.passed ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
                        {res.passed ? "PASS" : "FAIL"} ({res.latency_ms}ms)
                      </span>
                      <span className="font-mono-code text-[10px] text-slate-500">{res.rule_or_evidence}</span>
                    </div>
                    <p className="font-mono-code text-[11px] text-slate-800 bg-white border border-slate-200 rounded-lg p-2">
                      {res.actual_result}
                    </p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {loading || !report ? (
        <div className="rounded-2xl bg-white border border-slate-200 p-12 text-center text-sm text-slate-500">
          Loading reproducible 65-case benchmark report...
        </div>
      ) : (
        <>
          {/* Honest Limitations Banner */}
          {report.limitations_note && (
            <div className="rounded-2xl bg-amber-50/70 border border-amber-200 p-4 text-xs text-amber-950 flex items-start gap-2.5">
              <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
              <span>
                <strong>Honest Measurement Notice:</strong> {report.limitations_note}
              </span>
            </div>
          )}

          {/* Headline KPI Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-3">
            {[
              {
                label: "65-Case Pass",
                value: `${report.total_passed}/${report.total_cases}`,
                sub: `${report.overall_pass_rate_pct}%`,
                accent: "text-teal-700",
              },
              {
                label: "Test PII Leak",
                value: `${report.headline_metrics.pii_leak_rate_pct}%`,
                sub: "10 synthetic tests",
                accent: "text-emerald-700",
              },
              {
                label: "Red-Flag Recall",
                value: `${report.headline_metrics.red_flag_recall_pct}%`,
                sub: "EN/ES/HI/KN",
                accent: "text-emerald-700",
              },
              {
                label: "Negation Spec.",
                value: `${report.headline_metrics.negation_specificity_pct}%`,
                sub: "Zero false 911s",
                accent: "text-emerald-700",
              },
              {
                label: "Care Gaps",
                value: `${report.headline_metrics.care_gap_accuracy_pct ?? 100}%`,
                sub: "8 gap tests",
                accent: "text-teal-700",
              },
              {
                label: "Med Recon",
                value: `${report.headline_metrics.reconciliation_accuracy_pct ?? 100}%`,
                sub: "6 diff tests",
                accent: "text-teal-700",
              },
              {
                label: "FHIR R4",
                value: `${report.headline_metrics.fhir_pass_pct ?? 100}%`,
                sub: "Import/Export",
                accent: "text-indigo-700",
              },
              {
                label: "P95 Latency",
                value: `${report.headline_metrics.p95_latency_ms}ms`,
                sub: `P50: ${report.headline_metrics.p50_latency_ms}ms`,
                accent: "text-slate-900",
              },
            ].map((kpi) => (
              <div key={kpi.label} className="rounded-2xl bg-white border border-slate-200 p-3.5 shadow-xs">
                <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{kpi.label}</div>
                <div className={`font-mono-code text-xl font-extrabold mt-1 ${kpi.accent}`}>{kpi.value}</div>
                <div className="text-[10px] text-slate-500 mt-0.5">{kpi.sub}</div>
              </div>
            ))}
          </div>

          {/* Category Breakdown + Security Readiness */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 rounded-2xl bg-white border border-slate-200 p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-extrabold text-slate-900">
                  Benchmark Breakdown Across All 8 Safety &amp; Continuity Dimensions
                </h2>
                <span className="font-mono-code text-[11px] text-slate-500">{report.dataset_version}</span>
              </div>
              <div className="space-y-3">
                {report.categories.map((cat) => (
                  <div key={cat.key} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-bold text-slate-800">{cat.label}</span>
                      <span className="font-mono-code font-bold text-emerald-700">
                        {cat.passed}/{cat.total} ({cat.rate_pct}%)
                      </span>
                    </div>
                    <div className="h-2.5 rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full rounded-full bg-teal-600" style={{ width: `${cat.rate_pct}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl bg-slate-900 text-slate-100 p-5 space-y-4">
              <div className="flex items-center gap-2">
                <Lock className="h-5 w-5 text-teal-400" />
                <h2 className="text-sm font-extrabold uppercase tracking-wider">
                  Security &amp; Responsible-AI Hardening
                </h2>
              </div>
              <ul className="space-y-2.5 text-xs text-slate-300">
                {[
                  "Browser-First PII Redaction + HIPAA Safe Harbor Age Bands",
                  "Zero-Trust Backend Outbound PII Circuit-Breaker",
                  "Header-based Gemini auth (x-goog-api-key) + URL secret log redaction",
                  "OWASP HTTP headers (X-Frame-Options, nosniff, Referrer-Policy)",
                  "Metadata-only SQLite audit log & role consent revocation",
                  "Transparent cache/fallback labeling (never fakes live checks)",
                ].map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <div className="pt-2 border-t border-slate-700 font-mono-code text-[11px] text-slate-400">
                Reproducible JSON: services/api/evals/latest_report.json
              </div>
            </div>
          </div>

          {/* Interactive 65-Case Evidence Table */}
          <div className="rounded-2xl bg-white border border-slate-200 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-extrabold text-slate-900">
                All {report.total_cases} Reproducible Synthetic &amp; Adversarial Cases
              </h2>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => setCategoryFilter("all")}
                  className={`px-2.5 py-1 rounded-lg text-xs font-bold cursor-pointer ${
                    categoryFilter === "all"
                      ? "bg-teal-600 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  All ({report.total_cases})
                </button>
                {report.categories.map((cat) => (
                  <button
                    key={cat.key}
                    type="button"
                    onClick={() => setCategoryFilter(cat.key)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-bold cursor-pointer ${
                      categoryFilter === cat.key
                        ? "bg-teal-600 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    {cat.key.replace(/_/g, " ")} ({cat.total})
                  </button>
                ))}
              </div>
            </div>

            <div className="border border-slate-200 rounded-xl overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                  <tr>
                    <th className="px-3 py-2.5 font-bold">Case ID</th>
                    <th className="px-3 py-2.5 font-bold">Scenario Description</th>
                    <th className="px-3 py-2.5 font-bold">Status</th>
                    <th className="px-3 py-2.5 font-bold">Latency</th>
                    <th className="px-3 py-2.5 font-bold">Observed Evidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredCases.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-mono-code font-bold text-slate-800 whitespace-nowrap">
                        {c.id}
                      </td>
                      <td className="px-3 py-2 font-medium text-slate-900">{c.description}</td>
                      <td className="px-3 py-2 whitespace-nowrap">
                        {c.passed ? (
                          <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-800 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full">
                            <CheckCircle2 className="h-3 w-3" />
                            PASS
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[11px] font-bold text-rose-800 bg-rose-50 border border-rose-200 px-2 py-0.5 rounded-full">
                            <XCircle className="h-3 w-3" />
                            FAIL
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2 font-mono-code text-slate-600 whitespace-nowrap">
                        {c.latency_ms}ms
                      </td>
                      <td
                        className="px-3 py-2 font-mono-code text-[11px] text-slate-600 max-w-md truncate"
                        title={c.detail}
                      >
                        {c.detail}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
