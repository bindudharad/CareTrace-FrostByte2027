"""3 Curated 100% Synthetic Synthea-Style Personas (CareTrace 2.0 Upgraded).

Each persona includes:
  - Synthetic fictional PII (to demonstrate Browser-First Glass-Box Privacy Shield)
  - Previous Medication List vs. Discharge Medication List (Cross-Document Reconciliation)
  - Source-located Discharge Notes with realistic Care Gaps (missing follow-up date,
    unowned pending lab result, medication discrepancies)
  - 1-click What-If Demo Chips
  - Sample HL7 FHIR R4 Bundle for 1-click FHIR Interoperability testing
"""

from __future__ import annotations

from typing import Any, Dict, List

SYNTHETIC_PERSONAS: List[Dict[str, Any]] = [
    {
        "id": "cardiac_senior_01",
        "badge": "Cardiac Transition • Med Reconciliation & Care Gaps",
        "title": "Post-Cardiac Discharge Senior",
        "subtitle": "Atrial Fibrillation & Heart Failure • Previous vs. Discharge Med Diff (Aspirin omitted, Metoprolol changed, Eliquis added) + Pending Lab Gap",
        "default_language": "en",
        "highlight_tags": ["Blood Thinner + NSAID Trap", "Aspirin Omission Diff", "Pending BMP Lab Gap"],
        "synthetic_raw_packet": (
            "SYNTHETIC DISCHARGE SUMMARY (100% FICTIONAL TEST RECORD)\n"
            "[Page 1, Header] Patient Name: Arthur Pendelton\n"
            "[Page 1, Header] DOB: 1948-03-14 | MRN: MRN-SYN-88421 | Phone: (555) 234-8910\n"
            "[Page 1, Header] Email: arthur.pendelton@synthetic.example | Address: 742 Evergreen Terrace, Apt 4B, CA 94107\n"
            "[Page 1, Header] Attending Physician: Dr. Elena Vance | Discharge Date: 2027-01-05\n"
            "[Page 1, Diagnoses] Primary Diagnoses: Paroxysmal Atrial Fibrillation (I48.91), Chronic Heart Failure (I50.9)\n"
            "[Page 1, Condition] Stable. Patient denies chest pain and reports no shortness of breath at rest.\n"
            "[Page 2, Follow-Up] Cardiology follow-up appointment recommended — date not yet scheduled (TBD); clinic contact phone not provided.\n"
            "[Page 2, Pending Labs] Pending Basic Metabolic Panel (Potassium & Creatinine) lab result drawn morning of discharge — reviewer unspecified.\n"
            "[Page 2, Instructions] Weigh yourself every morning before breakfast; call cardiology if weight increases "
            "by 2+ lbs in one day or 5+ lbs in a week. Call 911 immediately if chest tightness, sudden dizziness, or coughing up blood occurs.\n"
            "[Page 3, Discharge Medications]\n"
            "1. Eliquis (apixaban) 5 mg oral tablet — Take 1 tablet twice daily (NEW)\n"
            "2. Lisinopril 10 mg oral tablet — Take 1 tablet once daily in the morning (CONTINUED)\n"
            "3. Metoprolol succinate 25 mg oral tablet — Take 1 tablet twice daily with meals (CONTINUED — changed from 50 mg once daily)\n"
            "4. Atorvastatin 40 mg oral tablet — Take 1 tablet once daily at bedtime (CONTINUED)\n"
            "Allergies: Penicillin (mild rash)"
        ),
        "patient_context": {
            "age_band": "75-79",
            "sex": "M",
            "conditions_icd10": ["I48.91", "I50.9"],
            "condition_names": ["Atrial Fibrillation", "Heart Failure"],
            "allergies": ["Penicillin"],
            "relative_discharge_day": 0,
            "follow_up_day_offset": None,
        },
        "previous_medications": [
            {
                "raw_name": "Aspirin 81 mg",
                "dosage": "81 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "source_location": "Prior Outpatient List (Pre-Admission)",
            },
            {
                "raw_name": "Lisinopril 10 mg",
                "dosage": "10 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "source_location": "Prior Outpatient List (Pre-Admission)",
            },
            {
                "raw_name": "Metoprolol 50 mg",
                "dosage": "50 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "source_location": "Prior Outpatient List (Pre-Admission)",
            },
            {
                "raw_name": "Atorvastatin 40 mg",
                "dosage": "40 mg",
                "frequency": "at bedtime",
                "route": "oral",
                "status": "continued",
                "source_location": "Prior Outpatient List (Pre-Admission)",
            },
        ],
        "medications": [
            {
                "raw_name": "Eliquis (apixaban) 5 mg",
                "dosage": "5 mg",
                "frequency": "twice daily",
                "route": "oral",
                "status": "new",
                "instructions": "Take 1 tablet in the morning and 1 tablet in the evening at the same times every day. Do not skip doses or stop without talking to your cardiologist.",
                "source_location": "Discharge Summary • Page 3",
            },
            {
                "raw_name": "Lisinopril 10 mg",
                "dosage": "10 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "instructions": "Take 1 tablet every morning for blood pressure and heart protection. Rise slowly if you feel lightheaded.",
                "source_location": "Discharge Summary • Page 3",
            },
            {
                "raw_name": "Metoprolol 25 mg",
                "dosage": "25 mg",
                "frequency": "twice daily",
                "route": "oral",
                "status": "continued",
                "instructions": "Take 1 tablet twice daily with food to control heart rate. Never stop suddenly.",
                "source_location": "Discharge Summary • Page 3",
            },
            {
                "raw_name": "Atorvastatin 40 mg",
                "dosage": "40 mg",
                "frequency": "at bedtime",
                "route": "oral",
                "status": "continued",
                "instructions": "Take 1 tablet at bedtime to keep cholesterol low.",
                "source_location": "Discharge Summary • Page 3",
            },
        ],
        "what_if_chips": [
            {
                "label": "Headache: Can he take Advil (ibuprofen)?",
                "query": "Grandpa has a headache — can he take Advil (ibuprofen) with his new blood thinner?",
                "type": "interaction",
            },
            {
                "label": "Cold symptoms: Tylenol + NyQuil together?",
                "query": "He has a stuffy nose and fever — can I give Tylenol and NyQuil Severe together?",
                "type": "duplicate",
            },
            {
                "label": "Emergency Red Flag: Chest tightness",
                "query": "He suddenly has chest tightness and feels faint and dizzy right now!",
                "type": "emergency",
            },
            {
                "label": "Negation Test: Denies chest pain",
                "query": "He denies chest pain and has no shortness of breath today, just mild fatigue after walking.",
                "type": "negation",
            },
        ],
    },
    {
        "id": "pediatric_asthma_02",
        "badge": "Pediatric Caregiver • Inhaler Plan & Incomplete Task Gap",
        "title": "Pediatric Asthma Caregiver",
        "subtitle": "Child (Age Band 5-9) • Newly Added Fluticasone Controller + Albuterol Rescue + Pending Spirometry Follow-Up Gap",
        "default_language": "en",
        "highlight_tags": ["Controller vs Rescue Clarity", "Duplicate Acetaminophen", "Reye's Syndrome Guard"],
        "synthetic_raw_packet": (
            "SYNTHETIC PEDIATRIC ED DISCHARGE SUMMARY (100% FICTIONAL TEST RECORD)\n"
            "[Page 1, Header] Patient Name: Maya Lin | Guardian: Priya Lin\n"
            "[Page 1, Header] DOB: 2019-08-22 | MRN: MRN-SYN-40219 | Phone: (555) 890-3321\n"
            "[Page 1, Header] Email: guardian.lin@synthetic.example | Address: 118 Maple Grove Lane, WA 98109\n"
            "[Page 1, Header] Clinician: Dr. Marcus Chen | Discharge Date: 2027-01-05 | Follow-up Date: 2027-01-08\n"
            "[Page 1, Diagnosis] Mild Persistent Pediatric Asthma Exacerbation (J45.31)\n"
            "[Page 1, Status] Breathing comfortably without wheezing; denies shortness of breath.\n"
            "[Page 2, Pending Tests] Pending outpatient spirometry test result ordered — responsible clinician not listed.\n"
            "[Page 2, Instructions] Use Fluticasone daily with a spacer and rinse mouth after every dose. Keep Albuterol rescue inhaler "
            "at home and school. Call 911 immediately if lips turn blue or child is struggling to breathe.\n"
            "[Page 2, Medications]\n"
            "1. Fluticasone HFA 44 mcg inhaler — 2 puffs twice daily with spacer (NEW)\n"
            "2. Albuterol HFA 90 mcg inhaler — 2 puffs every 4-6 hours as needed for wheezing (CONTINUED)\n"
            "3. Children's Acetaminophen 240 mg oral suspension — every 6 hours as needed for fever (OTC)\n"
            "Allergies: None known"
        ),
        "patient_context": {
            "age_band": "5-9",
            "sex": "F",
            "conditions_icd10": ["J45.31"],
            "condition_names": ["Pediatric Persistent Asthma"],
            "allergies": [],
            "relative_discharge_day": 0,
            "follow_up_day_offset": 3,
        },
        "previous_medications": [
            {
                "raw_name": "Albuterol HFA 90 mcg",
                "dosage": "180 mcg (2 puffs)",
                "frequency": "as needed",
                "route": "inhalation",
                "status": "continued",
                "source_location": "Prior School Asthma Action Plan",
            },
            {
                "raw_name": "Cetirizine 5 mg",
                "dosage": "5 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "source_location": "Prior School Asthma Action Plan",
            },
        ],
        "medications": [
            {
                "raw_name": "Fluticasone HFA 44 mcg",
                "dosage": "88 mcg (2 puffs)",
                "frequency": "twice daily",
                "route": "inhalation",
                "status": "new",
                "instructions": "Daily controller inhaler with spacer — prevents flare-ups. Rinse mouth with water and spit after use. NOT for sudden attacks.",
                "source_location": "Pediatric ED Discharge • Page 2",
            },
            {
                "raw_name": "Albuterol HFA 90 mcg",
                "dosage": "180 mcg (2 puffs)",
                "frequency": "as needed",
                "route": "inhalation",
                "status": "continued",
                "instructions": "Fast-acting rescue inhaler for sudden coughing, wheezing, or tight chest. Seek urgent care if needed more often than every 4 hours.",
                "source_location": "Pediatric ED Discharge • Page 2",
            },
            {
                "raw_name": "Children's Acetaminophen 240 mg",
                "dosage": "240 mg",
                "frequency": "as needed",
                "route": "oral",
                "status": "otc",
                "instructions": "Weight-based dose for fever or discomfort (max 4 doses in 24 hours). Do not combine with other acetaminophen products.",
                "source_location": "Pediatric ED Discharge • Page 2",
            },
        ],
        "what_if_chips": [
            {
                "label": "Pediatric Safety: Can I give aspirin?",
                "query": "She still has a mild fever — can I give her baby aspirin or Pepto-Bismol?",
                "type": "interaction",
            },
            {
                "label": "Duplicate OTC: Tylenol + DayQuil?",
                "query": "Can I combine her acetaminophen with DayQuil cold medicine?",
                "type": "duplicate",
            },
            {
                "label": "Emergency Red Flag: Struggling to breathe",
                "query": "Her lips are turning blue and she is struggling to breathe even after albuterol!",
                "type": "emergency",
            },
        ],
    },
    {
        "id": "bilingual_diabetes_03",
        "badge": "Multilingual (ES / HI / KN / EN) • Masked Low Sugar & Dose Diff",
        "title": "Multilingual Diabetes & BP Caregiver",
        "subtitle": "Type 2 Diabetes & Hypertension • Lisinopril 10->20mg Dose Change + Glipizide/Metoprolol Masking + Pending A1C Gap",
        "default_language": "es",
        "highlight_tags": ["Native MedlinePlus Español", "Kannada & Hindi Supported", "Dosage Parity (once ≠ 11)"],
        "synthetic_raw_packet": (
            "SYNTHETIC CLINIC & HOSPITAL TRANSITION NOTE (100% FICTIONAL TEST RECORD)\n"
            "[Page 1, Header] Patient Name: Rosa Delgado | Caregiver: Mateo Delgado\n"
            "[Page 1, Header] DOB: 1968-11-09 | MRN: MRN-SYN-77310 | Phone: (555) 612-4490\n"
            "[Page 1, Header] Email: familia.delgado@synthetic.example | Address: 204 Oakridge Blvd, TX 78704\n"
            "[Page 1, Header] Clinician: Dr. Samuel Ortiz | Discharge Date: 2027-01-05 | Follow-up Date: 2027-01-12\n"
            "[Page 1, Diagnoses] Type 2 Diabetes Mellitus (E11.9), Essential Hypertension (I10)\n"
            "[Page 1, Status] Stable; sin dolor en el pecho, glucosa controlada al alta.\n"
            "[Page 2, Pending Labs] Pending Hemoglobin A1C lab result — reviewer unspecified.\n"
            "[Page 2, Follow-Up] Endocrinology follow-up recommended in 7 days (primary care note also mentions return visit in 14 days).\n"
            "[Page 2, Instructions] Check fasting blood sugar daily before breakfast. Keep 15g fast-acting glucose tablets nearby. "
            "Call 911 if severe confusion, fainting, or blood sugar under 54 occurs.\n"
            "[Page 2, Medications]\n"
            "1. Metformin 500 mg oral tablet — Take 1 tablet twice daily with meals (CONTINUED)\n"
            "2. Glipizide 5 mg oral tablet — Take 1 tablet once daily 30 minutes before breakfast (NEW)\n"
            "3. Metoprolol 50 mg oral tablet — Take 1 tablet once daily in the morning (CONTINUED)\n"
            "4. Lisinopril 20 mg oral tablet — Take 1 tablet once daily in the morning (CONTINUED — increased from 10 mg)\n"
            "Allergies: Sulfa antibiotics (rash)"
        ),
        "patient_context": {
            "age_band": "55-59",
            "sex": "F",
            "conditions_icd10": ["E11.9", "I10"],
            "condition_names": ["Type 2 Diabetes Mellitus", "Hypertension"],
            "allergies": ["Sulfa antibiotics"],
            "relative_discharge_day": 0,
            "follow_up_day_offset": 7,
        },
        "previous_medications": [
            {
                "raw_name": "Metformin 500 mg",
                "dosage": "500 mg",
                "frequency": "twice daily",
                "route": "oral",
                "status": "continued",
                "source_location": "Prior Primary Care Med List",
            },
            {
                "raw_name": "Metoprolol 50 mg",
                "dosage": "50 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "source_location": "Prior Primary Care Med List",
            },
            {
                "raw_name": "Lisinopril 10 mg",
                "dosage": "10 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "source_location": "Prior Primary Care Med List",
            },
        ],
        "medications": [
            {
                "raw_name": "Metformin 500 mg",
                "dosage": "500 mg",
                "frequency": "twice daily",
                "route": "oral",
                "status": "continued",
                "instructions": "Take 500 mg twice daily with breakfast and dinner to protect the stomach.",
                "source_location": "Transition Note • Page 2",
            },
            {
                "raw_name": "Glipizide 5 mg",
                "dosage": "5 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "new",
                "instructions": "Take 5 mg once daily 30 minutes before breakfast. Never skip breakfast after taking glipizide.",
                "source_location": "Transition Note • Page 2",
            },
            {
                "raw_name": "Metoprolol 50 mg",
                "dosage": "50 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "instructions": "Take 50 mg once daily in the morning for blood pressure. Note: may hide shaky/fast-heart signs of low blood sugar.",
                "source_location": "Transition Note • Page 2",
            },
            {
                "raw_name": "Lisinopril 20 mg",
                "dosage": "20 mg",
                "frequency": "once daily",
                "route": "oral",
                "status": "continued",
                "instructions": "Take 20 mg once daily in the morning to protect blood pressure and kidneys.",
                "source_location": "Transition Note • Page 2",
            },
        ],
        "what_if_chips": [
            {
                "label": "Dolor articular: ¿Puede tomar ibuprofeno?",
                "query": "Tiene dolor de rodilla — ¿puede tomar ibuprofeno (Advil) con lisinopril?",
                "type": "interaction",
            },
            {
                "label": "Emergencia (ES): Dolor fuerte en el pecho",
                "query": "Tiene dolor fuerte en el pecho y mareo repentino ahora mismo",
                "type": "emergency",
            },
            {
                "label": "Negación (ES): Sin dolor en el pecho",
                "query": "Está sin dolor en el pecho hoy, solo pregunta si puede tomar agua antes de la metformina.",
                "type": "negation",
            },
            {
                "label": "Kannada Red Flag: ಎದೆ ನೋವು (Chest pain)",
                "query": "ಅವರಿಗೆ ತೀವ್ರ ಎದೆ ನೋವು ಮತ್ತು ಉಸಿರಾಡಲು ತೊಂದರೆ ಇದೆ",
                "type": "emergency",
            },
        ],
    },
]

