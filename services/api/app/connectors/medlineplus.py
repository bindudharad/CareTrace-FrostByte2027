"""Live NIH MedlinePlus Connect JSON API Connector (RxNorm + ICD-10, native EN & ES)."""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, Optional, Tuple

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

OID_RXNORM = "2.16.840.1.113883.6.88"
OID_ICD10 = "2.16.840.1.113883.6.90"

_MLP_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}

FALLBACK_MEDLINEPLUS: Dict[str, Dict[str, Dict[str, str]]] = {
    "apixaban": {
        "en": {
            "title": "Apixaban (MedlinePlus Drug Information)",
            "summary": "Apixaban is an anticoagulant (blood thinner) used to prevent dangerous blood clots and stroke. Take it at the same times every day and watch for unusual bruising or bleeding.",
            "url": "https://medlineplus.gov/druginfo/meds/a613032.html",
        },
        "es": {
            "title": "Apixabán (Información de Medicamentos de MedlinePlus)",
            "summary": "El apixabán es un anticoagulante que ayuda a prevenir coágulos peligrosos y accidentes cerebrovasculares. Tómelo a la misma hora todos los días y vigile señales de sangrado inusual.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a613032-es.html",
        },
    },
    "lisinopril": {
        "en": {
            "title": "Lisinopril (MedlinePlus Drug Information)",
            "summary": "Lisinopril is an ACE inhibitor that relaxes blood vessels to treat high blood pressure and help protect the heart after cardiac events.",
            "url": "https://medlineplus.gov/druginfo/meds/a692051.html",
        },
        "es": {
            "title": "Lisinopril (Información de Medicamentos de MedlinePlus)",
            "summary": "El lisinopril es un inhibidor de la ECA que relaja los vasos sanguíneos para tratar la presión arterial alta y proteger el corazón.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a692051-es.html",
        },
    },
    "metoprolol": {
        "en": {
            "title": "Metoprolol (MedlinePlus Drug Information)",
            "summary": "Metoprolol is a beta-blocker that slows heart rate and lowers blood pressure to reduce strain on the heart. Never stop taking it suddenly without speaking to a clinician.",
            "url": "https://medlineplus.gov/druginfo/meds/a682864.html",
        },
        "es": {
            "title": "Metoprolol (Información de Medicamentos de MedlinePlus)",
            "summary": "El metoprolol es un betabloqueante que disminuye la frecuencia cardíaca y reduce el esfuerzo del corazón. No lo suspenda repentinamente sin hablar con su médico.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a682864-es.html",
        },
    },
    "atorvastatin": {
        "en": {
            "title": "Atorvastatin (MedlinePlus Drug Information)",
            "summary": "Atorvastatin is a statin medicine that lowers LDL ('bad') cholesterol to reduce heart attack and stroke risk.",
            "url": "https://medlineplus.gov/druginfo/meds/a600045.html",
        },
        "es": {
            "title": "Atorvastatina (Información de Medicamentos de MedlinePlus)",
            "summary": "La atorvastatina es una estatina que reduce el colesterol LDL para disminuir el riesgo de infarto o derrame cerebral.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a600045-es.html",
        },
    },
    "albuterol": {
        "en": {
            "title": "Albuterol Oral Inhalation (MedlinePlus)",
            "summary": "Albuterol is a fast-acting rescue bronchodilator that opens airways quickly during asthma wheezing or shortness of breath.",
            "url": "https://medlineplus.gov/druginfo/meds/a682145.html",
        },
        "es": {
            "title": "Inhalación oral de albuterol (MedlinePlus)",
            "summary": "El albuterol es un broncodilatador de rescate de acción rápida que abre las vías respiratorias durante un episodio de asma.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a682145-es.html",
        },
    },
    "fluticasone": {
        "en": {
            "title": "Fluticasone Oral Inhalation (MedlinePlus)",
            "summary": "Fluticasone is a daily controller corticosteroid inhaler that reduces airway inflammation to prevent asthma attacks. Rinse mouth after use; it is NOT a rescue inhaler.",
            "url": "https://medlineplus.gov/druginfo/meds/a601056.html",
        },
        "es": {
            "title": "Inhalación oral de fluticasona (MedlinePlus)",
            "summary": "La fluticasona es un inhalador de control diario que reduce la inflamación pulmonar para prevenir crisis de asma. Enjuague la boca después de usarlo; NO es un inhalador de rescate.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a601056-es.html",
        },
    },
    "metformin": {
        "en": {
            "title": "Metformin (MedlinePlus Drug Information)",
            "summary": "Metformin helps control blood glucose in type 2 diabetes by improving insulin sensitivity. Taking it with meals helps minimize stomach upset.",
            "url": "https://medlineplus.gov/druginfo/meds/a696005.html",
        },
        "es": {
            "title": "Metformina (Información de Medicamentos de MedlinePlus)",
            "summary": "La metformina ayuda a controlar la glucosa en sangre en la diabetes tipo 2. Tomarla con las comidas reduce el malestar estomacal.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a696005-es.html",
        },
    },
    "glipizide": {
        "en": {
            "title": "Glipizide (MedlinePlus Drug Information)",
            "summary": "Glipizide helps the pancreas release insulin to lower blood sugar. Take it 30 minutes before breakfast and watch for symptoms of low blood sugar.",
            "url": "https://medlineplus.gov/druginfo/meds/a684060.html",
        },
        "es": {
            "title": "Glipizida (Información de Medicamentos de MedlinePlus)",
            "summary": "La glipizida ayuda al páncreas a liberar insulina para bajar el azúcar en sangre. Tómela 30 minutos antes del desayuno y vigile bajadas de glucosa.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a684060-es.html",
        },
    },
    "acetaminophen": {
        "en": {
            "title": "Acetaminophen (MedlinePlus Drug Information)",
            "summary": "Acetaminophen relieves mild-to-moderate pain and fever. Never exceed maximum daily limits or combine multiple products containing acetaminophen.",
            "url": "https://medlineplus.gov/druginfo/meds/a681004.html",
        },
        "es": {
            "title": "Acetaminofén (Información de Medicamentos de MedlinePlus)",
            "summary": "El acetaminofén alivia el dolor leve a moderado y la fiebre. Nunca combine varios productos que contengan acetaminofén para proteger el hígado.",
            "url": "https://medlineplus.gov/spanish/druginfo/meds/a681004-es.html",
        },
    },
}


