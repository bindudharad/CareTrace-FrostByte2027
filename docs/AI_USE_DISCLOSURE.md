# CareTrace 2.0 — AI-Use Disclosure Table (Devpost / Responsible-AI Ready)

| Component / Stage | Deterministic Code vs. AI Model | Model / Service Used | Verification & Safety Gate |
| :--- | :--- | :--- | :--- |
| **Browser-First PII Redaction & Safe Harbor** | 100% Deterministic | Client TypeScript (`privacy-shield.ts`) + FastAPI regex assertion (`pii_gate.py`) | Hard outbound circuit-breaker blocks LLM call if configured PII survives. |
| **Emergency Red-Flag & Negation Interceptor** | 100% Deterministic | Multilingual regex + clause-bounded negation window (`red_flags.py`, EN/ES/HI/KN) | Runs BEFORE any LLM (`<5ms`); never diagnoses; routes to local emergency services. |
| **Drug Normalization & Ingredient Lookup** | 100% Deterministic | Live NIH RxNorm & RxClass REST APIs + verified baseline map | Unrecognized drug names route to `unmatched_needs_review` (never guessed). |
| **3-Tier Medication Safety & Evidence Retrieval** | 100% Deterministic | Tier A (Duplicate Ingredient), Tier B (ONC High-Priority DDI Rules), Tier C (OpenFDA SPL + NIH MedlinePlus Connect) | Explicit `live_api` / `cached` / `verified_fallback` tagging; missing warnings never claimed as proof of safety. |
| **Cross-Document Med Reconciliation & Care Gaps** | 100% Deterministic | `reconciler.py` + `care_gaps.py` + SQLite task sync | Routes discrepancies to clinician/pharmacist confirmation; never invents missing dates. |
| **Plain-Language Care Plan Polishing (Agent 3)** | Bounded Optional LLM + Deterministic Grounded Fallback | `LLMRouter`: Google Gemini API (via `x-goog-api-key`) → Groq / OpenRouter failover → Deterministic Grounded Engine | Must preserve canonical doses, units, and uncertainty states; checked by Agent 4. |
| **Claim Verification & Meaning-Preservation (Agent 4)** | 100% Deterministic | `verifier.py` (`SUPPORTED`/`CONFLICTING`/`INSUFFICIENT_EVIDENCE`, Dosage Parity, Spanish `"once"`=11 block, Prompt-Injection guard) | Blocks or flags `HUMAN_REVIEW_REQUIRED` on any altered number/unit or unsafe directive. |
| **Code Authoring & Documentation Assistance** | AI-Assisted Engineering | Human-directed architecture, code authoring, testing, and documentation | All logic verified via 65-case automated benchmark (`run_eval.py`), 9 `pytest` suites, `next build`, and live browser QA. |
