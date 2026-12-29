# CareTrace 2.0 — Judge Demonstration Script (Target: 2 Minutes 45 Seconds)

> **Golden Rule:** One coherent, uncut patient story using 100% synthetic data. Never hide limitations or fake live metrics.

- **0:00 – 0:20 | The Problem**
  - Hospital discharge is where care breaks down: jargon-heavy packets, omitted medications, missing follow-up dates, unowned pending labs, and language barriers.
  - CareTrace 2.0 is *The Intelligence Layer Between Hospital and Home* — a privacy-first, evidence-grounded care-transition copilot (100% synthetic student prototype, not medical advice).

- **0:20 – 0:40 | Zero-Login 1-Click Persona & Glass-Box Privacy Shield**
  - On `http://localhost:3000`, click **Post-Cardiac Discharge Senior** (zero signup!).
  - Watch the live **5-Layer SSE Stepper** complete, then open **Privacy Shield (10 Masked • 0 Sent)** to show side-by-side synthetic PII redacted *in the browser before network transmission*—transforming exact `DOB` into HIPAA Safe Harbor `[AGE_BAND: 75-79]`.

- **0:40 – 1:10 | Cross-Document Med Reconciliation & Verbatim XAI Proof**
  - Open the **Med Reconciliation** tab: CareTrace flags **Aspirin 81 mg omitted**, **Metoprolol changed from 50 mg to 25 mg BID**, and **Eliquis 5 mg added**—explicitly asking the clinician to confirm rather than guessing if it's an error.
  - Click any **Verified XAI Source** badge to open the **XAI Provenance Drawer** showing verbatim FDA/NIH MedlinePlus text, RxCUI `1364430`, and official `.gov` URL.

- **1:10 – 1:35 | Care Gap Intelligence & Follow-Up Continuity**
  - Open **Care Gaps & Follow-Up**: show the **missing follow-up date** (CareTrace refuses to invent a deadline!) and the **pending BMP potassium lab with unspecified reviewer**, synced automatically into persistent SQLite follow-up tasks.

- **1:35 – 2:05 | "What-If" Safety Simulator, 911 Guard & Multilingual Parity**
  - Open **"What-If" & 911 Guard**:
    1. Click *"Can he take Advil (ibuprofen)?"* → live OpenFDA SPL Section 7 bleeding warning + *"Questions for Your Doctor"*.
    2. Click *"Emergency Red Flag: Chest tightness"* → deterministic crimson 911 Card (`Bypassed LLM in <1ms`) + copyable handoff script.
  - Switch language to **Español** or **ಕನ್ನಡ (Kannada)** to demonstrate Meaning-Preservation (`CHECKED`) + native NIH MedlinePlus ES.

- **2:05 – 2:25 | Teach-Back, Care Team & Printable Clinician Brief / FHIR R4 Export**
  - Briefly flash **Teach-Back** (communication clarity check), **Care Team** (role-based consent revocation + metadata-only audit trail), and click **Clinician Brief** + **Export FHIR R4**.

- **2:25 – 2:45 | Care Plan Simulation Lab, 65-Case `/eval` & Honest Boundaries**
  - Open `/eval`, click **Run All 8 Live Simulations** (including Spanish `"once"`=11 drift block, Kannada negation, and Warfarin prompt-injection defense), highlight the reproducible **65/65 synthetic benchmark**, honest limitations banner, and synthetic-only prototype notice.
