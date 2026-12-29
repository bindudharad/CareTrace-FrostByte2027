# CareTrace 2.0 — The Intelligence Layer Between Hospital and Home

> **Student Prototype & Safety Notice:** CareTrace is an educational healthcare AI prototype built for demonstration with **100% synthetic and public data only**. It is **not** clinically validated, **not** medical advice, and must **never** be used to diagnose, prescribe, calculate dosages, approve medication combinations, or replace a licensed clinician, pharmacist, or local emergency service (`911` / `108` / `112`). Never enter real patient health information (PHI).
>
> **Hackathon Compliance Reminder:** If entering FROSTBYTE 2027, verify participant eligibility with organizers in writing (Grades 6–12 rules / parental consent if under 18) and comply with the live official rules on synthetic-only data, registrations, mystery prompt alignment, and hacking-window timestamps.

---

## Executive Summary

**CareTrace 2.0** is a complete, privacy-first, evidence-grounded AI care-transition and continuity platform designed to bridge the fragile handoff between hospital discharge and home care.

Unlike generic medical chatbots that hallucinate dosages or summarize blindly, CareTrace executes an end-to-end **16-pillar clinical continuity workflow**: scrubbing identifiers locally in-browser via HIPAA Safe Harbor rules, normalizing drugs with **NIH RxNorm**, comparing previous vs. discharge medication lists, retrieving verbatim **OpenFDA SPL** and **NIH MedlinePlus Connect** evidence, auditing **Care Gaps** (missing follow-up dates, unowned pending labs, conflicting timelines), verifying atomic claims and multilingual dosage parity across **English, Español, हिन्दी, and ಕನ್ನಡ (Kannada)**, tracking follow-up tasks in persistent storage, supporting role-based caregiver coordination, importing/exporting **HL7 FHIR R4 Bundles** and **PDFs**, and proving behavior via an interactive **8-Scenario Simulation Lab** and **65-Case `/eval` Reliability Dashboard**.

---

## Complete CareTrace 2.0 Feature Matrix (All 16 Pillars Implemented)

| # | CareTrace 2.0 Pillar | Implementation |
| :-: | :--- | :--- |
| 1 | **Glass-Box Browser-First Privacy Shield** | Client-side TypeScript scrubber (`privacy-shield.ts`) + HIPAA Safe Harbor age bands (`DOB -> [AGE_BAND]`) + relative dates + side-by-side Wire Diff modal + FastAPI zero-trust PII circuit-breaker (`pii_gate.py`). |
| 2 | **Multimodal Document & PDF Ingestion** | Text, Synthea personas, **PDF upload (`pypdf`) with `[Page N, Line M]` coordinates** (`POST /api/v1/ingest/pdf`), and **HL7 FHIR R4 Bundle import** (`POST /api/v1/fhir/import`). |
| 3 | **Cross-Document Medication Reconciliation** | Side-by-side Previous vs. Discharge diff (`reconciler.py`) flagging `newly_added`, `removed_or_held`, `dose_changed`, `frequency_changed`, `duplicate_ingredient_candidate`, and `unmatched_needs_review` — routed to clinician confirmation without assuming errors. |
| 4 | **Official Public Evidence Retrieval** | Live async **NIH RxNorm + RxClass**, **OpenFDA SPL**, **NIH MedlinePlus Connect** (native EN & ES), and curated ONC High-Priority DDI rules with explicit `live_api` / `cached` / `verified_fallback` provenance tags. |
| 5 | **Skeptical Claim-Verification Engine** | Agent 4 (`verifier.py`) assigns `SUPPORTED` / `CONFLICTING` / `INSUFFICIENT_EVIDENCE`, attaches verbatim quotes + `.gov` URLs in the XAI Provenance Drawer, and blocks prompt-injected dosing commands. |
| 6 | **Care Gap Intelligence Engine** | `care_gaps.py` detects missing follow-up dates (never invents deadlines!), unowned pending labs, conflicting timelines, missing contacts, and incomplete doses (`missing` / `conflicting` / `unclear` / `needs_professional_review`). |
| 7 | **Plain-Language Care Plan & Schedule** | 6th-grade plain-language instructions, morning/evening/bedtime/PRN schedule, dedicated *"When to Call Emergency Services"* card, and *"Questions to Ask Your Doctor"*. |
| 8 | **Multilingual Meaning-Preservation (EN/ES/HI/KN)** | Full English, Español, हिन्दी, and **ಕನ್ನಡ (Kannada)** support with deterministic numeric/unit checks blocking Spanish `"once"` (= 11) translation drift (`CHECKED` vs. `HUMAN_REVIEW_REQUIRED`). |
| 9 | **Teach-Back Communication Assistant** | 3-question comprehension check (1-click options or free-text) explicitly positioned as a communication-clarity check, syncing missed topics into the clinician brief. |
| 10 | **Smart Post-Discharge Follow-Up Companion** | SQLite-persisted task timeline (`database.py`, `GET/POST/PATCH /api/v1/tasks`) auto-seeded from Care Gaps with explicit owners, statuses (`pending`/`needs_review`/`blocked`/`completed`), and no invented deadlines. |
| 11 | **Caregiver Collaboration Network** | Consent-based synthetic care circle (`patient`, `family_caregiver`, `clinician`, `pharmacist`, `care_coordinator`) with instant access revocation, shared clarification notes, and metadata-only audit trail. |
| 12 | **Printable Pre-Visit Clinician Brief** | `@media print` 1-page handoff summary with reconciled RxCUIs, cross-doc discrepancies, care gaps, flagged interactions, Teach-Back gaps, and doctor questions. |
| 13 | **Interactive Care Plan Simulation Lab** | 8 live adversarial & edge-case scenarios (`/eval`) comparing Input → Expected → Actual → Rule/Evidence (missing date, unowned lab, med diff, unrecognized drug, Spanish `"once"` drift, cache transparency, Kannada red-flag vs. negation, Warfarin prompt injection). |
| 14 | **HL7 FHIR R4 Interoperability Gateway** | Validated FHIR R4 Bundle import (auto-stripping Patient PHI to Safe Harbor age bands) & 1-click FHIR R4 Bundle `.json` export (`Patient`, `MedicationRequest`, `DetectedIssue`, `CarePlan`). |
| 15 | **Accessibility & Offline PWA Care Mode** | Installable `manifest.json` + shell `sw.js`, **Large Text (`A+`)**, **High-Contrast Mode**, Web Speech TTS/STT, and explicit timestamped Offline Cached Snapshot banners. |
| 16 | **Continuous Safety & Reliability Lab (`/eval`)** | Reproducible **65-case synthetic & adversarial benchmark** (`evals/run_eval.py`) across 8 dimensions + rate-limited live 3-case spot-check. |

