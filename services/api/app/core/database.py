"""Lightweight SQLite Persistence Layer for CareTrace 2.0 Continuity, Collaboration & Audit Trails.

Stores ONLY de-identified / synthetic task & coordination metadata (never raw PHI).
Schema mirrors CareTrace 2.0 relational tables (follow_up_tasks, collaboration_members,
collaboration_comments, audit_events) for clean PostgreSQL/Supabase migration.
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from app.models.schemas import (
    AuditEventItem,
    CareGapItem,
    CollaborationComment,
    CollaborationCommentCreate,
    CollaborationMember,
    CollaborationMemberCreate,
    FollowUpTask,
    FollowUpTaskCreate,
    FollowUpTaskUpdate,
)

DB_PATH = Path(__file__).resolve().parent.parent.parent / "caretrace_local.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create CareTrace 2.0 continuity, collaboration, and audit tables if missing."""
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS follow_up_tasks (
                task_id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                source_reference TEXT NOT NULL,
                owner_if_known TEXT NOT NULL,
                due_date_if_explicit TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS collaboration_members (
                member_id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                display_name TEXT NOT NULL,
                role TEXT NOT NULL,
                consent_status TEXT NOT NULL DEFAULT 'active',
                can_edit_tasks INTEGER NOT NULL DEFAULT 1,
                added_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS collaboration_comments (
                comment_id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                author_name TEXT NOT NULL,
                author_role TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_events (
                event_id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                metadata_summary TEXT NOT NULL
            );
            """
        )


def log_audit_event(case_id: str, actor: str, action: str, metadata_summary: str) -> AuditEventItem:
    init_db()
    ev = AuditEventItem(
        event_id=f"aud_{uuid.uuid4().hex[:8]}",
        case_id=case_id,
        actor=actor,
        action=action,
        timestamp=datetime.now(timezone.utc).isoformat(),
        metadata_summary=metadata_summary[:300],
    )
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO audit_events (event_id, case_id, actor, action, timestamp, metadata_summary)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ev.event_id, ev.case_id, ev.actor, ev.action, ev.timestamp, ev.metadata_summary),
        )
    return ev


def list_audit_events(case_id: str, limit: int = 30) -> List[AuditEventItem]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_events WHERE case_id = ? ORDER BY timestamp DESC LIMIT ?",
            (case_id, limit),
        ).fetchall()
    return [AuditEventItem(**dict(r)) for r in rows]


def seed_tasks_from_care_gaps(case_id: str, care_gaps: List[CareGapItem]) -> List[FollowUpTask]:
    """Ensure every detected Care Gap has a corresponding tracked follow-up task (idempotent)."""
    init_db()
    now_iso = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        existing_titles = {
            r["title"]
            for r in conn.execute(
                "SELECT title FROM follow_up_tasks WHERE case_id = ?", (case_id,)
            ).fetchall()
        }
        inserted = 0
        for gap in care_gaps:
            if gap.requirement in existing_titles:
                continue
            status = "needs_review" if gap.display_state in ("conflicting", "needs_professional_review") else "pending"
            conn.execute(
                """
                INSERT INTO follow_up_tasks
                  (task_id, case_id, title, description, source_reference, owner_if_known, due_date_if_explicit, status, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', ?)
                """,
                (
                    f"tsk_{uuid.uuid4().hex[:8]}",
                    case_id,
                    gap.requirement,
                    gap.recommended_next_step,
                    gap.evidence_location,
                    gap.owner_if_known or "Unassigned — confirm with care team",
                    gap.due_date_if_explicit,
                    status,
                    now_iso,
                ),
            )
            inserted += 1

    if inserted > 0:
        log_audit_event(
            case_id,
            "CareGapEngine",
            "tasks_synced_from_gaps",
            f"Generated {inserted} traceable follow-up task(s) from detected care gaps (no invented deadlines).",
        )
    return list_tasks(case_id)


def list_tasks(case_id: str) -> List[FollowUpTask]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM follow_up_tasks WHERE case_id = ? ORDER BY updated_at DESC",
            (case_id,),
        ).fetchall()
    return [FollowUpTask(**dict(r)) for r in rows]


def create_task(payload: FollowUpTaskCreate) -> FollowUpTask:
    init_db()
    now_iso = datetime.now(timezone.utc).isoformat()
    task = FollowUpTask(
        task_id=f"tsk_{uuid.uuid4().hex[:8]}",
        case_id=payload.case_id,
        title=payload.title,
        description=payload.description,
        source_reference=payload.source_reference,
        owner_if_known=payload.owner_if_known,
        due_date_if_explicit=payload.due_date_if_explicit,
        status="pending",
        notes="",
        updated_at=now_iso,
    )
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO follow_up_tasks
              (task_id, case_id, title, description, source_reference, owner_if_known, due_date_if_explicit, status, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.task_id,
                task.case_id,
                task.title,
                task.description,
                task.source_reference,
                task.owner_if_known,
                task.due_date_if_explicit,
                task.status,
                task.notes,
                task.updated_at,
            ),
        )
    log_audit_event(payload.case_id, "Caregiver", "task_created", f"Added task '{task.title}'")
    return task


def update_task(task_id: str, patch: FollowUpTaskUpdate) -> Optional[FollowUpTask]:
    init_db()
    now_iso = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM follow_up_tasks WHERE task_id = ?", (task_id,)).fetchone()
        if not row:
            return None
        current = dict(row)
        if patch.status is not None:
            current["status"] = patch.status
        if patch.owner_if_known is not None:
            current["owner_if_known"] = patch.owner_if_known
        if patch.due_date_if_explicit is not None:
            current["due_date_if_explicit"] = patch.due_date_if_explicit
        if patch.notes is not None:
            current["notes"] = patch.notes
        current["updated_at"] = now_iso
        conn.execute(
            """
            UPDATE follow_up_tasks
            SET status = ?, owner_if_known = ?, due_date_if_explicit = ?, notes = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (
                current["status"],
                current["owner_if_known"],
                current["due_date_if_explicit"],
                current["notes"],
                current["updated_at"],
                task_id,
            ),
        )
    log_audit_event(
        current["case_id"],
        "CareTeamMember",
        "task_updated",
        f"Task '{current['title']}' -> status={current['status']}, owner={current['owner_if_known']}",
    )
    return FollowUpTask(**current)


def ensure_default_collaboration(case_id: str) -> None:
    """Seed synthetic demo collaboration roles for a case (synthetic accounts only)."""
    init_db()
    now_iso = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM collaboration_members WHERE case_id = ?", (case_id,)
        ).fetchone()[0]
        if count > 0:
            return
        defaults = [
            ("Synthetic Patient (Self)", "patient", 1),
            ("Primary Family Caregiver (Synthetic)", "family_caregiver", 1),
            ("Outpatient Pharmacist Reviewer (Demo)", "pharmacist", 0),
            ("Transition Care Coordinator (Demo)", "care_coordinator", 1),
        ]
        for name, role, can_edit in defaults:
            conn.execute(
                """
                INSERT INTO collaboration_members
                  (member_id, case_id, display_name, role, consent_status, can_edit_tasks, added_at)
                VALUES (?, ?, ?, ?, 'active', ?, ?)
                """,
                (f"mem_{uuid.uuid4().hex[:8]}", case_id, name, role, can_edit, now_iso),
            )
        conn.execute(
            """
            INSERT INTO collaboration_comments
              (comment_id, case_id, author_name, author_role, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                f"cmt_{uuid.uuid4().hex[:8]}",
                case_id,
                "Transition Care Coordinator (Demo)",
                "care_coordinator",
                "Synthetic workflow initialized: please confirm missing follow-up date and medication reconciliation changes with the outpatient clinic.",
                now_iso,
            ),
        )
    log_audit_event(case_id, "System", "collaboration_initialized", "Seeded synthetic role-based care circle.")


def list_members(case_id: str) -> List[CollaborationMember]:
    ensure_default_collaboration(case_id)
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM collaboration_members WHERE case_id = ? ORDER BY added_at ASC",
            (case_id,),
        ).fetchall()
    return [
        CollaborationMember(
            member_id=r["member_id"],
            case_id=r["case_id"],
            display_name=r["display_name"],
            role=r["role"],
            consent_status=r["consent_status"],
            can_edit_tasks=bool(r["can_edit_tasks"]),
            added_at=r["added_at"],
        )
        for r in rows
    ]


def add_member(payload: CollaborationMemberCreate) -> CollaborationMember:
    ensure_default_collaboration(payload.case_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    member = CollaborationMember(
        member_id=f"mem_{uuid.uuid4().hex[:8]}",
        case_id=payload.case_id,
        display_name=payload.display_name,
        role=payload.role,
        consent_status="active",
        can_edit_tasks=payload.can_edit_tasks,
        added_at=now_iso,
    )
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO collaboration_members
              (member_id, case_id, display_name, role, consent_status, can_edit_tasks, added_at)
            VALUES (?, ?, ?, ?, 'active', ?, ?)
            """,
            (
                member.member_id,
                member.case_id,
                member.display_name,
                member.role,
                1 if member.can_edit_tasks else 0,
                member.added_at,
            ),
        )
    log_audit_event(
        payload.case_id,
        "PatientConsent",
        "member_invited",
        f"Granted role '{member.role}' to synthetic member '{member.display_name}'",
    )
    return member


def toggle_member_consent(member_id: str) -> Optional[CollaborationMember]:
    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM collaboration_members WHERE member_id = ?", (member_id,)
        ).fetchone()
        if not row:
            return None
        next_status = "revoked" if row["consent_status"] == "active" else "active"
        conn.execute(
            "UPDATE collaboration_members SET consent_status = ? WHERE member_id = ?",
            (next_status, member_id),
        )
        updated = dict(row)
        updated["consent_status"] = next_status
    log_audit_event(
        updated["case_id"],
        "PatientConsent",
        f"access_{next_status}",
        f"Updated consent for '{updated['display_name']}' ({updated['role']}) -> {next_status}",
    )
    return CollaborationMember(
        member_id=updated["member_id"],
        case_id=updated["case_id"],
        display_name=updated["display_name"],
        role=updated["role"],
        consent_status=updated["consent_status"],
        can_edit_tasks=bool(updated["can_edit_tasks"]),
        added_at=updated["added_at"],
    )


def list_comments(case_id: str) -> List[CollaborationComment]:
    ensure_default_collaboration(case_id)
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM collaboration_comments WHERE case_id = ? ORDER BY created_at DESC",
            (case_id,),
        ).fetchall()
    return [CollaborationComment(**dict(r)) for r in rows]


def add_comment(payload: CollaborationCommentCreate) -> CollaborationComment:
    ensure_default_collaboration(payload.case_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    cmt = CollaborationComment(
        comment_id=f"cmt_{uuid.uuid4().hex[:8]}",
        case_id=payload.case_id,
        author_name=payload.author_name,
        author_role=payload.author_role,
        message=payload.message,
        created_at=now_iso,
    )
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO collaboration_comments
              (comment_id, case_id, author_name, author_role, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (cmt.comment_id, cmt.case_id, cmt.author_name, cmt.author_role, cmt.message, cmt.created_at),
        )
    log_audit_event(
        payload.case_id,
        payload.author_name,
        "clarification_comment_added",
        f"Posted clarification note as {payload.author_role} (metadata-only log).",
    )
    return cmt
