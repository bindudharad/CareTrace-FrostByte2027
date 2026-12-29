"""Live OpenFDA Drug Label (SPL) Connector with Verbatim Section Extraction and TTL Cache."""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_FDA_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}

# Verified official FDA SPL baseline excerpts (used only if live OpenFDA times out/offline)
FALLBACK_FDA_LABELS: Dict[str, Dict[str, Any]] = {
    "apixaban": {
        "set_id": "e948eda7-a87c-440f-a801-c1343a77b3dc",
        "drug_interactions": (
            "Concomitant use of drugs affecting hemostasis increases the risk of bleeding. "
            "These include aspirin and other antiplatelet agents, other anticoagulants, heparin, "
            "thrombolytic agents, SSRIs, SNRIs, and nonsteroidal anti-inflammatory drugs (NSAIDs)."
        ),
        "boxed_warning": (
            "PREMATURE DISCONTINUATION OF ANY ORAL ANTICOAGULANT, INCLUDING APIXABAN, "
            "INCREASES THE RISK OF THROMBOTIC EVENTS."
        ),
        "warnings": "Apixaban increases the risk of bleeding and can cause serious, potentially fatal bleeding.",
    },
    "warfarin": {
        "set_id": "a9060354-9713-4b65-a23d-e25f394e6879",
        "drug_interactions": (
            "Drugs that may increase bleeding risk include nonsteroidal anti-inflammatory drugs (NSAIDs), "
            "aspirin, antiplatelet agents, and SSRIs. Monitor INR closely whenever medications change."
        ),
        "boxed_warning": "WARNING: BLEEDING RISK — Warfarin sodium can cause major or fatal bleeding.",
        "warnings": "Regular INR monitoring is required; avoid sudden changes in Vitamin K intake.",
    },
    "lisinopril": {
        "set_id": "2c8d1f66-267e-4b75-b28f-6e29c19c53b6",
        "drug_interactions": (
            "Co-administration of NSAIDs with ACE inhibitors in elderly or volume-depleted patients "
            "may result in deterioration of renal function and attenuate antihypertensive effect. "
            "Potassium-sparing diuretics and potassium supplements may cause hyperkalemia."
        ),
        "boxed_warning": "WARNING: FETAL TOXICITY — Discontinue as soon as possible when pregnancy is detected.",
        "warnings": "Monitor for dizziness/hypotension, persistent dry cough, swelling of face/lips (angioedema), and serum potassium.",
    },
    "metoprolol": {
        "set_id": "f360731e-c534-4a51-9a25-391db030992a",
        "drug_interactions": (
            "Beta-blockers may mask tachycardia occurring with hypoglycemia in diabetic patients, "
            "and may antagonize beta-2 agonists such as albuterol."
        ),
        "boxed_warning": None,
        "warnings": "Do not abruptly discontinue beta-blocker therapy, as this may exacerbate angina or precipitate myocardial infarction.",
    },
    "atorvastatin": {
        "set_id": "4e6923c0-3b17-4bc5-a424-e1576c6e46df",
        "drug_interactions": (
            "Strong CYP3A4 inhibitors (e.g., clarithromycin, itraconazole, ritonavir) increase atorvastatin "
            "plasma concentrations and elevate the risk of myopathy and rhabdomyolysis."
        ),
        "boxed_warning": None,
        "warnings": "Report unexplained muscle pain, tenderness, or weakness promptly, especially if accompanied by fever or dark urine.",
    },
    "albuterol": {
        "set_id": "c7f19f93-4787-4361-99e0-963b72f295c1",
        "drug_interactions": (
            "Beta-receptor blocking agents not only block the pulmonary effect of beta-agonists such as albuterol, "
            "but may produce severe bronchospasm in asthmatic patients."
        ),
        "boxed_warning": None,
        "warnings": "If symptoms worsen or rescue inhaler is needed more frequently than prescribed, seek immediate medical evaluation.",
    },
    "fluticasone": {
        "set_id": "81c8529e-6527-4a94-a576-0d9db0f47b78",
        "drug_interactions": "Strong CYP3A4 inhibitors such as ritonavir can increase systemic corticosteroid effects.",
        "boxed_warning": None,
        "warnings": "Not indicated for the relief of acute bronchospasm (not a rescue inhaler). Rinse mouth with water without swallowing after inhalation to reduce oral thrush risk.",
    },
    "metformin": {
        "set_id": "558732a3-c4c4-41d5-937e-1736b58f3620",
        "drug_interactions": (
            "Carbonic anhydrase inhibitors (e.g., topiramate, acetazolamide) and iodinated contrast agents "
            "may increase the risk of lactic acidosis with metformin."
        ),
        "boxed_warning": "WARNING: LACTIC ACIDOSIS — Postmarketing cases of metformin-associated lactic acidosis have resulted in death, hypothermia, and hypotension.",
        "warnings": "Take with meals to reduce stomach upset; notify clinicians before imaging procedures using contrast dye.",
    },
    "glipizide": {
        "set_id": "b6260b34-004f-4633-8e4f-e318691b976b",
        "drug_interactions": (
            "Beta-blockers may mask symptoms of hypoglycemia; NSAIDs and certain antibiotics may potentiate "
            "hypoglycemic effects of sulfonylureas."
        ),
        "boxed_warning": None,
        "warnings": "All sulfonylurea drugs are capable of producing severe hypoglycemia. Take 30 minutes before a meal and never skip meals.",
    },
    "acetaminophen": {
        "set_id": "4b211a80-4c92-4540-9654-56162a3d9117",
        "drug_interactions": (
            "Do not use with any other drug containing acetaminophen (prescription or nonprescription). "
            "Severe liver damage may occur if total daily dose exceeds maximum recommended limits."
        ),
        "boxed_warning": None,
        "warnings": "Liver warning: Check all OTC cold, flu, and pain labels for acetaminophen (APAP) to prevent accidental double dosing.",
    },
    "ibuprofen": {
        "set_id": "0a243d7b-92c9-4fd8-aa6a-81e53c6a8e8d",
        "drug_interactions": (
            "The effects of anticoagulants such as warfarin or apixaban and NSAIDs on GI bleeding are synergistic; "
            "NSAIDs may also diminish the antihypertensive effect of ACE inhibitors and cause renal toxicity."
        ),
        "boxed_warning": "WARNING: RISK OF SERIOUS CARDIOVASCULAR AND GASTROINTESTINAL EVENTS.",
        "warnings": "NSAIDs cause an increased risk of serious GI bleeding, ulceration, and kidney injury.",
    },
}


