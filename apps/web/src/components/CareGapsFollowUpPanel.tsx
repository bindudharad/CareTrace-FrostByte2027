"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  Loader2,
  Plus,
  SearchCheck,
  UserCheck,
} from "lucide-react";
import { createFollowUpTask, fetchTasks, updateFollowUpTask } from "@/lib/api";
import type { CareGapItem, FollowUpTask } from "@/lib/types";

interface CareGapsFollowUpPanelProps {
  caseId: string;
  careGaps: CareGapItem[];
}

const GAP_STATE_STYLES: Record<CareGapItem["display_state"], string> = {
  missing: "bg-rose-100 text-rose-800 border-rose-300",
  conflicting: "bg-amber-100 text-amber-900 border-amber-300",
  unclear: "bg-purple-100 text-purple-900 border-purple-300",
  needs_professional_review: "bg-indigo-100 text-indigo-900 border-indigo-300",
  pending: "bg-slate-100 text-slate-800 border-slate-300",
  completed: "bg-emerald-100 text-emerald-800 border-emerald-300",
};

export function CareGapsFollowUpPanel({ caseId, careGaps }: CareGapsFollowUpPanelProps) {
  const [tasks, setTasks] = useState<FollowUpTask[]>([]);
  const [loadingTasks, setLoadingTasks] = useState(true);
  const [newTitle, setNewTitle] = useState("");
  const [newOwner, setNewOwner] = useState("");
  const [newDue, setNewDue] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    setLoadingTasks(true);
    fetchTasks(caseId)
      .then((list) => {
        if (active) {
          setTasks(list);
          setLoadingTasks(false);
        }
      })
      .catch(() => {
        if (active) setLoadingTasks(false);
      });
    return () => {
      active = false;
    };
  }, [caseId, careGaps.length]);

  const handleStatusChange = async (taskId: string, status: FollowUpTask["status"]) => {
    const updated = await updateFollowUpTask(taskId, { status });
    setTasks((prev) => prev.map((t) => (t.task_id === taskId ? updated : t)));
  };

  const handleAddTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setSaving(true);
    try {
      const created = await createFollowUpTask({
        case_id: caseId,
        title: newTitle.trim(),
        description: "Added manually by caregiver for follow-up continuity.",
        source_reference: "Caregiver Follow-Up Entry",
        owner_if_known: newOwner.trim() || "Unassigned — confirm with care team",
        due_date_if_explicit: newDue.trim() || null,
      });
      setTasks((prev) => [created, ...prev]);
      setNewTitle("");
      setNewOwner("");
      setNewDue("");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Section 1: Care Gap Intelligence Report */}
      <div className="rounded-2xl bg-white border border-slate-200 p-6 shadow-xs space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-base sm:text-lg font-extrabold text-slate-900 flex items-center gap-2">
              <SearchCheck className="h-5 w-5 text-teal-600" />
              Care Gap Intelligence Report ({careGaps.length} Unresolved Item(s) Detected)
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              Document-completeness audit exposing missing follow-up dates, unowned pending labs, and medication
              discrepancies. <strong>Not a clinical risk score</strong> — missing dates are never invented.
            </p>
          </div>
        </div>

        {careGaps.length === 0 ? (
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-xs font-semibold text-emerald-900 flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            No missing dates, unowned pending labs, or document discrepancies were flagged in the supplied text.
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            {careGaps.map((gap) => (
              <div
                key={gap.gap_id}
                className="rounded-xl border border-slate-200 bg-slate-50/60 p-4 space-y-2.5 flex flex-col justify-between"
              >
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span
                      className={`font-mono-code text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full border ${
                        GAP_STATE_STYLES[gap.display_state] || GAP_STATE_STYLES.pending
                      }`}
                    >
                      {gap.display_state.replace(/_/g, " ")}
                    </span>
                    <span className="font-mono-code text-[11px] text-slate-500">
                      {gap.evidence_location}
                    </span>
                  </div>
                  <h3 className="text-sm font-extrabold text-slate-900 flex items-start gap-1.5">
                    <AlertCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
                    <span>{gap.requirement}</span>
                  </h3>
                  <p className="text-xs text-slate-700 leading-relaxed">{gap.description}</p>
                </div>

                <div className="pt-2 border-t border-slate-200/80 space-y-1 text-xs">
                  <div className="text-teal-900 font-semibold">
                    Next Step: <span className="font-normal text-slate-800">{gap.recommended_next_step}</span>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500 font-mono-code">
                    <span>Owner: {gap.owner_if_known || "Unknown — Unassigned"}</span>
                    <span>Due: {gap.due_date_if_explicit || "No date supplied"}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Section 2: Smart Post-Discharge Follow-Up Companion (Persistent Task Tracker) */}
      <div className="rounded-2xl bg-white border border-slate-200 p-6 shadow-xs space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base sm:text-lg font-extrabold text-slate-900 flex items-center gap-2">
              <ClipboardList className="h-5 w-5 text-teal-600" />
              Smart Post-Discharge Follow-Up Companion (Persisted in SQLite)
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              Track ownership and completion of every follow-up requirement without losing details between appointments.
            </p>
          </div>
          <span className="font-mono-code text-xs font-bold text-teal-800 bg-teal-50 border border-teal-200 px-3 py-1 rounded-full">
            {tasks.filter((t) => t.status === "completed").length}/{tasks.length} Completed
          </span>
        </div>

        {/* Add Custom Follow-Up Task Form */}
        <form onSubmit={handleAddTask} className="grid grid-cols-1 md:grid-cols-12 gap-2.5 bg-slate-50 border border-slate-200 rounded-xl p-3.5">
          <input
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Add follow-up task (e.g., Call cardiology clinic to confirm appointment date)"
            className="md:col-span-6 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
          <input
            type="text"
            value={newOwner}
            onChange={(e) => setNewOwner(e.target.value)}
            placeholder="Owner (e.g., Family Caregiver)"
            className="md:col-span-3 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
          <input
            type="text"
            value={newDue}
            onChange={(e) => setNewDue(e.target.value)}
            placeholder="Explicit date (optional)"
            className="md:col-span-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
          <button
            type="submit"
            disabled={saving || !newTitle.trim()}
            className="md:col-span-1 inline-flex items-center justify-center gap-1 rounded-lg bg-teal-600 text-white text-xs font-bold px-3 py-2 hover:bg-teal-700 disabled:opacity-50 cursor-pointer"
          >
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-4 w-4" />}
            <span>Add</span>
          </button>
        </form>

        {loadingTasks ? (
          <div className="py-6 text-center text-xs text-slate-500">Loading follow-up timeline...</div>
        ) : (
          <div className="space-y-2.5">
            {tasks.map((task) => (
              <div
                key={task.task_id}
                className={`rounded-xl border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                  task.status === "completed"
                    ? "bg-emerald-50/40 border-emerald-200"
                    : task.status === "blocked"
                      ? "bg-rose-50/40 border-rose-200"
                      : "bg-white border-slate-200"
                }`}
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`text-sm font-bold ${
                        task.status === "completed" ? "line-through text-slate-500" : "text-slate-900"
                      }`}
                    >
                      {task.title}
                    </span>
                    <span className="font-mono-code text-[10px] bg-slate-100 border border-slate-200 px-2 py-0.5 rounded text-slate-600">
                      {task.source_reference}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">{task.description}</p>
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500">
                    <span className="inline-flex items-center gap-1">
                      <UserCheck className="h-3.5 w-3.5 text-teal-600" />
                      {task.owner_if_known}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <CalendarClock className="h-3.5 w-3.5 text-slate-400" />
                      {task.due_date_if_explicit || "No explicit date — confirm with clinic"}
                    </span>
                  </div>
                </div>

                <div className="shrink-0">
                  <select
                    value={task.status}
                    onChange={(e) => handleStatusChange(task.task_id, e.target.value as FollowUpTask["status"])}
                    aria-label={`Status for ${task.title}`}
                    className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-slate-800 focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    <option value="pending">Pending</option>
                    <option value="needs_review">Needs Review</option>
                    <option value="blocked">Blocked</option>
                    <option value="completed">Completed</option>
                  </select>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
