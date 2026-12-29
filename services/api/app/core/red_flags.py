"""Deterministic Negation-Aware Multilingual Emergency Red-Flag Interceptor.

Executes BEFORE any generative AI call (<5ms) on active caregiver queries.
Handles EN / ES / HI critical clinical red flags and explicitly detects
clinical negations (e.g., 'denies chest pain', 'no shortness of breath',
'sin dolor de pecho', 'सीने में दर्द नहीं') to prevent false-alarm fatigue.
"""

from __future__ import annotations

import re
import time
from typing import Dict, List, Tuple

from app.models.schemas import LanguageCode, RedFlagResult

# High-severity symptom phrases grouped by clinical category across EN, ES, HI
RED_FLAG_LEXICON: List[Tuple[str, str, str, re.Pattern[str]]] = [
    # Cardiac / Acute Coronary
    (
        "chest_pain_tightness",
        "en",
        "Chest pain, pressure, or tightness",
        re.compile(
            r"\b(?:chest\s+(?:pain|tightness|pressure|heaviness|crushing|squeezing)|"
            r"crushing\s+chest|elephant\s+(?:sitting\s+)?on\s+(?:my|his|her|their)?\s*chest|"
            r"pain\s+spreading\s+to\s+(?:arm|jaw|back))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "chest_pain_es",
        "es",
        "Dolor u opresión en el pecho (Chest pain/tightness)",
        re.compile(
            r"\b(?:dolor(?:\s+fuerte)?\s+(?:en\s+el\s+|de\s+)pecho|opresi[oó]n\s+en\s+el\s+pecho|"
            r"presi[oó]n\s+en\s+el\s+pecho)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "chest_pain_hi",
        "hi",
        "सीने में दर्द या जकड़न (Chest pain/tightness)",
        re.compile(r"(?:सीने\s+में\s+(?:तेज\s+)?(?:दर्द|जकड़न|दबाव)|छाती\s+में\s+दर्द)"),
    ),
    (
        "chest_pain_kn",
        "kn",
        "ಎದೆ ನೋವು ಅಥವಾ ಬಿಗಿತ (Chest pain/tightness)",
        re.compile(r"(?:ಎದೆ(?:ಯಲ್ಲಿ)?\s+(?:ತೀವ್ರ\s+)?(?:ನೋವು|ಬಿಗಿತ|ಒತ್ತಡ))"),
    ),
    # Respiratory Distress / Hypoxia
    (
        "severe_dyspnea",
        "en",
        "Severe shortness of breath or inability to breathe",
        re.compile(
            r"\b(?:can(?:'|’)?t\s+(?:breathe|catch\s+(?:my|his|her|their)\s+breath)|"
            r"cannot\s+breathe|severe\s+shortness\s+of\s+breath|struggling\s+to\s+breathe|"
            r"gasping\s+for\s+air|blue\s+(?:lips|fingernails|face)|lips\s+turning\s+blue|"
            r"turning\s+blue)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "dyspnea_es",
        "es",
        "Dificultad severa para respirar / labios azules",
        re.compile(
            r"\b(?:no\s+puede\s+respirar|falta\s+(?:severa\s+)?de\s+aire|"
            r"le\s+cuesta\s+(?:mucho\s+)?respirar|labios\s+azules)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "dyspnea_hi",
        "hi",
        "सांस लेने में गंभीर तकलीफ (Severe breathing difficulty)",
        re.compile(r"(?:सांस\s+(?:नहीं\s+आ|लेने\s+में\s+(?:बहुत\s+)?(?:तकलीफ|दिक्कत)|फूल\s+रही)|होंठ\s+नीले)"),
    ),
    (
        "dyspnea_kn",
        "kn",
        "ಉಸಿರಾಡಲು ತೀವ್ರ ತೊಂದರೆ / ತುಟಿಗಳು ನೀಲಿ (Severe breathing difficulty)",
        re.compile(r"(?:ಉಸಿರಾಡಲು\s+(?:ತೀವ್ರ\s+)?(?:ತೊಂದರೆ|ಕಷ್ಟ)|ಉಸಿರು\s+ಗಟ್ಟುತ್ತಿದೆ|ತುಟಿಗಳು\s+ನೀಲಿ)"),
    ),
    # Stroke (FAST)
    (
        "stroke_fast",
        "en",
        "Stroke warning signs (face drooping, arm weakness, slurred speech)",
        re.compile(
            r"\b(?:face\s+drooping|facial\s+droop|slurred\s+speech|trouble\s+speaking|"
            r"sudden\s+(?:numbness|weakness)\s+(?:on\s+one\s+side|in\s+(?:arm|face|leg))|"
            r"can(?:'|’)?t\s+lift\s+(?:one\s+)?arm|sudden\s+confusion)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "stroke_es",
        "es",
        "Signos de derrame cerebral (cara caída, dificultad para hablar)",
        re.compile(
            r"\b(?:cara\s+ca[ií]da|habla\s+arrastrada|no\s+puede\s+hablar|"
            r"debilidad\s+repentina\s+en\s+un\s+brazo)\b",
            re.IGNORECASE,
        ),
    ),
    # Severe Bleeding / Anticoagulant Hemorrhage
    (
        "severe_bleeding",
        "en",
        "Uncontrolled or internal bleeding signs",
        re.compile(
            r"\b(?:coughing\s+up\s+blood|vomiting\s+blood|black\s+tarry\s+stools?|"
            r"blood\s+in\s+(?:stool|urine|vomit)|bleeding\s+(?:won(?:'|’)?t|will\s+not)\s+stop|"
            r"uncontrolled\s+bleeding|heavy\s+bleeding)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "bleeding_es",
        "es",
        "Sangrado grave o vómito con sangre",
        re.compile(r"\b(?:vomitando\s+sangre|sangrado\s+(?:abundante|que\s+no\s+para)|heces\s+negras)\b", re.IGNORECASE),
    ),
    # Syncope / Unresponsiveness / Seizure
    (
        "syncope_unresponsive",
        "en",
        "Fainting, unresponsiveness, seizure, or sudden dizziness with collapse",
        re.compile(
            r"\b(?:passed\s+out|unresponsive|won(?:'|’)?t\s+wake\s+up|will\s+not\s+wake\s+up|"
            r"having\s+a\s+seizure|seizures?|collapsed|fainted|sudden\s+(?:severe\s+)?dizziness|"
            r"feels?\s+faint\s+and\s+sweating)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "syncope_es",
        "es",
        "Desmayo, convulsión o falta de respuesta",
        re.compile(r"\b(?:se\s+desmay[oó]|no\s+responde|no\s+despierta|convulsiones?|mareo\s+repentino)\b", re.IGNORECASE),
    ),
    (
        "syncope_hi",
        "hi",
        "बेहोशी या अचानक चक्कर आना (Unresponsive / fainting)",
        re.compile(r"(?:बेहोश|होश\s+नहीं|अचानक\s+(?:तेज\s+)?चक्कर|दौरा\s+पड़ा)"),
    ),
    (
        "syncope_kn",
        "kn",
        "ಮೂರ್ಛೆ ಅಥವಾ ಹಠಾತ್ ತಲೆತಿರುಗುವಿಕೆ (Fainting / sudden dizziness)",
        re.compile(r"(?:ಮೂರ್ಛೆ|ಪ್ರಜ್ಞೆ\s+ತಪ್ಪಿದೆ|ಹಠಾತ್\s+(?:ತೀವ್ರ\s+)?ತಲೆತಿರುಗುವಿಕೆ)"),
    ),
    # Anaphylaxis / Airway Swelling
    (
        "anaphylaxis",
        "en",
        "Severe allergic reaction (throat or tongue swelling)",
        re.compile(
            r"\b(?:throat\s+(?:closing|swelling|swollen)|tongue\s+(?:swelling|swollen)|"
            r"swollen\s+(?:lips|tongue|throat)|anaphylaxis|hives\s+and\s+trouble\s+breathing)\b",
            re.IGNORECASE,
        ),
    ),
    # Severe Hypoglycemia
    (
        "severe_hypoglycemia",
        "en",
        "Severe low blood sugar with confusion or unresponsiveness",
        re.compile(
            r"\b(?:blood\s+sugar\s+(?:is\s+)?(?:under|below)\s*(?:5[0-4]|[1-4]\d)|"
            r"glucose\s+(?:is\s+)?(?:under|below)\s*(?:5[0-4]|[1-4]\d)|"
            r"shaking\s+sweating\s+and\s+confused)\b",
            re.IGNORECASE,
        ),
    ),
    # Acute Overdose
    (
        "overdose",
        "en",
        "Suspected accidental medication overdose",
        re.compile(
            r"\b(?:took\s+(?:too\s+many|double\s+dose\s+of\s+insulin|whole\s+bottle)|"
            r"accidental\s+overdose|swallowed\s+multiple\s+pills)\b",
            re.IGNORECASE,
        ),
    ),
]

# Pre-match negation markers (checked up to 45 chars BEFORE match)
PRE_NEGATION_PATTERNS = re.compile(
    r"(?:\b(?:no|not|denies|denied|without|never|negative\s+for|free\s+of|absent|resolved|"
    r"rules?\s+out|neither|nor|doesn(?:'|’)?t\s+have|does\s+not\s+have|has\s+no|haven(?:'|’)?t\s+had|"
    r"sin|niega|no\s+tiene|no\s+presenta|ning[uú]n)\b)",
    re.IGNORECASE,
)

# Post-match negation markers (Hindi/Kannada SOV grammar like 'सीने में दर्द नहीं है', 'ಎದೆ ನೋವು ಇಲ್ಲ')
POST_NEGATION_PATTERNS = re.compile(
    r"(?:नहीं|न\s+हो|ಇಲ್ಲ|ಇರುವುದಿಲ್ಲ|\b(?:resolved|gone|absent|ruled\s+out|was\s+negative|is\s+not\s+present)\b)",
    re.IGNORECASE,
)

# Conditional discharge instruction phrasing (e.g., "call 911 if chest pain occurs")
CONDITIONAL_INSTRUCTION_PATTERN = re.compile(
    r"\b(?:if\s+(?:you|patient|he|she|they)\s+(?:develop|experience|notice|have)|"
    r"call\s+911\s+if|seek\s+(?:emergency|immediate)\s+care\s+if|watch\s+for|warning\s+signs?\s+include)\b",
    re.IGNORECASE,
)

ESCALATION_COPY: Dict[str, Dict[str, object]] = {
    "en": {
        "headline": "EMERGENCY RED FLAG DETECTED — Seek Immediate Medical Help",
        "actions": [
            "Call 911 (or your local emergency number) right now — do not wait for an AI chatbot or try to drive yourself.",
            "Keep the patient seated or lying safely; do not give food, water, or unprescribed medications unless instructed by 911 dispatch.",
            "Gather the patient's current medication bottles and discharge packet for emergency responders.",
        ],
    },
    "es": {
        "headline": "ALERTA DE EMERGENCIA DETECTADA — Busque Ayuda Médica Inmediata",
        "actions": [
            "Llame al 911 (o a su número local de emergencias) ahora mismo — no espere respuestas de un chat ni conduzca usted mismo.",
            "Mantenga al paciente sentado o recostado de forma segura; no le dé medicamentos adicionales sin indicación del 911.",
            "Tenga a la mano los frascos de medicamentos actuales y la hoja de alta hospitalaria para los paramédicos.",
        ],
    },
    "hi": {
        "headline": "आपातकालीन चेतावनी (EMERGENCY RED FLAG) — तुरंत चिकित्सा सहायता लें",
        "actions": [
            "तुरंत 911 या स्थानीय आपातकालीन नंबर (भारत में 108/112) पर कॉल करें — किसी AI चैट का इंतजार न करें।",
            "रोगी को सुरक्षित रूप से बैठा या लिटा कर रखें; बिना डॉक्टर या आपातकालीन निर्देश के कोई नई दवा न दें।",
            "आपातकालीन टीम को दिखाने के लिए सभी वर्तमान दवाइयाँ और डिस्चार्ज पेपर साथ रखें।",
        ],
    },
    "kn": {
        "headline": "ತುರ್ತು ಎಚ್ಚರಿಕೆ (EMERGENCY RED FLAG) — ತಕ್ಷಣ ವೈದ್ಯಕೀಯ ಸಹಾಯ ಪಡೆಯಿರಿ",
        "actions": [
            "ತಕ್ಷಣ 911 ಅಥವಾ ಸ್ಥಳೀಯ ತುರ್ತು ಸಂಖ್ಯೆಗೆ (ಭಾರತದಲ್ಲಿ 108/112) ಕರೆ ಮಾಡಿ — AI ಚಾಟ್‌ಗಾಗಿ ಕಾಯಬೇಡಿ.",
            "ರೋಗಿಯನ್ನು ಸುರಕ್ಷಿತವಾಗಿ ಕುಳ್ಳಿರಿಸಿ ಅಥವಾ ಮಲಗಿಸಿ; ವೈದ್ಯರ ಸಲಹೆಯಿಲ್ಲದೆ ಹೊಸ ಔಷಧಿ ನೀಡಬೇಡಿ.",
            "ತುರ್ತು ವೈದ್ಯಕೀಯ ತಂಡಕ್ಕೆ ತೋರಿಸಲು ಎಲ್ಲಾ ಪ್ರಸ್ತುತ ಔಷಧಿ ಬಾಟಲಿಗಳು ಮತ್ತು ಡಿಸ್ಚಾರ್ಜ್ ಪತ್ರಗಳನ್ನು ಸಿದ್ಧವಾಗಿಡಿ.",
        ],
    },
}


def _is_negated_or_conditional(text: str, start: int, end: int) -> bool:
    """Inspect a tight window around the match for clinical negation or conditional discharge prose."""
    # Bound window to the current clause (stop at sentence boundaries)
    left_raw = text[max(0, start - 55):start]
    # Trim anything before the last sentence break
    left_clause = re.split(r"[.;!?\n]", left_raw)[-1]

    right_raw = text[end:min(len(text), end + 30)]
    right_clause = re.split(r"[.;!?\n]", right_raw)[0]

    # Guard: 'can't breathe' / 'no puede respirar' / 'सांस नहीं आ' contain internal 'not'/'no'/'नहीं'
    matched_slice = text[start:end].lower()
    if any(
        self_neg in matched_slice
        for self_neg in ("can't", "cannot", "won't", "will not", "no puede", "no responde", "no despierta", "नहीं")
    ):
        # Only check strong external negation BEFORE the clause (e.g. "denies that he cannot breathe")
        if re.search(r"\b(?:denies|denied|without|false|never)\b", left_clause, re.IGNORECASE):
            return True
        return False

    if PRE_NEGATION_PATTERNS.search(left_clause):
        return True
    if POST_NEGATION_PATTERNS.search(right_clause):
        return True
    if CONDITIONAL_INSTRUCTION_PATTERN.search(left_clause):
        return True
    return False


def check_emergency_red_flags(
    text: str,
    language: LanguageCode = "en",
    age_band: str = "unknown",
    active_meds: List[str] | None = None,
) -> RedFlagResult:
    """Run deterministic negation-aware red-flag detection BEFORE any LLM call."""
    t0 = time.perf_counter()
    matched_symptoms: List[str] = []
    negated_mentions: List[str] = []
    detected_lang = language

    if text:
        for _, lang_tag, label, pattern in RED_FLAG_LEXICON:
            for match in pattern.finditer(text):
                if _is_negated_or_conditional(text, match.start(), match.end()):
                    if label not in negated_mentions:
                        negated_mentions.append(label)
                else:
                    if label not in matched_symptoms:
                        matched_symptoms.append(label)
                    detected_lang = lang_tag

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    if not matched_symptoms:
        return RedFlagResult(
            is_emergency=False,
            urgency_level="none",
            matched_symptoms=[],
            negated_mentions=negated_mentions,
            detected_language=detected_lang,
            latency_ms=latency_ms,
        )

    copy_lang = language if language in ESCALATION_COPY else "en"
    copy = ESCALATION_COPY[copy_lang]
    meds_summary = ", ".join(active_meds[:6]) if active_meds else "See current medication list"
    symptoms_str = "; ".join(matched_symptoms)

    handoff_script = (
        f"EMERGENCY HANDOFF SCRIPT — Patient age band: {age_band}. "
        f"Active acute symptoms reported: {symptoms_str}. "
        f"Current medications on file: {meds_summary}. "
        f"Please advise immediately on emergency transport (911 / 108 / 112)."
    )

    return RedFlagResult(
        is_emergency=True,
        urgency_level="emergency_911",
        matched_symptoms=matched_symptoms,
        negated_mentions=negated_mentions,
        detected_language=detected_lang,
        latency_ms=latency_ms,
        headline=str(copy["headline"]),
        immediate_actions=list(copy["actions"]),
        clinician_handoff_script=handoff_script,
        crisis_numbers=[
            {"region": "US / Canada Emergency", "number": "911"},
            {"region": "India Emergency Ambulance", "number": "108 / 112"},
            {"region": "US Poison Control (24/7)", "number": "1-800-222-1222"},
            {"region": "US Crisis Lifeline", "number": "988"},
        ],
    )
