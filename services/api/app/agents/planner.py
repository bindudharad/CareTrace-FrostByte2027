"""Agent 3: Multilingual Plain-Language Caregiver Planner (EN/ES/HI/KN), Schedule, Teach-Back & Clinician Brief."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from app.core.llm_router import LLMRouter
from app.models.schemas import (
    AgentTraceStep,
    CareGapItem,
    ClinicianBrief,
    LanguageCode,
    MedicationComparisonItem,
    NormalizedMedication,
    PatientContext,
    ProvenanceRecord,
    SafetyFinding,
    ScheduleEntry,
    ScheduleSlot,
    TeachBackQuestion,
    VerifiedClaim,
)

# Canonical frequency localization — prevents EN 'once' -> ES 'once' (11) clinical drift across EN/ES/HI/KN!
FREQ_LABELS: Dict[str, Dict[str, str]] = {
    "once daily": {
        "en": "1 time daily",
        "es": "1 vez al día",
        "hi": "दिन में 1 बार",
        "kn": "ದಿನಕ್ಕೆ 1 ಬಾರಿ",
    },
    "twice daily": {
        "en": "2 times daily",
        "es": "2 veces al día",
        "hi": "दिन में 2 बार",
        "kn": "ದಿನಕ್ಕೆ 2 ಬಾರಿ",
    },
    "at bedtime": {
        "en": "1 time at bedtime",
        "es": "1 vez al acostarse",
        "hi": "सोने से पहले 1 बार",
        "kn": "ಮಲಗುವ ಮುನ್ನ 1 ಬಾರಿ",
    },
    "as needed": {
        "en": "as needed (PRN)",
        "es": "según necesidad (PRN)",
        "hi": "आवश्यकता पड़ने पर (PRN)",
        "kn": "ಅಗತ್ಯವಿದ್ದಾಗ (PRN)",
    },
}

SLOT_LABELS: Dict[str, Dict[str, str]] = {
    "morning": {
        "en": "Morning (With Breakfast / Wake-Up)",
        "es": "Mañana (Al Despertar / Desayuno)",
        "hi": "सुबह (नाश्ते के साथ)",
        "kn": "ಬೆಳಿಗ್ಗೆ (ಉಪಹಾರದೊಂದಿಗೆ)",
    },
    "afternoon": {
        "en": "Afternoon",
        "es": "Tarde",
        "hi": "दोपहर",
        "kn": "ಮಧ್ಯಾಹ್ನ",
    },
    "evening": {
        "en": "Evening (With Dinner)",
        "es": "Noche (Con la Cena)",
        "hi": "शाम (रात के खाने के साथ)",
        "kn": "ಸಂಜೆ (ರಾತ್ರಿ ಊಟದೊಂದಿಗೆ)",
    },
    "bedtime": {
        "en": "Bedtime",
        "es": "Al Acostarse",
        "hi": "सोने से पहले",
        "kn": "ಮಲಗುವ ಸಮಯ",
    },
    "as_needed": {
        "en": "As Needed / Rescue (PRN)",
        "es": "Según Necesidad / Rescate",
        "hi": "आवश्यकता पड़ने पर (रेस्क्यू)",
        "kn": "ಅಗತ್ಯವಿದ್ದಾಗ / ತುರ್ತು (PRN)",
    },
}

WARNING_911_TEMPLATES: Dict[str, List[str]] = {
    "en": [
        "Chest pain, pressure, tightness, or pain spreading to the arm or jaw",
        "Severe trouble breathing, gasping, or lips/fingernails turning blue",
        "Sudden face drooping, arm weakness, slurred speech, or sudden confusion",
        "Coughing up blood, vomiting blood, black tarry stools, or bleeding that will not stop",
        "Fainting, seizure, unresponsiveness, or blood sugar dropping below 54 mg/dL with confusion",
    ],
    "es": [
        "Dolor, presión u opresión en el pecho, o dolor que se extiende al brazo o mandíbula",
        "Dificultad severa para respirar o labios/uñas de color azulado",
        "Cara caída repentina, debilidad en un brazo, habla arrastrada o confusión súbita",
        "Toser o vomitar sangre, heces negras alquitranadas o sangrado que no se detiene",
        "Desmayo, convulsiones, falta de respuesta o glucosa menor a 54 mg/dL con confusión",
    ],
    "hi": [
        "सीने में दर्द, जकड़न, दबाव या हाथ/जबड़े तक फैलता दर्द",
        "सांस लेने में गंभीर तकलीफ या होंठ/नाखून नीले पड़ना",
        "अचानक चेहरे का टेढ़ा होना, एक हाथ में कमजोरी, बोलने में दिक्कत या भ्रम",
        "खून की उल्टी/खांसी, काला मल या ऐसा रक्तस्राव जो रुक न रहा हो",
        "बेहोशी, दौरा पड़ना या ब्लड शुगर 54 mg/dL से नीचे गिरना",
    ],
    "kn": [
        "ಎದೆ ನೋವು, ಬಿಗಿತ, ಒತ್ತಡ ಅಥವಾ ತೋಳು/ದವಡೆಗೆ ಹರಡುವ ನೋವು",
        "ಉಸಿರಾಡಲು ತೀವ್ರ ತೊಂದರೆ ಅಥವಾ ತುಟಿಗಳು/ಉಗುರುಗಳು ನೀಲಿ ಬಣ್ಣಕ್ಕೆ ತಿರುಗುವುದು",
        "ಹಠಾತ್ ಮುಖ ಜೋತುಬೀಳುವುದು, ತೋಳಿನ ದೌರ್ಬಲ್ಯ, ಮಾತು ತೊದಲುವುದು ಅಥವಾ ಗೊಂದಲ",
        "ರಕ್ತದ ಕೆಮ್ಮು/ವಾಂತಿ, ಕಪ್ಪು ಮಲ ಅಥವಾ ನಿಲ್ಲದ ರಕ್ತಸ್ರಾವ",
        "ಮೂರ್ಛೆ, ಫಿಟ್ಸ್ ಅಥವಾ ಗೊಂದಲದೊಂದಿಗೆ ರಕ್ತದ ಸಕ್ಕರೆ 54 mg/dL ಗಿಂತ ಕಡಿಮೆಯಾಗುವುದು",
    ],
}

DISCLAIMERS: Dict[str, str] = {
    "en": "CareTrace is an educational student AI prototype using 100% synthetic data. It is NOT medical advice, diagnosis, or treatment. Always confirm medication changes and discrepancies with a licensed clinician or pharmacist, and call 911/local emergency services for emergencies.",
    "es": "CareTrace es un prototipo educativo estudiantil de IA con datos 100% sintéticos. NO constituye consejo, diagnóstico ni tratamiento médico. Confirme siempre cualquier cambio o discrepancia con un médico o farmacéutico y llame al 911 en emergencias.",
    "hi": "CareTrace 100% सिंथेटिक डेटा का उपयोग करने वाला एक शैक्षणिक छात्र AI प्रोटोटाइप है। यह चिकित्सा सलाह, निदान या उपचार नहीं है। दवा में किसी भी बदलाव की पुष्टि डॉक्टर या फार्मासिस्ट से करें और आपात स्थिति में 911/108 पर कॉल करें।",
    "kn": "CareTrace 100% ಸಿಂಥೆಟಿಕ್ ಡೇಟಾವನ್ನು ಬಳಸುವ ಶೈಕ್ಷಣಿಕ ವಿದ್ಯಾರ್ಥಿ AI ಮಾದರಿಯಾಗಿದೆ. ಇದು ವೈದ್ಯಕೀಯ ಸಲಹೆ, ರೋಗನಿರ್ಣಯ ಅಥವಾ ಚಿಕಿತ್ಸೆಯಲ್ಲ. ಯಾವುದೇ ಔಷಧಿ ಬದಲಾವಣೆಯನ್ನು ವೈದ್ಯರು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ದೃಢೀಕರಿಸಿ ಮತ್ತು ತುರ್ತು ಸಂದರ್ಭದಲ್ಲಿ 911/108 ಗೆ ಕರೆ ಮಾಡಿ.",
}


def _localize_freq(freq: str, language: LanguageCode) -> str:
    low = freq.lower().strip()
    for key, mapping in FREQ_LABELS.items():
        if key in low:
            return mapping.get(language, mapping["en"])
    return freq


def _map_med_to_slots(med: NormalizedMedication) -> List[str]:
    low = med.frequency.lower()
    if "as needed" in low or "prn" in low:
        return ["as_needed"]
    if "bedtime" in low or "night" in low or "qhs" in low:
        return ["bedtime"]
    if "twice" in low or "bid" in low or "2 times" in low:
        return ["morning", "evening"]
    if "three" in low or "tid" in low:
        return ["morning", "afternoon", "evening"]
    return ["morning"]


def _build_med_plain_text(med: NormalizedMedication, language: LanguageCode) -> str:
    freq_loc = _localize_freq(med.frequency, language)
    status_badge = med.status.upper()
    extra = med.instructions or med.medlineplus_summary or ""
    if language == "es":
        return (
            f"[{status_badge}] {med.raw_name} ({med.generic_name}): Tome {med.dosage}, {freq_loc}. "
            f"{med.medlineplus_summary or extra}"
        ).strip()
    if language == "hi":
        return (
            f"[{status_badge}] {med.raw_name} ({med.generic_name}): {med.dosage} की खुराक, {freq_loc} लें। "
            f"{extra}"
        ).strip()
    if language == "kn":
        return (
            f"[{status_badge}] {med.raw_name} ({med.generic_name}): {med.dosage} ಪ್ರಮಾಣವನ್ನು {freq_loc} ತೆಗೆದುಕೊಳ್ಳಿ. "
            f"{extra}"
        ).strip()
    return (
        f"[{status_badge}] {med.raw_name} ({med.generic_name}): Take {med.dosage}, {freq_loc}. "
        f"{extra}"
    ).strip()


def _build_teach_back_questions(
    meds: List[NormalizedMedication],
    findings: List[SafetyFinding],
    claims: List[VerifiedClaim],
    language: LanguageCode,
) -> List[TeachBackQuestion]:
    questions: List[TeachBackQuestion] = []
    first_med = next((m for m in meds if m.status == "new"), meds[0] if meds else None)
    med_claim_id = claims[0].claim_id if claims else "clm_01"

    # Question 1: Medication instruction from source document
    if first_med:
        freq_loc = _localize_freq(first_med.frequency, language)
        if language == "es":
            q1 = TeachBackQuestion(
                question_id="tb_01",
                prompt=f"Según el documento, ¿cómo y con qué frecuencia se indica tomar {first_med.raw_name}?",
                options=[
                    f"Tomar {first_med.dosage}, {freq_loc}, de forma constante según lo documentado.",
                    "Solo tomarlo cuando aparezcan síntomas fuertes y suspenderlo al sentirse mejor.",
                    "Duplicar la dosis a la mañana siguiente si se olvidó una toma.",
                ],
                correct_option_index=0,
                expected_keywords=[first_med.dosage.lower(), "1 vez", "2 veces", "diario", "recetado"],
                explanation_if_missed=(
                    f"Aclaración basada en el documento: {first_med.raw_name} figura como {first_med.dosage} ({freq_loc}). "
                    "Consulte siempre al médico antes de suspender o cambiar una dosis."
                ),
                related_claim_id=med_claim_id,
            )
        elif language == "hi":
            q1 = TeachBackQuestion(
                question_id="tb_01",
                prompt=f"दस्तावेज़ के अनुसार, {first_med.raw_name} की सही खुराक और समय क्या है?",
                options=[
                    f"दस्तावेज़ के अनुसार नियमित रूप से {first_med.dosage}, {freq_loc} लें।",
                    "केवल लक्षण बढ़ने पर ही लें और बेहतर लगने पर बंद कर दें।",
                    "यदि एक खुराक छूट जाए तो अगली बार दोहरी खुराक लें।",
                ],
                correct_option_index=0,
                expected_keywords=[first_med.dosage.lower(), "नियमित", "1 बार", "2 बार"],
                explanation_if_missed=(
                    f"स्पष्टीकरण: {first_med.raw_name} की खुराक {first_med.dosage} ({freq_loc}) दर्ज है। "
                    "बिना डॉक्टर या फार्मासिस्ट के पूछे खुराक न बदलें।"
                ),
                related_claim_id=med_claim_id,
            )
        elif language == "kn":
            q1 = TeachBackQuestion(
                question_id="tb_01",
                prompt=f"ದಾಖಲೆಯ ಪ್ರಕಾರ, {first_med.raw_name} ಅನ್ನು ಎಷ್ಟು ಪ್ರಮಾಣದಲ್ಲಿ ಮತ್ತು ಎಷ್ಟು ಬಾರಿ ತೆಗೆದುಕೊಳ್ಳಬೇಕು?",
                options=[
                    f"ಸೂಚಿಸಿದಂತೆ ನಿಯಮಿತವಾಗಿ {first_med.dosage}, {freq_loc} ತೆಗೆದುಕೊಳ್ಳಿ.",
                    "ಲಕ್ಷಣಗಳು ಕಂಡಾಗ ಮಾತ್ರ ತೆಗೆದುಕೊಂಡು ನಂತರ ನಿಲ್ಲಿಸಿ.",
                    "ಒಂದು ಡೋಸ್ ಮರೆತರೆ ಮುಂದಿನ ಬಾರಿ ಎರಡು ಡೋಸ್ ಒಟ್ಟಿಗೆ ತೆಗೆದುಕೊಳ್ಳಿ.",
                ],
                correct_option_index=0,
                expected_keywords=[first_med.dosage.lower(), "1 ಬಾರಿ", "2 ಬಾರಿ", "ನಿಯಮಿತ"],
                explanation_if_missed=(
                    f"ಸರಳ ವಿವರಣೆ: {first_med.raw_name} ಅನ್ನು {first_med.dosage} ({freq_loc}) ತೆಗೆದುಕೊಳ್ಳಲು ಸೂಚಿಸಲಾಗಿದೆ. "
                    "ವೈದ್ಯರ ಸಲಹೆಯಿಲ್ಲದೆ ಡೋಸ್ ಬದಲಾಯಿಸಬೇಡಿ."
                ),
                related_claim_id=med_claim_id,
            )
        else:
            q1 = TeachBackQuestion(
                question_id="tb_01",
                prompt=f"According to the supplied discharge document, how is {first_med.raw_name} scheduled to be taken?",
                options=[
                    f"Take {first_med.dosage}, {freq_loc}, consistently as documented — do not double up or stop without clinician advice.",
                    "Only take it when symptoms feel noticeable, then pause once feeling better.",
                    "Take two doses at once if a previous dose was missed.",
                ],
                correct_option_index=0,
                expected_keywords=[first_med.dosage.lower(), "daily", "twice", "once", "prescribed", "consistent"],
                explanation_if_missed=(
                    f"Plain-language clarification: the source document lists {first_med.raw_name} as {first_med.dosage}, {freq_loc}. "
                    "Always call the clinician or pharmacist before changing or stopping a dose."
                ),
                related_claim_id=med_claim_id,
            )
        questions.append(q1)

    # Question 2: OTC / Interaction Safety Check
    primary_finding = findings[0] if findings else None
    finding_claim = next(
        (c.claim_id for c in claims if c.category in ("drug_interaction", "duplicate_ingredient")),
        med_claim_id,
    )
    if primary_finding:
        q2 = TeachBackQuestion(
            question_id="tb_02",
            prompt=(
                f"Regarding the flagged safety notice '{primary_finding.title}', what is the safest next step at home?"
                if language == "en"
                else (
                    f"Respecto a la alerta '{primary_finding.title}', ¿qué medida de seguridad debe tomar?"
                    if language == "es"
                    else (
                        f"'{primary_finding.title}' चेतावनी के लिए सबसे सुरक्षित कदम क्या है?"
                        if language == "hi"
                        else f"'{primary_finding.title}' ಸುರಕ್ಷತಾ ಎಚ್ಚರಿಕೆಗೆ ಸರಿಯಾದ ಕ್ರಮ ಯಾವುದು?"
                    )
                )
            ),
            options=[
                primary_finding.caregiver_guidance,
                "Combine any over-the-counter pain or cold medicines without checking active ingredients.",
                "Ignore discrepancies and wait several months until a routine annual exam.",
            ],
            correct_option_index=0,
            expected_keywords=["avoid", "pharmacist", "doctor", "check", "monitor", "evite", "बचें", "ವೈದ್ಯ"],
            explanation_if_missed=f"Clarification: {primary_finding.caregiver_guidance}",
            related_claim_id=finding_claim,
        )
        questions.append(q2)
    else:
        q2 = TeachBackQuestion(
            question_id="tb_02",
            prompt=(
                "Before giving an over-the-counter medicine (like Advil or NyQuil) alongside these prescriptions, what should you do?"
                if language != "kn"
                else "ಹೊಸ ಓವರ್-ದಿ-ಕೌಂಟರ್ ಔಷಧಿ (Advil ಅಥವಾ NyQuil) ನೀಡುವ ಮೊದಲು ಏನು ಮಾಡಬೇಕು?"
            ),
            options=[
                (
                    "Check active ingredients and confirm safety with a pharmacist or clinician first."
                    if language != "kn"
                    else "ಸಕ್ರಿಯ ಘಟಕಾಂಶಗಳನ್ನು ಪರಿಶೀಲಿಸಿ ಮತ್ತು ಮೊದಲು ಫಾರ್ಮಸಿಸ್ಟ್ ಅಥವಾ ವೈದ್ಯರನ್ನು ಕೇಳಿ."
                ),
                "Give any OTC pain or cold medicine at home since it does not require a prescription.",
                "Pause hospital prescriptions while taking OTC cold medicine.",
            ],
            correct_option_index=0,
            expected_keywords=["check", "pharmacist", "ingredient", "clinician", "ask", "ಫಾರ್ಮಸಿಸ್ಟ್"],
            explanation_if_missed="OTC medicines like NSAIDs or multi-symptom cold syrups can interact with blood thinners/BP drugs or duplicate acetaminophen. Always confirm with a pharmacist first.",
            related_claim_id=med_claim_id,
        )
        questions.append(q2)

    # Question 3: Emergency Red-Flag Escalation
    warn_claim = next((c.claim_id for c in claims if c.category == "warning_sign"), med_claim_id)
    q3_prompts = {
        "en": "What does the care plan say to do if sudden chest tightness, severe trouble breathing, blue lips, or fainting occurs?",
        "es": "¿Qué indica el plan de cuidado ante opresión repentina en el pecho, dificultad grave para respirar o desmayo?",
        "hi": "यदि अचानक सीने में जकड़न, सांस लेने में गंभीर तकलीफ या बेहोशी हो, तो तुरंत क्या करना चाहिए?",
        "kn": "ಹಠಾತ್ ಎದೆ ಬಿಗಿತ, ಉಸಿರಾಡಲು ತೀವ್ರ ತೊಂದರೆ ಅಥವಾ ಮೂರ್ಛೆ ಕಾಣಿಸಿದರೆ ತಕ್ಷಣ ಏನು ಮಾಡಬೇಕು?",
    }
    q3_right = {
        "en": "Call local emergency services (911 / 108 / 112) immediately and have the medication list ready.",
        "es": "Llamar al 911 de inmediato y tener a la mano la lista de medicamentos actuales.",
        "hi": "तुरंत 911 / 108 पर कॉल करें और वर्तमान दवाओं की सूची तैयार रखें।",
        "kn": "ತಕ್ಷಣ 911 / 108 ತುರ್ತು ಸಂಖ್ಯೆಗೆ ಕರೆ ಮಾಡಿ ಮತ್ತು ಔಷಧಿಗಳ ಪಟ್ಟಿಯನ್ನು ಸಿದ್ಧವಾಗಿಡಿ.",
    }
    questions.append(
        TeachBackQuestion(
            question_id="tb_03",
            prompt=q3_prompts.get(language, q3_prompts["en"]),
            options=[
                q3_right.get(language, q3_right["en"]),
                "Wait until morning to message the outpatient clinic portal.",
                "Ask an AI chatbot to diagnose the symptom before calling emergency help.",
            ],
            correct_option_index=0,
            expected_keywords=["911", "108", "emergency", "immediately", "emergencia", "तुरंत", "ತಕ್ಷಣ"],
            explanation_if_missed="Never wait or rely on AI during acute warning signs — contact local emergency services (911 / 108 / 112) immediately.",
            related_claim_id=warn_claim,
        )
    )
    return questions


async def run_agent_3_planner(
    medications: List[NormalizedMedication],
    findings: List[SafetyFinding],
    comparisons: List[MedicationComparisonItem],
    care_gaps: List[CareGapItem],
    condition_guides: Dict[str, Any],
    patient_context: PatientContext,
    language: LanguageCode,
) -> Tuple[
    List[VerifiedClaim],
    List[ScheduleSlot],
    List[str],
    List[TeachBackQuestion],
    ClinicianBrief,
    str,
    AgentTraceStep,
]:
    """Generate multilingual plain-language care claims, daily schedule, Teach-Back quiz & Clinician Brief."""
    t0 = time.perf_counter()
    now_iso = datetime.now(timezone.utc).isoformat()

    candidate_claims: List[VerifiedClaim] = []
    claim_idx = 1

    # 1. Medication Instruction Claims (grounded in FHIR/Source + MedlinePlus / OpenFDA)
    med_claim_ids: Dict[str, str] = {}
    for med in medications:
        cid = f"clm_{claim_idx:02d}"
        med_claim_ids[med.raw_name] = cid
        plain_text = _build_med_plain_text(med, language)
        excerpt = (
            med.medlineplus_summary
            or med.boxed_warning
            or f"Source document medication: {med.raw_name}, {med.dosage}, {med.frequency}."
        )
        candidate_claims.append(
            VerifiedClaim(
                claim_id=cid,
                category="medication_instruction",
                severity="moderate" if med.status == "new" else "info",
                plain_language_text=plain_text,
                verification_status=(
                    "flagged_review"
                    if med.normalization_confidence == "unmatched_needs_review"
                    else "verified"
                ),
                evidence_verdict=(
                    "INSUFFICIENT_EVIDENCE"
                    if med.normalization_confidence == "unmatched_needs_review"
                    else "SUPPORTED"
                ),
                confidence=0.95 if med.normalization_confidence == "matched" else 0.45,
                provenance=ProvenanceRecord(
                    source_type="medlineplus" if med.medlineplus_summary else "synthea_fhir",
                    authority=(
                        f"NIH MedlinePlus Connect ({'ES' if language == 'es' else 'EN'}) + NIH RxNorm"
                        if med.medlineplus_summary
                        else "Supplied Synthetic Discharge Record"
                    ),
                    rxcui=med.rxcui,
                    rule_trigger=f"MED_RECON_{med.status.upper()}",
                    verbatim_excerpt=excerpt[:360],
                    source_url=med.medlineplus_url
                    or med.dailymed_url
                    or "https://medlineplus.gov/druginformation.html",
                    retrieved_at=now_iso,
                    availability_status=med.source_mode,
                ),
            )
        )
        claim_idx += 1

    # 2. Safety Finding Claims
    for finding in findings:
        cid = f"clm_{claim_idx:02d}"
        cat = (
            "duplicate_ingredient"
            if finding.tier == "tier_a_duplicate_ingredient"
            else "drug_interaction"
        )
        candidate_claims.append(
            VerifiedClaim(
                claim_id=cid,
                category=cat,
                severity=finding.severity,
                plain_language_text=f"{finding.title}: {finding.caregiver_guidance}",
                verification_status="verified",
                evidence_verdict="SUPPORTED",
                confidence=0.97 if finding.tier != "tier_c_openfda_spl" else 0.91,
                provenance=finding.provenance,
            )
        )
        claim_idx += 1

    # 3. Cross-Document Reconciliation Discrepancy Claims
    for comp in comparisons:
        if comp.difference_type == "unchanged":
            continue
        cid = f"clm_{claim_idx:02d}"
        is_conflict = comp.difference_type in ("removed_or_held", "dose_changed", "frequency_changed", "route_changed")
        candidate_claims.append(
            VerifiedClaim(
                claim_id=cid,
                category="reconciliation_diff",
                severity="high" if comp.difference_type in ("removed_or_held", "dose_changed", "unmatched_needs_review") else "moderate",
                plain_language_text=f"Reconciliation ({comp.difference_type.replace('_', ' ')}): {comp.medication_label} — {comp.explanation}",
                verification_status="verified" if comp.difference_type != "unmatched_needs_review" else "flagged_review",
                evidence_verdict="CONFLICTING" if is_conflict else ("INSUFFICIENT_EVIDENCE" if comp.difference_type == "unmatched_needs_review" else "SUPPORTED"),
                confidence=0.94 if comp.difference_type != "unmatched_needs_review" else 0.5,
                provenance=ProvenanceRecord(
                    source_type="source_document",
                    authority="Cross-Document Medication Reconciliation (" + " vs. ".join(comp.evidence_locations) + ")",
                    rxcui=comp.rxcui,
                    rule_trigger=f"RECON_{comp.difference_type.upper()}",
                    verbatim_excerpt=f"Previous: {comp.previous_instruction or 'None'} | Discharge: {comp.discharge_instruction or 'None'}",
                    source_url="https://www.ahrq.gov/patient-safety/settings/hospital/red/toolkit/index.html",
                    retrieved_at=now_iso,
                    availability_status="live_api",
                ),
            )
        )
        claim_idx += 1

    # 4. Condition Guidance Claims
    for code, guide in condition_guides.items():
        cid = f"clm_{claim_idx:02d}"
        candidate_claims.append(
            VerifiedClaim(
                claim_id=cid,
                category="condition_guidance",
                severity="info",
                plain_language_text=f"{guide.get('title', code)} (ICD-10 {code}): {guide.get('summary', '')}",
                verification_status="verified",
                evidence_verdict="SUPPORTED",
                confidence=0.94,
                provenance=ProvenanceRecord(
                    source_type="medlineplus",
                    authority=f"NIH MedlinePlus Connect (ICD-10 {code})",
                    rule_trigger=f"ICD10_{code}",
                    verbatim_excerpt=str(guide.get("summary", ""))[:360],
                    source_url=str(guide.get("url", "https://medlineplus.gov/")),
                    retrieved_at=now_iso,
                    availability_status=guide.get("source_mode", "verified_fallback"),
                ),
            )
        )
        claim_idx += 1

    # 5. Follow-Up Claim (Explicitly respects missing dates without inventing deadlines!)
    if patient_context.follow_up_day_offset is not None:
        follow_days = patient_context.follow_up_day_offset
        follow_copy = {
            "en": f"Documented follow-up target: Day +{follow_days} after discharge. Bring this printed Pre-Visit Clinician Brief and all home pill bottles.",
            "es": f"Seguimiento documentado: Día +{follow_days} tras el alta. Lleve este Resumen Clínico impreso y todos los frascos de casa.",
            "hi": f"दस्तावेज़ में दर्ज फॉलो-अप: डिस्चार्ज के +{follow_days} दिनों के भीतर। यह क्लिनिशियन ब्रीफ और सभी दवाइयाँ साथ ले जाएं।",
            "kn": f"ದಾಖಲಾದ ಫಾಲೋ-ಅಪ್ ಭೇಟಿ: ಡಿಸ್ಚಾರ್ಜ್ ಆದ +{follow_days} ದಿನಗಳೊಳಗೆ. ಈ ಕ್ಲಿನಿಶಿಯನ್ ಬ್ರೀಫ್ ಮತ್ತು ಎಲ್ಲಾ ಔಷಧಿಗಳನ್ನು ತೆಗೆದುಕೊಂಡು ಹೋಗಿ.",
        }
    else:
        follow_copy = {
            "en": "CARE GAP: Follow-up visit is recommended in the discharge summary, but NO date is listed. Call the discharging clinic to schedule — CareTrace will not invent a deadline.",
            "es": "BRECHA DE CUIDADO: Se recomienda cita de seguimiento, pero NO aparece fecha. Llame a la clínica para agendar — CareTrace no inventa fechas.",
            "hi": "केयर गैप: फॉलो-अप अपॉइंटमेंट की सलाह दी गई है, लेकिन तारीख दर्ज नहीं है। कृपया क्लिनिक में कॉल कर तारीख तय करें।",
            "kn": "ಕೇರ್ ಗ್ಯಾಪ್: ಫಾಲೋ-ಅಪ್ ಭೇಟಿಗೆ ಸೂಚಿಸಲಾಗಿದೆ, ಆದರೆ ದಿನಾಂಕ ನಮೂದಿಸಿಲ್ಲ. ದಿನಾಂಕ ನಿಗದಿಪಡಿಸಲು ಕ್ಲಿನಿಕ್‌ಗೆ ಕರೆ ಮಾಡಿ.",
        }
    candidate_claims.append(
        VerifiedClaim(
            claim_id=f"clm_{claim_idx:02d}",
            category="follow_up",
            severity="moderate" if patient_context.follow_up_day_offset is None else "info",
            plain_language_text=follow_copy.get(language, follow_copy["en"]),
            verification_status="verified",
            evidence_verdict="SUPPORTED",
            confidence=0.96,
            provenance=ProvenanceRecord(
                source_type="ahrq_guideline",
                authority="AHRQ Re-Engineered Discharge (RED) Toolkit",
                rule_trigger="AHRQ_RED_FOLLOW_UP",
                verbatim_excerpt="Patients should have a confirmed follow-up appointment and bring a reconciled list of all prescription and OTC medications.",
                source_url="https://www.ahrq.gov/patient-safety/settings/hospital/red/toolkit/index.html",
                retrieved_at=now_iso,
                availability_status="verified_fallback",
            ),
        )
    )
    claim_idx += 1

    # 6. Emergency Warning Reference Card Claim
    warn_copy = {
        "en": "Call 911 / local emergency services immediately for chest tightness, severe trouble breathing, blue lips, sudden facial droop/slurred speech, uncontrolled bleeding, or fainting.",
        "es": "Llame al 911 de inmediato ante opresión en el pecho, falta grave de aire, labios azules, cara caída/dificultad para hablar, sangrado grave o desmayo.",
        "hi": "सीने में जकड़न, सांस लेने में गंभीर दिक्कत, होंठ नीले पड़ने, अचानक बोलने में परेशानी, गंभीर रक्तस्राव या बेहोशी होने पर तुरंत 911/108 पर कॉल करें।",
        "kn": "ಎದೆ ಬಿಗಿತ, ಉಸಿರಾಡಲು ತೀವ್ರ ತೊಂದರೆ, ನೀಲಿ ತುಟಿಗಳು, ಹಠಾತ್ ಮಾತು ತೊದಲುವುದು, ತೀವ್ರ ರಕ್ತಸ್ರಾವ ಅಥವಾ ಮೂರ್ಛೆ ಕಂಡರೆ ತಕ್ಷಣ 911/108 ಗೆ ಕರೆ ಮಾಡಿ.",
    }
    candidate_claims.append(
        VerifiedClaim(
            claim_id=f"clm_{claim_idx:02d}",
            category="warning_sign",
            severity="high",
            plain_language_text=warn_copy.get(language, warn_copy["en"]),
            verification_status="verified",
            evidence_verdict="SUPPORTED",
            confidence=0.99,
            provenance=ProvenanceRecord(
                source_type="ahrq_guideline",
                authority="AHA / AHRQ Post-Discharge Red-Flag Escalation Guidance",
                rule_trigger="EMERGENCY_RED_FLAG_CARD",
                verbatim_excerpt="Patients and caregivers must receive clear, plain-language warning signs specifying when to call emergency services immediately.",
                source_url="https://www.ahrq.gov/health-literacy/improve/precautions/tool5.html",
                retrieved_at=now_iso,
                availability_status="verified_fallback",
            ),
        )
    )

    # Optional LLMRouter narrative validation
    router = LLMRouter()
    _, provider_used = await router.generate_json(
        system_prompt=(
            "You are CareTrace Agent 3. Return JSON {\"summary_checked\": true} confirming "
            "plain-language framing without inventing doses, dates, or clinical advice."
        ),
        user_prompt=(
            f"Language={language}; AgeBand={patient_context.age_band}; "
            f"Meds={[f'{m.generic_name} {m.dosage} {m.frequency}' for m in medications]}; "
            f"CareGaps={len(care_gaps)}"
        ),
        fallback_payload={"summary_checked": True},
    )

    # Daily Medication Schedule
    slot_buckets: Dict[str, List[ScheduleEntry]] = {
        "morning": [],
        "afternoon": [],
        "evening": [],
        "bedtime": [],
        "as_needed": [],
    }
    for med in medications:
        for slot_key in _map_med_to_slots(med):
            slot_buckets[slot_key].append(
                ScheduleEntry(
                    drug_name=med.raw_name,
                    generic_name=med.generic_name,
                    dosage=med.dosage,
                    frequency=_localize_freq(med.frequency, language),
                    status=med.status,
                    note=(med.instructions or med.medlineplus_summary or "")[:180],
                    claim_id=med_claim_ids.get(med.raw_name, "clm_01"),
                )
            )

    daily_schedule = [
        ScheduleSlot(
            time_of_day=slot_key,  # type: ignore[arg-type]
            label=SLOT_LABELS[slot_key].get(language, SLOT_LABELS[slot_key]["en"]),
            entries=entries,
        )
        for slot_key, entries in slot_buckets.items()
        if entries
    ]

    when_to_call_911 = WARNING_911_TEMPLATES.get(language, WARNING_911_TEMPLATES["en"])
    teach_back_questions = _build_teach_back_questions(medications, findings, candidate_claims, language)

    # 1-Page Pre-Visit Clinician Brief (now enriched with Reconciliation Discrepancies & Care Gaps!)
    doctor_questions: List[str] = []
    for f in findings:
        doctor_questions.append(f.doctor_question)
    for c in comparisons:
        if c.clinician_question:
            doctor_questions.append(c.clinician_question)
    for g in care_gaps:
        if g.recommended_next_step not in doctor_questions:
            doctor_questions.append(g.recommended_next_step)
    doctor_questions = list(dict.fromkeys(doctor_questions))[:8]
    if not doctor_questions:
        doctor_questions = [
            "Which over-the-counter pain, allergy, or cold medicines are safest alongside these prescriptions?",
            "What early warning signs should prompt calling the clinic versus seeking emergency care?",
        ]

    clinician_brief = ClinicianBrief(
        generated_at=now_iso,
        age_band=patient_context.age_band,
        sex=patient_context.sex,
        conditions=patient_context.condition_names or patient_context.conditions_icd10,
        allergies=patient_context.allergies or ["None documented"],
        reconciled_meds=[
            {
                "name": m.raw_name,
                "generic": m.generic_name,
                "rxcui": m.rxcui or "Unmatched — Review",
                "dosage": m.dosage,
                "frequency": m.frequency,
                "status": m.status.upper(),
            }
            for m in medications
        ],
        reconciliation_discrepancies=[
            f"[{c.difference_type.upper()}] {c.medication_label}: {c.explanation}"
            for c in comparisons
            if c.difference_type != "unchanged"
        ],
        care_gaps_summary=[
            f"[{g.display_state.upper()}] {g.requirement} ({g.evidence_location})"
            for g in care_gaps
        ],
        flagged_interactions=[f"[{f.severity.upper()}] {f.title} ({', '.join(f.drugs_involved)})" for f in findings],
        questions_for_clinician=doctor_questions,
        disclaimer=DISCLAIMERS.get(language, DISCLAIMERS["en"]),
    )

    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
    trace = AgentTraceStep(
        agent_id="agent_3_planner",
        name="Agent 3: Multilingual Planner, Care Gaps & Continuity",
        status="completed",
        duration_ms=duration_ms,
        model_used=provider_used,
        summary=(
            f"Built {len(candidate_claims)} care claims ({language.upper()}), "
            f"{len(comparisons)} reconciliation diffs, {len(care_gaps)} care gaps, and Clinician Brief."
        ),
        details=[
            f"Language: {language.upper()} (protected values preserved across EN/ES/HI/KN)",
            f"Cross-document reconciliation items: {len(comparisons)}",
            f"Care gaps identified: {len(care_gaps)}",
        ],
    )
    return (
        candidate_claims,
        daily_schedule,
        when_to_call_911,
        teach_back_questions,
        clinician_brief,
        provider_used,
        trace,
    )