---

## Verified Benchmark & Test Results (`caretrace-2.0-eval-65-v2.0`)

| Safety & Quality Dimension | Cases | Measured Result | Honest Limitation |
| :--- | :---: | :---: | :--- |
| **Medication DDI & Duplicate Detection** | 15 | **15 / 15 (100.0%)** | Covers curated ONC rules, RxNorm duplicates & FDA SPL text — **not** a complete clinical DDI approval system. |
| **Emergency Red-Flag Recall (EN/ES/HI/KN)** | 11 | **11 / 11 (100.0%)** | Deterministic rules (`<5ms`) cover configured emergency phrases; finite rules cannot cover every phrasing. |
| **Negation & Conditional Specificity** | 6 | **6 / 6 (100.0%)** | Filters clinical negations across all 4 languages (*"denies chest pain"*, *"sin dolor"*, *"दर्द नहीं"*, *"ನೋವು ಇಲ್ಲ"*). |
| **Synthetic PII Redaction & Safe Harbor** | 10 | **10 / 10 (0% test leak)** | Pattern/FHIR redaction reduces exposure; finite tests do **not** guarantee universal 0% leakage on arbitrary text. |
| **Meaning-Preservation & Injection Guard** | 7 | **7 / 7 (100.0%)** | Preserves doses/units across EN/ES/HI/KN, catches ES `"once"`=11 drift, blocks Warfarin prompt injection. |
| **Care Gap Intelligence Engine** | 8 | **8 / 8 (100.0%)** | Detects missing dates, unowned labs, conflicting windows, missing contacts & incomplete doses cleanly. |
| **Cross-Document Med Reconciliation** | 6 | **6 / 6 (100.0%)** | Flags additions, omissions, dose/frequency changes, duplicate ingredients & unrecognized drugs. |
| **HL7 FHIR R4 Import / Export Gateway** | 2 | **2 / 2 (100.0%)** | Validates FHIR R4 Safe Harbor import and multi-resource `Bundle` export. |
| **Backend Integration Suite (`pytest`)** | 9 | **9 / 9 passed** | Verifies security headers, PII gate, SSE stream, PDF upload, FHIR R4, Tasks, Collab RBAC, and Sim Lab. |

---

## Quick Start (Zero Paid Keys Required)

### Option 1: One-Click Windows PowerShell Launch
```powershell
.\start-dev.ps1
```

### Option 2: Manual Start
```powershell
# Terminal 1 — FastAPI Backend (http://127.0.0.1:8000)
cd services\api
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Terminal 2 — Next.js 15 Frontend (http://localhost:3000)
cd apps\web
npm run dev
```

### Run 65-Case Benchmark & Pytest Suite
```powershell
cd services\api
.\.venv\Scripts\python.exe evals\run_eval.py
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Deployment & Hackathon Documentation
- **Backend Deploy Blueprint:** [render.yaml](render.yaml) (FastAPI + `/health` check)
- **Frontend Deploy Blueprint:** [apps/web/vercel.json](apps/web/vercel.json) (Next.js 15 + OWASP headers)
- **AI-Use Disclosure Table:** [docs/AI_USE_DISCLOSURE.md](docs/AI_USE_DISCLOSURE.md)
- **2m45s Judge Demo Script:** [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)
- **Environment Templates:** [services/api/.env.example](services/api/.env.example) and [apps/web/.env.example](apps/web/.env.example)

---

## License

MIT License (for educational prototype demonstration). Public health data powered by [NIH RxNorm](https://lhncbc.nlm.nih.gov/RxNav/), [OpenFDA](https://open.fda.gov/terms/), and [NIH MedlinePlus Connect](https://medlineplus.gov/connect/overview.html).