SAMPLE_SYNTHETIC_FHIR_R4_BUNDLE: Dict[str, Any] = {
    "resourceType": "Bundle",
    "id": "synthea-cardiac-r4-demo",
    "type": "collection",
    "entry": [
        {
            "resource": {
                "resourceType": "Patient",
                "id": "syn-patient-001",
                "name": [{"family": "Pendelton", "given": ["Arthur"]}],
                "gender": "male",
                "birthDate": "1948-03-14",
                "telecom": [{"system": "phone", "value": "555-234-8910"}],
            }
        },
        {
            "resource": {
                "resourceType": "Condition",
                "id": "cond-afib",
                "code": {
                    "coding": [{"system": "http://hl7.org/fhir/sid/icd-10-cm", "code": "I48.91", "display": "Atrial Fibrillation"}],
                    "text": "Paroxysmal Atrial Fibrillation",
                },
            }
        },
        {
            "resource": {
                "resourceType": "MedicationRequest",
                "id": "med-eliquis",
                "status": "active",
                "intent": "order",
                "medicationCodeableConcept": {"text": "Eliquis 5 mg oral tablet"},
                "dosageInstruction": [
                    {
                        "text": "New prescription: take 5 mg twice daily",
                        "doseAndRate": [{"doseQuantity": {"value": 5, "unit": "mg"}}],
                    }
                ],
            }
        },
        {
            "resource": {
                "resourceType": "MedicationRequest",
                "id": "med-lisinopril",
                "status": "active",
                "intent": "order",
                "medicationCodeableConcept": {"text": "Lisinopril 10 mg oral tablet"},
                "dosageInstruction": [
                    {
                        "text": "once daily in the morning",
                        "doseAndRate": [{"doseQuantity": {"value": 10, "unit": "mg"}}],
                    }
                ],
            }
        },
        {
            "resource": {
                "resourceType": "DiagnosticReport",
                "id": "lab-bmp",
                "status": "preliminary",
                "code": {"text": "Basic Metabolic Panel (Potassium & Creatinine)"},
            }
        },
        {
            "resource": {
                "resourceType": "CarePlan",
                "id": "cp-discharge",
                "title": "Cardiology Post-Discharge Plan",
                "activity": [
                    {"detail": {"description": "Cardiology follow-up appointment recommended — date not yet scheduled (TBD)."}}
                ],
            }
        },
    ],
}


def get_persona_by_id(persona_id: str) -> Dict[str, Any] | None:
    for p in SYNTHETIC_PERSONAS:
        if p["id"] == persona_id:
            return p
    return None
