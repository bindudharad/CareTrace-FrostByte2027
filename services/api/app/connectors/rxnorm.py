"""Live NIH RxNorm & RxClass connector with multi-ingredient OTC decomposition and TTL cache.

NOTE: NLM discontinued /REST/interaction/ in Jan 2024. CareTrace uses active
RxNorm normalization (rxcui + active ingredients) and RxClass (pharmacologic
classes) combined with Tier A duplicate-ingredient and Tier B ONC DDI rules.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Curated verified baseline map (handles multi-ingredient OTC combos & instant offline fallback)
KNOWN_DRUG_KNOWLEDGE: Dict[str, Dict[str, Any]] = {
    "eliquis": {
        "generic_name": "apixaban",
        "rxcui": "1364430",
        "active_ingredients": ["apixaban"],
        "drug_classes": ["anticoagulant", "factor xa inhibitor"],
    },
    "apixaban": {
        "generic_name": "apixaban",
        "rxcui": "1364430",
        "active_ingredients": ["apixaban"],
        "drug_classes": ["anticoagulant", "factor xa inhibitor"],
    },
    "warfarin": {
        "generic_name": "warfarin",
        "rxcui": "11289",
        "active_ingredients": ["warfarin"],
        "drug_classes": ["anticoagulant", "vitamin k antagonist"],
    },
    "coumadin": {
        "generic_name": "warfarin",
        "rxcui": "11289",
        "active_ingredients": ["warfarin"],
        "drug_classes": ["anticoagulant", "vitamin k antagonist"],
    },
    "xarelto": {
        "generic_name": "rivaroxaban",
        "rxcui": "1114195",
        "active_ingredients": ["rivaroxaban"],
        "drug_classes": ["anticoagulant", "factor xa inhibitor"],
    },
    "rivaroxaban": {
        "generic_name": "rivaroxaban",
        "rxcui": "1114195",
        "active_ingredients": ["rivaroxaban"],
        "drug_classes": ["anticoagulant", "factor xa inhibitor"],
    },
    "advil": {
        "generic_name": "ibuprofen",
        "rxcui": "5640",
        "active_ingredients": ["ibuprofen"],
        "drug_classes": ["nonsteroidal anti-inflammatory drug", "nsaid"],
    },
    "motrin": {
        "generic_name": "ibuprofen",
        "rxcui": "5640",
        "active_ingredients": ["ibuprofen"],
        "drug_classes": ["nonsteroidal anti-inflammatory drug", "nsaid"],
    },
    "ibuprofen": {
        "generic_name": "ibuprofen",
        "rxcui": "5640",
        "active_ingredients": ["ibuprofen"],
        "drug_classes": ["nonsteroidal anti-inflammatory drug", "nsaid"],
    },
    "aleve": {
        "generic_name": "naproxen",
        "rxcui": "7258",
        "active_ingredients": ["naproxen"],
        "drug_classes": ["nonsteroidal anti-inflammatory drug", "nsaid"],
    },
    "naproxen": {
        "generic_name": "naproxen",
        "rxcui": "7258",
        "active_ingredients": ["naproxen"],
        "drug_classes": ["nonsteroidal anti-inflammatory drug", "nsaid"],
    },
    "aspirin": {
        "generic_name": "aspirin",
        "rxcui": "1191",
        "active_ingredients": ["aspirin"],
        "drug_classes": ["nonsteroidal anti-inflammatory drug", "nsaid", "salicylate", "antiplatelet"],
    },
    "pepto-bismol": {
        "generic_name": "bismuth subsalicylate",
        "rxcui": "1598",
        "active_ingredients": ["bismuth subsalicylate"],
        "drug_classes": ["salicylate", "antidiarrheal"],
    },
    "tylenol": {
        "generic_name": "acetaminophen",
        "rxcui": "161",
        "active_ingredients": ["acetaminophen"],
        "drug_classes": ["analgesic", "antipyretic"],
    },
    "acetaminophen": {
        "generic_name": "acetaminophen",
        "rxcui": "161",
        "active_ingredients": ["acetaminophen"],
        "drug_classes": ["analgesic", "antipyretic"],
    },
    "paracetamol": {
        "generic_name": "acetaminophen",
        "rxcui": "161",
        "active_ingredients": ["acetaminophen"],
        "drug_classes": ["analgesic", "antipyretic"],
    },
    "nyquil": {
        "generic_name": "acetaminophen / dextromethorphan / doxylamine / phenylephrine",
        "rxcui": "1093065",
        "active_ingredients": ["acetaminophen", "dextromethorphan", "doxylamine", "phenylephrine"],
        "drug_classes": ["analgesic", "antihistamine", "alpha-adrenergic agonist", "decongestant"],
    },
    "dayquil": {
        "generic_name": "acetaminophen / dextromethorphan / phenylephrine",
        "rxcui": "1043400",
        "active_ingredients": ["acetaminophen", "dextromethorphan", "phenylephrine"],
        "drug_classes": ["analgesic", "alpha-adrenergic agonist", "decongestant"],
    },
    "excedrin": {
        "generic_name": "acetaminophen / aspirin / caffeine",
        "rxcui": "217020",
        "active_ingredients": ["acetaminophen", "aspirin", "caffeine"],
        "drug_classes": ["analgesic", "nonsteroidal anti-inflammatory drug", "nsaid", "salicylate"],
    },
    "percocet": {
        "generic_name": "oxycodone / acetaminophen",
        "rxcui": "1049221",
        "active_ingredients": ["oxycodone", "acetaminophen"],
        "drug_classes": ["opioid agonist", "analgesic"],
    },
    "sudafed": {
        "generic_name": "pseudoephedrine",
        "rxcui": "8896",
        "active_ingredients": ["pseudoephedrine"],
        "drug_classes": ["alpha-adrenergic agonist", "decongestant"],
    },
    "lisinopril": {
        "generic_name": "lisinopril",
        "rxcui": "29046",
        "active_ingredients": ["lisinopril"],
        "drug_classes": ["angiotensin converting enzyme inhibitor", "antihypertensive"],
    },
    "losartan": {
        "generic_name": "losartan",
        "rxcui": "52175",
        "active_ingredients": ["losartan"],
        "drug_classes": ["angiotensin 2 receptor blocker", "antihypertensive"],
    },
    "metoprolol": {
        "generic_name": "metoprolol",
        "rxcui": "6918",
        "active_ingredients": ["metoprolol"],
        "drug_classes": ["beta-adrenergic blocker", "antihypertensive"],
    },
    "propranolol": {
        "generic_name": "propranolol",
        "rxcui": "8787",
        "active_ingredients": ["propranolol"],
        "drug_classes": ["beta-adrenergic blocker", "antihypertensive"],
    },
    "atorvastatin": {
        "generic_name": "atorvastatin",
        "rxcui": "83367",
        "active_ingredients": ["atorvastatin"],
        "drug_classes": ["hmg-coa reductase inhibitor", "statin"],
    },
    "lipitor": {
        "generic_name": "atorvastatin",
        "rxcui": "83367",
        "active_ingredients": ["atorvastatin"],
        "drug_classes": ["hmg-coa reductase inhibitor", "statin"],
    },
    "simvastatin": {
        "generic_name": "simvastatin",
        "rxcui": "36567",
        "active_ingredients": ["simvastatin"],
        "drug_classes": ["hmg-coa reductase inhibitor", "statin"],
    },
    "spironolactone": {
        "generic_name": "spironolactone",
        "rxcui": "9997",
        "active_ingredients": ["spironolactone"],
        "drug_classes": ["potassium-sparing diuretic", "aldosterone antagonist"],
    },
    "albuterol": {
        "generic_name": "albuterol",
        "rxcui": "435",
        "active_ingredients": ["albuterol"],
        "drug_classes": ["beta2-adrenergic agonist", "bronchodilator"],
    },
    "ventolin": {
        "generic_name": "albuterol",
        "rxcui": "435",
        "active_ingredients": ["albuterol"],
        "drug_classes": ["beta2-adrenergic agonist", "bronchodilator"],
    },
    "fluticasone": {
        "generic_name": "fluticasone",
        "rxcui": "41126",
        "active_ingredients": ["fluticasone"],
        "drug_classes": ["corticosteroid", "inhaled steroid"],
    },
    "flovent": {
        "generic_name": "fluticasone",
        "rxcui": "41126",
        "active_ingredients": ["fluticasone"],
        "drug_classes": ["corticosteroid", "inhaled steroid"],
    },
    "metformin": {
        "generic_name": "metformin",
        "rxcui": "6809",
        "active_ingredients": ["metformin"],
        "drug_classes": ["biguanide", "antidiabetic"],
    },
    "glipizide": {
        "generic_name": "glipizide",
        "rxcui": "4821",
        "active_ingredients": ["glipizide"],
        "drug_classes": ["sulfonylurea", "antidiabetic"],
    },
    "insulin glargine": {
        "generic_name": "insulin glargine",
        "rxcui": "274783",
        "active_ingredients": ["insulin glargine"],
        "drug_classes": ["insulin", "antidiabetic"],
    },
    "clopidogrel": {
        "generic_name": "clopidogrel",
        "rxcui": "32968",
        "active_ingredients": ["clopidogrel"],
        "drug_classes": ["p2y12 platelet inhibitor", "antiplatelet"],
    },
    "plavix": {
        "generic_name": "clopidogrel",
        "rxcui": "32968",
        "active_ingredients": ["clopidogrel"],
        "drug_classes": ["p2y12 platelet inhibitor", "antiplatelet"],
    },
    "sertraline": {
        "generic_name": "sertraline",
        "rxcui": "36437",
        "active_ingredients": ["sertraline"],
        "drug_classes": ["selective serotonin reuptake inhibitor", "ssri"],
    },
    "clarithromycin": {
        "generic_name": "clarithromycin",
        "rxcui": "21212",
        "active_ingredients": ["clarithromycin"],
        "drug_classes": ["macrolide", "cyp3a4 inhibitor"],
    },
    "paxlovid": {
        "generic_name": "nirmatrelvir / ritonavir",
        "rxcui": "2587899",
        "active_ingredients": ["nirmatrelvir", "ritonavir"],
        "drug_classes": ["cyp3a4 inhibitor", "antiviral"],
    },
    "oxycodone": {
        "generic_name": "oxycodone",
        "rxcui": "7804",
        "active_ingredients": ["oxycodone"],
        "drug_classes": ["opioid agonist"],
    },
    "alprazolam": {
        "generic_name": "alprazolam",
        "rxcui": "596",
        "active_ingredients": ["alprazolam"],
        "drug_classes": ["benzodiazepine", "central nervous system depressant"],
    },
    "xanax": {
        "generic_name": "alprazolam",
        "rxcui": "596",
        "active_ingredients": ["alprazolam"],
        "drug_classes": ["benzodiazepine", "central nervous system depressant"],
    },
    "lorazepam": {
        "generic_name": "lorazepam",
        "rxcui": "6470",
        "active_ingredients": ["lorazepam"],
        "drug_classes": ["benzodiazepine", "central nervous system depressant"],
    },
    "cetirizine": {
        "generic_name": "cetirizine",
        "rxcui": "20610",
        "active_ingredients": ["cetirizine"],
        "drug_classes": ["antihistamine"],
    },
    "amoxicillin": {
        "generic_name": "amoxicillin",
        "rxcui": "723",
        "active_ingredients": ["amoxicillin"],
        "drug_classes": ["penicillin antibiotic"],
    },
    "topiramate": {
        "generic_name": "topiramate",
        "rxcui": "38404",
        "active_ingredients": ["topiramate"],
        "drug_classes": ["carbonic anhydrase inhibitor", "anticonvulsant"],
    },
}

# Simple TTL in-memory cache: key -> (timestamp, value)
_RX_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def _clean_drug_term(raw_name: str) -> str:
    """Strip dosages, units, and dosage forms to isolate core drug name."""
    cleaned = raw_name.lower()
    # Remove strength/units like '5 mg', '44 mcg', '1000mg', 'hfa', 'er', 'xr'
    cleaned = re.sub(
        r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|units?|%|puffs?|tablets?|caps?(?:ules?)?)\b",
        " ",
        cleaned,
    )
    cleaned = re.sub(
        r"\b(?:tablet|capsule|oral|inhaler|hfa|er|xr|sr|dr|xl|extra\s+strength|"
        r"children(?:'s)?|severe|cold\s*&?\s*flu|liquid|suspension|chewable|pm|am)\b",
        " ",
        cleaned,
    )
    cleaned = re.sub(r"[^a-z0-9\s-]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _lookup_baseline(raw_name: str, cleaned: str) -> Optional[Dict[str, Any]]:
    raw_lower = raw_name.lower()
    for key, info in KNOWN_DRUG_KNOWLEDGE.items():
        if key == cleaned or re.search(rf"\b{re.escape(key)}\b", raw_lower):
            return dict(info)
    return None


async def normalize_drug_rxnorm(raw_name: str) -> Dict[str, Any]:
    """Normalize a raw drug name using live NIH RxNorm + RxClass with verified fallback."""
    settings = get_settings()
    cleaned = _clean_drug_term(raw_name)
    cache_key = cleaned or raw_name.lower().strip()

    now = time.time()
    if cache_key in _RX_CACHE:
        ts, cached_val = _RX_CACHE[cache_key]
        if now - ts < settings.cache_ttl_seconds:
            result = dict(cached_val)
            result["source_mode"] = "cached"
            return result

    baseline = _lookup_baseline(raw_name, cleaned)

    # Multi-ingredient OTC combos (like NyQuil/Excedrin/Percocet) preserve all active ingredients
    if baseline and len(baseline.get("active_ingredients", [])) > 1:
        result = {**baseline, "source_mode": "verified_fallback"}
        _RX_CACHE[cache_key] = (now, result)
        return result

    if settings.enable_live_upstream and cleaned:
        try:
            async with httpx.AsyncClient(timeout=settings.upstream_timeout_seconds) as client:
                # Step 1: Resolve RxCUI (exact -> approximate fallback)
                query_term = baseline["generic_name"] if baseline else cleaned
                rxcui_resp = await client.get(
                    f"{settings.rxnorm_base_url}/rxcui.json",
                    params={"name": query_term, "search": 1},
                )
                rxcui: Optional[str] = None
                if rxcui_resp.status_code == 200:
                    ids = rxcui_resp.json().get("idGroup", {}).get("rxnormId", [])
                    if ids:
                        rxcui = str(ids[0])

                if not rxcui:
                    approx_resp = await client.get(
                        f"{settings.rxnorm_base_url}/approximateTerm.json",
                        params={"term": query_term, "maxEntries": 1},
                    )
                    if approx_resp.status_code == 200:
                        candidates = approx_resp.json().get("approximateGroup", {}).get("candidate", [])
                        if candidates:
                            rxcui = str(candidates[0].get("rxcui"))

                if rxcui:
                    # Step 2: Fetch Active Ingredients (tty=IN) + RxClass (EPC) concurrently
                    rel_resp = await client.get(
                        f"{settings.rxnorm_base_url}/rxcui/{rxcui}/related.json",
                        params={"tty": "IN"},
                    )
                    cls_resp = await client.get(
                        f"{settings.rxnorm_base_url}/rxclass/class/byRxcui.json",
                        params={"rxcui": rxcui, "relaSource": "DAILYMED"},
                    )

                    ingredients: List[str] = []
                    if rel_resp.status_code == 200:
                        for grp in rel_resp.json().get("relatedGroup", {}).get("conceptGroup", []):
                            for prop in grp.get("conceptProperties", []) or []:
                                name_val = prop.get("name", "").strip().lower()
                                if name_val and name_val not in ingredients:
                                    ingredients.append(name_val)

                    classes: List[str] = []
                    if cls_resp.status_code == 200:
                        for item in (
                            cls_resp.json()
                            .get("rxclassDrugInfoList", {})
                            .get("rxclassDrugInfo", [])
                        ):
                            cname = (
                                item.get("rxclassMinConceptItem", {})
                                .get("className", "")
                                .strip()
                                .lower()
                            )
                            if cname and cname not in classes:
                                classes.append(cname)

                    # Merge with verified baseline classes so ONC rule matching stays 100% consistent
                    if baseline:
                        for c in baseline["drug_classes"]:
                            if c not in classes:
                                classes.append(c)
                        if not ingredients:
                            ingredients = list(baseline["active_ingredients"])

                    generic_name = (
                        ingredients[0]
                        if len(ingredients) == 1
                        else (baseline["generic_name"] if baseline else query_term)
                    )
                    result = {
                        "generic_name": generic_name,
                        "rxcui": rxcui,
                        "active_ingredients": ingredients or [generic_name],
                        "drug_classes": classes[:8],
                        "source_mode": "live_api",
                    }
                    _RX_CACHE[cache_key] = (now, result)
                    return result
        except Exception as exc:  # noqa: BLE001
            logger.info("RxNorm upstream unavailable for '%s', using verified fallback: %s", raw_name, exc)

    if baseline:
        result = {**baseline, "source_mode": "verified_fallback"}
        _RX_CACHE[cache_key] = (now, result)
        return result

    return {
        "generic_name": cleaned or raw_name.lower(),
        "rxcui": None,
        "active_ingredients": [cleaned or raw_name.lower()],
        "drug_classes": [],
        "source_mode": "verified_fallback",
    }
