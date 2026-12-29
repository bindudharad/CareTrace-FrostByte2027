"""Agent 2: 3-Tier Hybrid Official Evidence Retriever (RxNorm + ONC Rules + OpenFDA + MedlinePlus)."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.connectors.medlineplus import OID_ICD10, OID_RXNORM, fetch_medlineplus_info
from app.connectors.openfda import extract_matching_spl_excerpt, fetch_openfda_label
from app.models.schemas import (
    AgentTraceStep,
    LanguageCode,
    NormalizedMedication,
    PatientContext,
    ProvenanceRecord,
    SafetyFinding,
)

_RULES_PATH = Path(__file__).resolve().parent.parent / "connectors" / "onc_ddi_rules.json"
ONC_DDI_RULES: List[Dict[str, Any]] = json.loads(_RULES_PATH.read_text(encoding="utf-8"))


def _is_pediatric_age_band(age_band: str) -> bool:
    """Return True if age_band represents a child or teen (<18)."""
    low = age_band.lower()
    if any(tag in low for tag in ("0-4", "5-9", "10-14", "15-17", "pediatric", "child")):
        return True
    digits = [int(x) for x in age_band.replace("+", "").split("-") if x.strip().isdigit()]
    return bool(digits and digits[0] < 18)


def _matches_group(med: NormalizedMedication, ingredients: List[str], classes: List[str]) -> bool:
    med_ing = {i.lower() for i in med.active_ingredients} | {med.generic_name.lower()}
    med_cls = {c.lower() for c in med.drug_classes}
    if any(ing.lower() in med_ing for ing in ingredients):
        return True
    for cls_term in classes:
        c_low = cls_term.lower()
        if any(c_low in mc or mc in c_low for mc in med_cls):
            return True
    return False


def _select_guidance(rule: Dict[str, Any], language: LanguageCode) -> str:
    return (
        rule.get(f"guidance_{language}")
        or rule.get("guidance_en")
        or rule.get("mechanism", "")
    )


async def run_hybrid_safety_engine(
    medications: List[NormalizedMedication],
    patient_context: PatientContext,
    language: LanguageCode = "en",
) -> Tuple[List[NormalizedMedication], List[SafetyFinding], Dict[str, Any], AgentTraceStep]:
    """Run Tier A (Duplicate Ingredient), Tier B (RxClass + ONC Rules), and Tier C (OpenFDA + MedlinePlus)."""
    t0 = time.perf_counter()
    now_iso = datetime.now(timezone.utc).isoformat()

    # Concurrently fetch OpenFDA labels + MedlinePlus Connect drug & condition guides
    fda_tasks = [fetch_openfda_label(m.active_ingredients[0] if m.active_ingredients else m.generic_name) for m in medications]
    mlp_med_tasks = [
        fetch_medlineplus_info(m.rxcui, OID_RXNORM, m.generic_name, language=language)
        for m in medications
    ]
    mlp_cond_tasks = [
        fetch_medlineplus_info(code, OID_ICD10, code, language=language)
        for code in patient_context.conditions_icd10[:3]
    ]

    fda_results, mlp_med_results, mlp_cond_results = await asyncio.gather(
        asyncio.gather(*fda_tasks),
        asyncio.gather(*mlp_med_tasks),
        asyncio.gather(*mlp_cond_tasks),
    )

    fda_by_med: Dict[str, Dict[str, Any]] = {}
    enriched_meds: List[NormalizedMedication] = []
    for med, fda, mlp in zip(medications, fda_results, mlp_med_results):
        fda_by_med[med.raw_name] = fda
        enriched_meds.append(
            med.model_copy(
                update={
                    "fda_set_id": fda.get("set_id"),
                    "dailymed_url": fda.get("dailymed_url"),
                    "medlineplus_url": mlp.get("url"),
                    "medlineplus_summary": mlp.get("summary"),
                    "boxed_warning": fda.get("boxed_warning"),
                }
            )
        )

    findings: List[SafetyFinding] = []
    seen_finding_keys: set[str] = set()
    finding_idx = 1

    # ------------------------------------------------------------------
    # TIER A: 100% Deterministic Duplicate Active Ingredient Detection
    # ------------------------------------------------------------------
    ingredient_map: Dict[str, List[NormalizedMedication]] = {}
    for med in enriched_meds:
        for ing in med.active_ingredients:
            ing_norm = ing.lower().strip()
            ingredient_map.setdefault(ing_norm, []).append(med)

    for ing, meds_with_ing in ingredient_map.items():
        if len(meds_with_ing) >= 2:
            drug_names = [m.raw_name for m in meds_with_ing]
            dedup_key = f"dup:{ing}"
            if dedup_key in seen_finding_keys:
                continue
            seen_finding_keys.add(dedup_key)

            fda_ref = fda_by_med.get(meds_with_ing[0].raw_name, {})
            excerpt = (
                fda_ref.get("drug_interactions")
                or f"Do not use with any other drug containing {ing} (prescription or nonprescription) due to accidental overdose toxicity."
            )
            organ_risk = (
                "liver injury with acetaminophen"
                if ing == "acetaminophen"
                else f"accidental {ing} overdose toxicity"
            )
            guidance_map = {
                "en": f"STOP & CHECK: Both {' and '.join(drug_names)} contain the active ingredient '{ing}'. Taking them together risks accidental overdose ({organ_risk}). Use only ONE product at a time and confirm safe totals with a pharmacist.",
                "es": f"DETÉNGASE Y VERIFIQUE: Tanto {' como '.join(drug_names)} contienen el mismo ingrediente activo '{ing}'. Tomarlos juntos conlleva riesgo de sobredosis accidental. Use solo UN producto a la vez y confirme con un farmacéutico.",
                "hi": f"रुकें और जाँचें: {' और '.join(drug_names)} दोनों में एक ही सक्रिय तत्व '{ing}' मौजूद है। इन्हें साथ लेने से ओवरडोज़ का खतरा बढ़ जाता है। एक बार में केवल एक दवा का उपयोग करें।",
            }
            findings.append(
                SafetyFinding(
                    finding_id=f"sf_{finding_idx:02d}",
                    tier="tier_a_duplicate_ingredient",
                    severity="high",
                    title=f"Duplicate Active Ingredient Alert: Hidden '{ing.title()}' Overlap",
                    drugs_involved=drug_names,
                    clinical_mechanism=f"Multiple products share active ingredient '{ing}', compounding cumulative daily dose beyond safe thresholds.",
                    caregiver_guidance=guidance_map.get(language, guidance_map["en"]),
                    doctor_question=f"Which single product should we use so we avoid doubling up on {ing}?",
                    provenance=ProvenanceRecord(
                        source_type="rxnorm",
                        authority="NIH RxNorm Ingredient Decomposition + U.S. FDA Drug Facts",
                        rxcui=meds_with_ing[0].rxcui,
                        rule_trigger=f"TIER_A_DUPLICATE_INGREDIENT_{ing.upper()}",
                        verbatim_excerpt=excerpt[:360],
                        source_url=fda_ref.get("dailymed_url")
                        or f"https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query={ing}",
                        retrieved_at=now_iso,
                    ),
                )
            )
            finding_idx += 1

    # ------------------------------------------------------------------
    # TIER B: 100% Deterministic ONC High-Priority DDI Matrix + RxClass
    # ------------------------------------------------------------------
    is_pediatric = _is_pediatric_age_band(patient_context.age_band)

    for rule in ONC_DDI_RULES:
        if rule.get("pediatric_only"):
            if not is_pediatric:
                continue
            matched_b = [
                m for m in enriched_meds
                if _matches_group(m, rule["group_b_ingredients"], rule["group_b_classes"])
            ]
            if matched_b:
                dedup_key = f"rule:{rule['rule_id']}"
                if dedup_key not in seen_finding_keys:
                    seen_finding_keys.add(dedup_key)
                    findings.append(
                        SafetyFinding(
                            finding_id=f"sf_{finding_idx:02d}",
                            tier="tier_b_onc_ddi_rule",
                            severity=rule["severity"],
                            title=rule["title"],
                            drugs_involved=[m.raw_name for m in matched_b],
                            clinical_mechanism=rule["mechanism"],
                            caregiver_guidance=_select_guidance(rule, language),
                            doctor_question=rule["doctor_question"],
                            provenance=ProvenanceRecord(
                                source_type="onc_ddi_rule",
                                authority=rule["authority"],
                                rxcui=matched_b[0].rxcui,
                                rule_trigger=rule["rule_id"],
                                verbatim_excerpt=rule["verbatim_excerpt"],
                                source_url=rule["source_url"],
                                retrieved_at=now_iso,
                            ),
                        )
                    )
                    finding_idx += 1
            continue

        group_a_meds = [
            m for m in enriched_meds
            if _matches_group(m, rule["group_a_ingredients"], rule["group_a_classes"])
        ]
        group_b_meds = [
            m for m in enriched_meds
            if _matches_group(m, rule["group_b_ingredients"], rule["group_b_classes"])
        ]
        for med_a in group_a_meds:
            for med_b in group_b_meds:
                if med_a.raw_name == med_b.raw_name:
                    continue
                pair_sorted = tuple(sorted([med_a.generic_name, med_b.generic_name]))
                dedup_key = f"rule:{rule['rule_id']}:{pair_sorted}"
                if dedup_key in seen_finding_keys:
                    continue
                seen_finding_keys.add(dedup_key)

                # Upgrade verbatim excerpt to live OpenFDA SPL sentence if matched!
                fda_a = fda_by_med.get(med_a.raw_name, {})
                live_excerpt = extract_matching_spl_excerpt(
                    fda_a.get("drug_interactions"),
                    [med_b.generic_name, *med_b.active_ingredients, *med_b.drug_classes],
                )
                verbatim = live_excerpt or rule["verbatim_excerpt"]
                source_url = fda_a.get("dailymed_url") or rule["source_url"]
                source_type = "openfda_spl" if live_excerpt else "onc_ddi_rule"

                findings.append(
                    SafetyFinding(
                        finding_id=f"sf_{finding_idx:02d}",
                        tier="tier_b_onc_ddi_rule",
                        severity=rule["severity"],
                        title=rule["title"],
                        drugs_involved=[med_a.raw_name, med_b.raw_name],
                        clinical_mechanism=rule["mechanism"],
                        caregiver_guidance=_select_guidance(rule, language),
                        doctor_question=rule["doctor_question"],
                        provenance=ProvenanceRecord(
                            source_type=source_type,
                            authority=rule["authority"],
                            rxcui=med_a.rxcui,
                            rule_trigger=rule["rule_id"],
                            verbatim_excerpt=verbatim,
                            source_url=source_url,
                            retrieved_at=now_iso,
                        ),
                    )
                )
                finding_idx += 1

    # ------------------------------------------------------------------
    # TIER C: OpenFDA SPL Label Cross-Reference (Catches Long-Tail Pairs)
    # ------------------------------------------------------------------
    covered_pairs = {tuple(sorted(f.drugs_involved)) for f in findings if len(f.drugs_involved) == 2}
    for i, med_a in enumerate(enriched_meds):
        fda_a = fda_by_med.get(med_a.raw_name, {})
        spl_inter = fda_a.get("drug_interactions")
        if not spl_inter:
            continue
        for med_b in enriched_meds[i + 1:]:
            pair_key = tuple(sorted([med_a.raw_name, med_b.raw_name]))
            if pair_key in covered_pairs:
                continue
            search_terms = [med_b.generic_name, *med_b.active_ingredients]
            matched_sentence = extract_matching_spl_excerpt(spl_inter, search_terms)
            if matched_sentence:
                covered_pairs.add(pair_key)
                findings.append(
                    SafetyFinding(
                        finding_id=f"sf_{finding_idx:02d}",
                        tier="tier_c_openfda_spl",
                        severity="moderate",
                        title=f"FDA Label Interaction Mention: {med_a.generic_name.title()} + {med_b.generic_name.title()}",
                        drugs_involved=[med_a.raw_name, med_b.raw_name],
                        clinical_mechanism="Identified directly inside the official U.S. FDA Structured Product Label (Section 7: Drug Interactions).",
                        caregiver_guidance=f"The official FDA label for {med_a.generic_name} notes a potential interaction involving {med_b.generic_name}. Verify dosing and monitoring with your pharmacist.",
                        doctor_question=f"Are any dose adjustments or timing separations needed between {med_a.raw_name} and {med_b.raw_name}?",
                        provenance=ProvenanceRecord(
                            source_type="openfda_spl",
                            authority="U.S. FDA OpenFDA SPL Label (Section 7: Drug Interactions)",
                            rxcui=med_a.rxcui,
                            rule_trigger="TIER_C_OPENFDA_SPL_MATCH",
                            verbatim_excerpt=matched_sentence,
                            source_url=fda_a.get("dailymed_url")
                            or f"https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query={med_a.generic_name}",
                            retrieved_at=now_iso,
                        ),
                    )
                )
                finding_idx += 1

    # Sort findings by severity (high -> moderate -> low)
    sev_order = {"high": 0, "moderate": 1, "low": 2}
    findings.sort(key=lambda f: sev_order.get(f.severity, 9))

    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
    live_fda = sum(1 for f in fda_results if f.get("source_mode") == "live_api")
    live_mlp = sum(1 for m in mlp_med_results if m.get("source_mode") == "live_api")

    trace = AgentTraceStep(
        agent_id="agent_2_retriever",
        name="Agent 2: Hybrid Evidence Retriever (RxNorm + ONC + OpenFDA + MedlinePlus)",
        status="completed",
        duration_ms=duration_ms,
        model_used="asyncio.gather (3-Tier Deterministic + Live FDA/NIH)",
        summary=(
            f"Queried {len(enriched_meds)} FDA SPL labels ({live_fda} live) & MedlinePlus summaries ({live_mlp} live); "
            f"flagged {len(findings)} grounded safety finding(s)."
        ),
        details=[
            f"Tier A Duplicate Ingredient checks: {sum(1 for f in findings if f.tier == 'tier_a_duplicate_ingredient')}",
            f"Tier B ONC High-Priority DDI rule hits: {sum(1 for f in findings if f.tier == 'tier_b_onc_ddi_rule')}",
            f"Tier C OpenFDA SPL prose matches: {sum(1 for f in findings if f.tier == 'tier_c_openfda_spl')}",
        ],
    )

    condition_guides = {
        code: res for code, res in zip(patient_context.conditions_icd10[:3], mlp_cond_results)
    }
    return enriched_meds, findings, condition_guides, trace