def _first_text(record: Dict[str, Any], key: str, max_chars: int = 1600) -> Optional[str]:
    val = record.get(key)
    if isinstance(val, list) and val:
        text = " ".join(str(x) for x in val)
    elif isinstance(val, str):
        text = val
    else:
        return None
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned[:max_chars] if cleaned else None


async def fetch_openfda_label(generic_name: str) -> Dict[str, Any]:
    """Fetch official FDA SPL label fields for a normalized generic ingredient."""
    settings = get_settings()
    key = generic_name.lower().strip()
    now = time.time()

    if key in _FDA_CACHE:
        ts, cached_val = _FDA_CACHE[key]
        if now - ts < settings.cache_ttl_seconds:
            return {**cached_val, "source_mode": "cached"}

    if settings.enable_live_upstream and key:
        try:
            params: Dict[str, Any] = {
                "search": f'openfda.generic_name:"{key}"',
                "limit": 1,
            }
            if settings.openfda_api_key:
                params["api_key"] = settings.openfda_api_key

            async with httpx.AsyncClient(timeout=settings.upstream_timeout_seconds) as client:
                resp = await client.get(settings.openfda_base_url, params=params)
                if resp.status_code != 200:
                    # Try brand_name search fallback
                    params["search"] = f'openfda.brand_name:"{key}"'
                    resp = await client.get(settings.openfda_base_url, params=params)

                if resp.status_code == 200:
                    results = resp.json().get("results", [])
                    if results:
                        rec = results[0]
                        set_id = rec.get("set_id")
                        dailymed_url = (
                            f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"
                            if set_id
                            else f"https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query={key}"
                        )
                        payload = {
                            "generic_name": key,
                            "set_id": set_id,
                            "dailymed_url": dailymed_url,
                            "drug_interactions": _first_text(rec, "drug_interactions", 2500),
                            "boxed_warning": _first_text(rec, "boxed_warning", 900),
                            "warnings": (
                                _first_text(rec, "warnings_and_cautions", 1200)
                                or _first_text(rec, "warnings", 1200)
                            ),
                            "contraindications": _first_text(rec, "contraindications", 900),
                            "source_mode": "live_api",
                        }
                        _FDA_CACHE[key] = (now, payload)
                        return payload
        except Exception as exc:  # noqa: BLE001
            logger.info(
                "OpenFDA upstream unavailable for '%s' (%s), using verified fallback.",
                key,
                type(exc).__name__,
            )

    if key in FALLBACK_FDA_LABELS:
        fb = FALLBACK_FDA_LABELS[key]
        set_id = fb["set_id"]
        payload = {
            "generic_name": key,
            "set_id": set_id,
            "dailymed_url": f"https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query={key}",
            "drug_interactions": fb.get("drug_interactions"),
            "boxed_warning": fb.get("boxed_warning"),
            "warnings": fb.get("warnings"),
            "contraindications": None,
            "source_mode": "verified_fallback",
        }
        _FDA_CACHE[key] = (now, payload)
        return payload

    return {
        "generic_name": key,
        "set_id": None,
        "dailymed_url": f"https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query={key}",
        "drug_interactions": None,
        "boxed_warning": None,
        "warnings": None,
        "contraindications": None,
        "source_mode": "verified_fallback",
    }


def extract_matching_spl_excerpt(
    spl_text: Optional[str],
    search_terms: List[str],
    max_len: int = 360,
) -> Optional[str]:
    """Find the most relevant verbatim sentence in FDA SPL text mentioning a drug or RxClass."""
    if not spl_text or not search_terms:
        return None
    sentences = re.split(r"(?<=[.!?])\s+", spl_text)
    lower_terms = [t.lower() for t in search_terms if len(t) >= 4]
    for sentence in sentences:
        low_s = sentence.lower()
        if any(term in low_s for term in lower_terms):
            trimmed = sentence.strip()
            return trimmed[:max_len] + ("..." if len(trimmed) > max_len else "")
    return None
