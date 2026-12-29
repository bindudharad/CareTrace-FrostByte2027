"use client";

import { useEffect, useState } from "react";
import {
  History,
  Loader2,
  MessageSquarePlus,
  ShieldCheck,
  ShieldOff,
  UserPlus,
  Users,
} from "lucide-react";
import {
  addCollaborationMember,
  fetchCollaboration,
  postCollaborationComment,
  toggleMemberConsent,
} from "@/lib/api";
import type { CollaborationMember, CollaborationState } from "@/lib/types";

interface CareTeamPanelProps {
  caseId: string;
}

export function CareTeamPanel({ caseId }: CareTeamPanelProps) {
  const [state, setState] = useState<CollaborationState | null>(null);
  const [loading, setLoading] = useState(true);

  const [inviteName, setInviteName] = useState("");
  const [inviteRole, setInviteRole] = useState<CollaborationMember["role"]>("family_caregiver");
  const [commentText, setCommentText] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadState = async () => {
    const data = await fetchCollaboration(caseId);
    setState(data);
    setLoading(false);
  };

  useEffect(() => {
    setLoading(true);
    loadState().catch(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseId]);

  const handleToggleConsent = async (memberId: string) => {
    await toggleMemberConsent(memberId);
    await loadState();
  };

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteName.trim()) return;
    setSubmitting(true);
    try {
      await addCollaborationMember({
        case_id: caseId,
        display_name: inviteName.trim(),
        role: inviteRole,
        can_edit_tasks: inviteRole !== "pharmacist",
      });
      setInviteName("");
      await loadState();
    } finally {
      setSubmitting(false);
    }
  };

  const handlePostComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!commentText.trim()) return;
    setSubmitting(true);
    try {
      await postCollaborationComment({
        case_id: caseId,
        author_name: "Primary Family Caregiver (Synthetic)",
        author_role: "family_caregiver",
        message: commentText.trim(),
      });
      setCommentText("");
      await loadState();
    } finally {
      setSubmitting(false);
    }
  };

  if (loading || !state) {
    return (
      <div className="rounded-2xl bg-white border border-slate-200 p-8 text-center text-xs text-slate-500">
        Loading synthetic care-circle permissions and metadata-only audit log...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-teal-50/70 border border-teal-200 p-4 text-xs text-teal-950 flex items-center gap-2.5">
        <Users className="h-5 w-5 text-teal-700 shrink-0" />
        <span>
          <strong>Caregiver Collaboration Network (Synthetic Workflow Demo):</strong> Consent-based, role-scoped
          coordination with instant access revocation and a metadata-only audit history (never logs raw PHI).
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Role-Based Access & Consent Revocation */}
        <div className="rounded-2xl bg-white border border-slate-200 p-5 space-y-4">
          <h2 className="text-base font-extrabold text-slate-900">
            Role-Based Care Circle &amp; Consent Controls
          </h2>

          <div className="space-y-2.5">
            {state.members.map((m) => (
              <div
                key={m.member_id}
                className={`rounded-xl border p-3.5 flex items-center justify-between gap-3 ${
                  m.consent_status === "revoked"
                    ? "bg-slate-50 border-slate-200 opacity-70"
                    : "bg-white border-slate-200"
                }`}
              >
                <div>
                  <div className="text-sm font-bold text-slate-900">{m.display_name}</div>
                  <div className="flex flex-wrap items-center gap-2 mt-0.5 text-[11px]">
                    <span className="font-mono-code font-semibold bg-slate-100 text-slate-700 px-2 py-0.5 rounded border border-slate-200">
                      {m.role.replace(/_/g, " ")}
                    </span>
                    <span className="text-slate-500">
                      {m.can_edit_tasks ? "Tasks: Read & Update" : "Tasks: Read-Only Review"}
                    </span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handleToggleConsent(m.member_id)}
                  className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-bold border transition-colors cursor-pointer ${
                    m.consent_status === "active"
                      ? "bg-emerald-50 text-emerald-800 border-emerald-200 hover:bg-rose-50 hover:text-rose-800 hover:border-rose-200"
                      : "bg-rose-50 text-rose-800 border-rose-200 hover:bg-emerald-50 hover:text-emerald-800"
                  }`}
                >
                  {m.consent_status === "active" ? (
                    <>
                      <ShieldCheck className="h-3.5 w-3.5" />
                      Active (Revoke)
                    </>
                  ) : (
                    <>
                      <ShieldOff className="h-3.5 w-3.5" />
                      Revoked (Restore)
                    </>
                  )}
                </button>
              </div>
            ))}
          </div>

          {/* Add Synthetic Collaborator */}
          <form onSubmit={handleInvite} className="pt-3 border-t border-slate-200 flex flex-wrap gap-2">
            <input
              type="text"
              value={inviteName}
              onChange={(e) => setInviteName(e.target.value)}
              placeholder="Add synthetic member (e.g., Aunt Maya - Demo)"
              className="flex-1 min-w-[160px] rounded-lg border border-slate-300 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as CollaborationMember["role"])}
              className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-2 text-xs font-semibold"
            >
              <option value="family_caregiver">Family Caregiver</option>
              <option value="pharmacist">Pharmacist</option>
              <option value="clinician">Clinician</option>
              <option value="care_coordinator">Care Coordinator</option>
            </select>
            <button
              type="submit"
              disabled={submitting || !inviteName.trim()}
              className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-slate-900 text-white text-xs font-bold hover:bg-teal-700 disabled:opacity-50 cursor-pointer"
            >
              <UserPlus className="h-3.5 w-3.5" />
              Grant Access
            </button>
          </form>
        </div>

        {/* Right: Shared Clarification Notes + Metadata-Only Audit Trail */}
        <div className="space-y-5">
          <div className="rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
            <h2 className="text-base font-extrabold text-slate-900">
              Shared Clarification Notes (Non-Clinical Coordination)
            </h2>
            <form onSubmit={handlePostComment} className="flex gap-2">
              <input
                type="text"
                value={commentText}
                onChange={(e) => setCommentText(e.target.value)}
                placeholder="Post a coordination note (no real PHI)..."
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
              <button
                type="submit"
                disabled={submitting || !commentText.trim()}
                className="inline-flex items-center gap-1 px-3.5 py-2 rounded-lg bg-teal-600 text-white text-xs font-bold hover:bg-teal-700 disabled:opacity-50 cursor-pointer"
              >
                {submitting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <MessageSquarePlus className="h-3.5 w-3.5" />}
                Post
              </button>
            </form>

            <div className="space-y-2 max-h-48 overflow-y-auto">
              {state.comments.map((c) => (
                <div key={c.comment_id} className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{c.author_name}</span>
                    <span className="font-mono-code text-[10px] text-slate-500">
                      {new Date(c.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <p className="text-slate-700">{c.message}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Metadata-Only Audit Log */}
          <div className="rounded-2xl bg-slate-900 text-slate-100 p-5 space-y-3">
            <h3 className="text-xs font-extrabold uppercase tracking-wider flex items-center gap-1.5 text-teal-300">
              <History className="h-4 w-4" />
              Metadata-Only Audit Trail ({state.audit_events.length} Events)
            </h3>
            <div className="space-y-1.5 max-h-44 overflow-y-auto font-mono-code text-[11px]">
              {state.audit_events.map((ev) => (
                <div key={ev.event_id} className="border-b border-slate-800 pb-1.5">
                  <span className="text-emerald-400">[{ev.action}]</span>{" "}
                  <span className="text-slate-300">{ev.actor}:</span>{" "}
                  <span className="text-slate-400">{ev.metadata_summary}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