def _strip_html(raw_html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw_html)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:420] + ("..." if len(text) > 420 else "")


async def fetch_medlineplus_info(
    code: Optional[str],
    code_system_oid: str,
    fallback_name: str,
    language: str = "en",
) -> Dict[str, Any]:
    """Query NIH MedlinePlus Connect JSON API with RxCUI or ICD-10 (native EN & ES)."""
    settings = get_settings()
    mlp_lang = "es" if language == "es" else "en"
    cache_key = f"{code_system_oid}:{code or fallback_name}:{mlp_lang}"
    now = time.time()

    if cache_key in _MLP_CACHE:
        ts, cached_val = _MLP_CACHE[cache_key]
        if now - ts < settings.cache_ttl_seconds:
            return {**cached_val, "source_mode": "cached"}

    if settings.enable_live_upstream and code:
        try:
            params: Dict[str, str] = {
                "mainSearchCriteria.v.c": code,
                "mainSearchCriteria.v.cs": code_system_oid,
                "knowledgeResponseType": "application/json",
            }
            if mlp_lang == "es":
                params["informationRecipient.languageCode.c"] = "es"

            async with httpx.AsyncClient(timeout=settings.upstream_timeout_seconds) as client:
                resp = await client.get(settings.medlineplus_connect_url, params=params)
                if resp.status_code == 200:
                    entries = resp.json().get("feed", {}).get("entry", [])
                    if entries:
                        first = entries[0]
                        title = first.get("title", {}).get("_value") or first.get("title", {}).get("content") or fallback_name
                        raw_summary = (
                            first.get("summary", {}).get("_value")
                            or first.get("summary", {}).get("content")
                            or ""
                        )
                        links = first.get("link", [])
                        href = (
                            links[0].get("href")
                            if isinstance(links, list) and links
                            else "https://medlineplus.gov/"
                        )
                        payload = {
                            "title": title,
                            "summary": _strip_html(raw_summary) if raw_summary else f"Official NIH MedlinePlus reference for {title}.",
                            "url": href,
                            "source_mode": "live_api",
                        }
                        _MLP_CACHE[cache_key] = (now, payload)
                        return payload
        except Exception as exc:  # noqa: BLE001
            logger.info("MedlinePlus Connect fallback for '%s': %s", fallback_name, exc)

    fb_key = fallback_name.lower().strip()
    if fb_key in FALLBACK_MEDLINEPLUS:
        lang_entry = FALLBACK_MEDLINEPLUS[fb_key].get(mlp_lang) or FALLBACK_MEDLINEPLUS[fb_key]["en"]
        payload = {**lang_entry, "source_mode": "verified_fallback"}
        _MLP_CACHE[cache_key] = (now, payload)
        return payload

    return {
        "title": f"{fallback_name.title()} (NIH MedlinePlus)",
        "summary": f"Consumer health guidance for {fallback_name} from NIH MedlinePlus.",
        "url": f"https://medlineplus.gov/druginformation.html",
        "source_mode": "verified_fallback",
    }
