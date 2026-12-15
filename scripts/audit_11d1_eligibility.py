#!/usr/bin/env python3
"""Read-only Task 11D.1 eligibility crosswalk for the frozen 25-IPO pilot.

Replays the existing 09A variant predicates in memory. It does not build or
write a dataset, acquire documents, update audited rows, or train a model.
Per-event output must remain outside the repository.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import date, datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
from typing import Any

import pandas as pd

from ipo_radar import config
from ipo_radar.data.context import point_in_time_context
from ipo_radar.data.exchange_native import coverage
from ipo_radar.data.exchange_native.contracts import DATASET_VARIANTS

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path.home() / ".config/ipo-radar/experiments"
PILOT_PATH = PRIVATE / "task11a/pilot-rows.json"
BLOCKER_PATH = PRIVATE / "task11b/blocker-analysis.json"
DOCUMENTS_PATH = PRIVATE / "task11b/document-manifest.json"
AUDITED_PATH = ROOT / "data/processed/ipos.audited-v2.parquet"
INDEX_PATH = ROOT / "data/processed/indices.parquet"
RUN_DIR = PRIVATE / "task09a/runs/exchange-native-v1-a_structural_baseline-e3fd1f7b1594"
ELIGIBILITY_PATH = RUN_DIR / "eligibility.parquet"
DATASET_MANIFEST_PATH = RUN_DIR / "dataset_manifest.json"

EXPECTED_PILOT_SHA = "30cf2915e164b1dc3bb32660dd13064088b4af077f84dffeaaa6efb2e2cf249a"
EXPECTED_AUDITED_SHA = "9b319ffcd14c80ccc93b6903f5765f432bc0f545e13f0f0c4a2c02b8b64eeacb"
EXPECTED_ELIGIBILITY_SHA = "5ebc1a63b38e47b46b708bc3bf32c09bd4742391f1e4874b762555bac52477db"
EXPECTED_DOCUMENTS_SHA = "0f2ffc3121bb0b6bdc7bee73ee98540a541675b3db39c6f7cfbd99138f715e7a"
EXPECTED_BLOCKER_SHA = "4d4fde4c051f6d58b82d51f3b7ed265f5002d388a94ccc3dac1f02a833362aa2"


class AuditError(ValueError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def content_hash(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def normalized_name(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").casefold())


def id_index(rows: list[dict], field: str, *, label: str) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for row in rows:
        key = str(row.get(field) or "").strip()
        if not key:
            raise AuditError(f"{label} contains a blank {field}")
        if key in result:
            raise AuditError(f"{label} contains duplicate {field}: {key}")
        result[key] = row
    return result


def unique_event_crosswalk(pilot_row: dict, events: dict) -> tuple[str, Any]:
    """Resolve by the original audited record ID, not issuer-name fuzzy matching."""
    requested_id = str(pilot_row.get("ipo_id") or "").strip()
    matches = []
    for canonical_id, event in events.items():
        if any(str(record.canonical_ipo_id).strip() == requested_id for record in event.historical_records):
            matches.append((canonical_id, event))
    if len(matches) != 1:
        raise AuditError(
            f"pilot {requested_id!r} has {len(matches)} audited-event matches; refusing ambiguous join"
        )
    return matches[0]


def public_before(available_at: Any, cutoff: Any) -> bool:
    """Fail closed when publication time is unknown, malformed, or later than cutoff."""
    if not available_at or not cutoff:
        return False
    try:
        available = datetime.fromisoformat(str(available_at).replace("Z", "+00:00"))
        limit = datetime.fromisoformat(str(cutoff).replace("Z", "+00:00"))
    except ValueError:
        return False
    if available.tzinfo is None or limit.tzinfo is None:
        return False
    return available.astimezone(timezone.utc) <= limit.astimezone(timezone.utc)


def market_context_admissible(result: dict) -> tuple[bool, list[str]]:
    required = ("idx_ret_5d", "idx_ret_20d", "idx_vol_20d", "vix_level")
    missing = [name for name in required if finite(result.get(name)) is None]
    if result.get("stale") is not False:
        missing.append("market_history_stale_or_unverified")
    return not missing, missing


def variant_exclusion_reason(variant: str, event: Any, result: tuple) -> str:
    source_present, eligible, semantics_ok, _flags, supported_windows, _extra = result
    if eligible:
        return "included"
    if event.quarantined or event.identity_untrusted:
        return "quarantined_or_untrusted_identity"
    if variant == "A_STRUCTURAL_BASELINE":
        return "see_09a_abstention_reasons"
    if variant == "B_EXISTING_CONSOLIDATED_BENCHMARK":
        if not event.historical_records:
            return "historical_source_record_absent"
        return "listing_open_outcome_not_clean"
    if variant in ("C_NSE_NATIVE", "D_BSE_NATIVE"):
        provider = "nse" if variant == "C_NSE_NATIVE" else "bse"
        genuine = [
            obs for obs in event.observations
            if coverage._is_genuine_exchange_obs(obs, expected_provider=provider)
        ]
        if not genuine:
            return f"no_genuine_{provider}_timestamped_observations"
        if not supported_windows:
            return "no_asof_observation_at_available_issue_window"
        return "listing_open_outcome_not_clean"
    if variant == "E_VERIFIED_CONSOLIDATED_EXCHANGE":
        if event.identity is None or event.identity.resolution_state != "verified":
            return "identity_not_verified_for_consolidation"
        if not semantics_ok:
            return "consolidation_denominator_or_bid_pool_semantics_unverified"
        if not source_present or not supported_windows:
            return "no_verified_consolidated_timestamped_observation"
        return "listing_open_outcome_not_clean"
    if variant == "F_SUBSCRIPTION_TRAJECTORY":
        genuine = [obs for obs in event.observations if coverage._is_genuine_exchange_obs(obs)]
        if not genuine:
            return "no_genuine_timestamped_subscription_observations"
        timestamps = {str(obs.source_time_utc) for obs in genuine if obs.source_time_utc}
        if len(supported_windows) < 2 or len(timestamps) < 2:
            return "fewer_than_two_causal_windows_or_source_timestamps"
        return "listing_open_outcome_not_clean"
    if variant == "G_FUNDAMENTAL_MARKET_CONTEXT":
        if not supported_windows:
            return "pre_open_cutoff_or_listing_schedule_unavailable"
        if not event.filings:
            return "no_pre_cutoff_filing_evidence"
        return "no_valid_page_supported_pre_cutoff_financial_block_or_market_context"
    return "unclassified"


def _a_reason_map(eligibility: pd.DataFrame, canonical_id: str) -> dict:
    rows = eligibility.loc[
        (eligibility["canonical_ipo_id"] == canonical_id)
        & (eligibility["variant"] == "A_STRUCTURAL_BASELINE")
    ]
    if len(rows) != 1:
        raise AuditError(f"expected one stored 09A A eligibility row for {canonical_id}, found {len(rows)}")
    row = rows.iloc[0]
    reasons = row["abstention_reasons"]
    if reasons is None or (isinstance(reasons, float) and math.isnan(reasons)):
        reasons = []
    return {
        "eligible": bool(row["eligible"]),
        "reason_codes": sorted(str(reason) for reason in reasons),
        "evidence_class": str(row["evidence_class"]),
        "cutoff_utc": None if pd.isna(row["cutoff_utc"]) else str(row["cutoff_utc"]),
    }


def market_diagnostic_for_candidate(event: Any, document: dict, context: Any, indices: pd.DataFrame) -> dict:
    if not document.get("issue_open") or not document.get("issue_close"):
        return {"tested": False, "reason": "no candidate issue window"}
    candidate = deepcopy(event)
    candidate.open_date = document["issue_open"]
    candidate.close_date = document["issue_close"]
    # Use fresh caches so a previously cached missing schedule cannot leak into
    # the diagnostic. Candidate terms remain hypothetical and private.
    isolated = deepcopy(context)
    isolated.window_cache = {}
    isolated.pit_context_cache = {}
    evaluation = coverage._evaluate_event_for_variant("A_STRUCTURAL_BASELINE", candidate, isolated)
    pre_open = coverage._get_windows(isolated, candidate)["pre_open"]
    market = None
    if pre_open.cutoff_utc is not None and candidate.open_date is not None:
        market = coverage._get_pit_market_context(
            isolated, candidate.market, candidate.open_date, str(pre_open.cutoff_utc)
        )
    if market is None:
        return {
            "tested": True,
            "pre_open_cutoff_utc": str(pre_open.cutoff_utc) if pre_open.cutoff_utc else None,
            "cutoff_available": bool(pre_open.available),
            "market_context_admissible_by_current_09a_algorithm": False,
            "market_context_missing": ["no_asof_market_context"],
            "candidate_structural_a_eligible": bool(evaluation[1]),
            "candidate_features": evaluation[3],
        }
    ok, missing = market_context_admissible(market)
    stats = market.get("filter_stats") or {}
    return {
        "tested": True,
        "pre_open_cutoff_utc": str(pre_open.cutoff_utc) if pre_open.cutoff_utc else None,
        "cutoff_available": bool(pre_open.available),
        "market_context_as_of": str(market.get("context_as_of")) if market.get("context_as_of") else None,
        "market_context_status": market.get("status"),
        "market_context_admissible_by_current_09a_algorithm": ok,
        "market_context_missing": missing,
        "market_features_present": {
            name: finite(market.get(name)) is not None
            for name in ("idx_ret_5d", "idx_ret_20d", "idx_vol_20d", "vix_level")
        },
        "market_context_stale": bool(market.get("stale")),
        "future_or_incomplete_rows_excluded": int(stats.get("dropped_future_or_incomplete", 0)),
        "missing_session_count": int(stats.get("missing_sessions", 0)),
        "session_gap_rejected": bool(stats.get("session_gap_rejected", False)),
        "candidate_structural_a_eligible": bool(evaluation[1]),
        "candidate_features": evaluation[3],
        "caveat": "computed from dated index archive and the 09A cutoff algorithm; historical vendor publication timestamps are not independently established",
    }


def _validate_inputs() -> dict:
    paths = {
        "pilot": PILOT_PATH,
        "blocker_analysis": BLOCKER_PATH,
        "documents": DOCUMENTS_PATH,
        "audited": AUDITED_PATH,
        "indices": INDEX_PATH,
        "eligibility": ELIGIBILITY_PATH,
        "dataset_manifest": DATASET_MANIFEST_PATH,
    }
    for name, path in paths.items():
        if not path.is_file():
            raise AuditError(f"required input is missing: {name}")
    hashes = {name: sha256(path) for name, path in paths.items()}
    expected = {
        "pilot": EXPECTED_PILOT_SHA,
        "blocker_analysis": EXPECTED_BLOCKER_SHA,
        "documents": EXPECTED_DOCUMENTS_SHA,
        "audited": EXPECTED_AUDITED_SHA,
        "eligibility": EXPECTED_ELIGIBILITY_SHA,
    }
    for name, value in expected.items():
        if hashes[name] != value:
            raise AuditError(f"frozen input hash mismatch for {name}: {hashes[name]}")
    manifest = json.loads(DATASET_MANIFEST_PATH.read_text())
    declared = manifest.get("artifact_checksums", {})
    if declared.get("eligibility.parquet") != hashes["eligibility"]:
        raise AuditError("09A manifest does not match eligibility.parquet")
    if manifest.get("source_fingerprints", {}).get("ipos.audited-v2.parquet") != hashes["audited"]:
        raise AuditError("09A manifest does not match the audited parquet")
    if sha256(AUDITED_PATH) != hashes["audited"]:
        raise AuditError("audited parquet changed during input validation")
    return {"paths": {k: str(v) for k, v in paths.items()}, "sha256": hashes}


def build_audit() -> dict:
    input_manifest = _validate_inputs()
    pilot = json.loads(PILOT_PATH.read_text())
    blocker = json.loads(BLOCKER_PATH.read_text())
    document_manifest = json.loads(DOCUMENTS_PATH.read_text())
    if len(pilot) != 25 or len(blocker.get("dispositions", [])) != 25:
        raise AuditError("frozen pilot or dispositions no longer contain 25 rows")
    pilot_by_id = id_index(pilot, "ipo_id", label="pilot")
    disposition_by_id = id_index(blocker["dispositions"], "ipo_id", label="11B dispositions")
    audited = pd.read_parquet(AUDITED_PATH)
    if "ipo_id" not in audited:
        raise AuditError("audited table has no ipo_id")
    audited_rows = audited.set_index("ipo_id", drop=False)
    if not audited_rows.index.is_unique:
        duplicates = audited_rows.index[audited_rows.index.duplicated()].astype(str).tolist()
        raise AuditError(f"audited table contains duplicate event IDs: {duplicates[:5]}")
    run_manifest = json.loads(DATASET_MANIFEST_PATH.read_text())
    for filename, expected_hash in run_manifest.get("artifact_checksums", {}).items():
        artifact = RUN_DIR / filename
        if not artifact.is_file() or sha256(artifact) != expected_hash:
            raise AuditError(f"09A artifact checksum mismatch: {filename}")
    eligibility = pd.read_parquet(ELIGIBILITY_PATH)
    if set(eligibility["variant"].unique()) != {"A_STRUCTURAL_BASELINE"}:
        raise AuditError("stored 09A eligibility artifact is not the A baseline run")
    if not audited_rows.index.is_unique:
        raise AuditError("audited input event IDs are not unique")

    context = coverage._prepare_coverage_context(
        audited_parquet=AUDITED_PATH,
        config_dir=config.CONFIG_DIR,
    )
    indices = pd.read_parquet(INDEX_PATH)
    rows = []
    for ipo_id, pilot_row in pilot_by_id.items():
        if ipo_id not in audited_rows.index:
            raise AuditError(f"pilot ID absent from the full audited table: {ipo_id}")
        audited_row = audited_rows.loc[ipo_id]
        if str(audited_row["company"]) != str(pilot_row["company"]):
            raise AuditError(f"audited name differs from the frozen pilot for {ipo_id}")
        if pd.isna(audited_row["listing_date"]) or str(pd.Timestamp(audited_row["listing_date"]).date()) != str(pilot_row["listing_date"])[:10]:
            raise AuditError(f"audited listing date differs from the frozen pilot for {ipo_id}")
        canonical_id, event = unique_event_crosswalk(pilot_row, context.events)
        disposition = disposition_by_id[ipo_id]
        document = disposition.get("document") or {}
        base_a = _a_reason_map(eligibility, canonical_id)
        variant_results = {}
        for variant in DATASET_VARIANTS:
            if variant == "A_STRUCTURAL_BASELINE":
                result = (
                    True,
                    base_a["eligible"],
                    True,
                    {},
                    [],
                    {},
                )
                reason = "included" if base_a["eligible"] else ";".join(base_a["reason_codes"])
            else:
                result = coverage._evaluate_event_for_variant(variant, event, context)
                reason = variant_exclusion_reason(variant, event, result)
            variant_results[variant] = {
                "eligible": bool(result[1]),
                "source_present": bool(result[0]),
                "semantics_ok": bool(result[2]),
                "supported_windows": list(result[4]),
                "exclusion_reason": reason,
            }
        if disposition.get("has_candidate_terms") and not document.get("quarantined"):
            hypothetical = market_diagnostic_for_candidate(event, document, context, indices)
        else:
            hypothetical = {
                "tested": False,
                "reason": "candidate not admitted by the frozen 11B viable-terms classification",
            }
        record_ids = sorted({str(record.canonical_ipo_id) for record in event.historical_records})
        observations = event.observations
        filings = event.filings
        windows = coverage._get_windows(context, event)
        available_cutoff = {
            stage: bool(windows.get(stage) and windows[stage].available and windows[stage].cutoff_utc)
            for stage in ("pre_open", "day1", "day2", "close", "pre_listing")
        }
        document_has_cin = bool(document.get("identity_status") and "CIN" in document.get("identity_status", ""))
        identity_obj = event.identity
        rows.append(
            {
                "ipo_id": ipo_id,
                "company": str(pilot_row["company"]),
                "stratum": pilot_row["pilot_stratum"],
                "listing_date": str(pilot_row["listing_date"])[:10],
                "audited_table_membership": True,
                "canonical_09a_id": canonical_id,
                "audited_record_ids": record_ids,
                "market": str(pilot_row["market"]),
                "exchange_in_audited_row": None if pd.isna(audited_row["exchange"]) else str(audited_row["exchange"]),
                "stable_identity": {
                    "event_join_status": "quarantined" if document.get("quarantined") else ("approved" if document.get("exact_event_join_approved") else "pending"),
                    "event_join_approved": bool(document.get("exact_event_join_approved")),
                    "identity_evidence_summary": document.get("identity_status") or disposition.get("document_source"),
                    "document_cin_evidence_claimed": document_has_cin,
                    "audited_row_has_cin_or_isin": False,
                    "identity_resolution_state": identity_obj.resolution_state if identity_obj else "missing",
                    "quarantine_reason": document.get("quarantine_reason"),
                },
                "schedule": {
                    "audited_open_date": None if pd.isna(audited_row["open_date"]) else str(pd.Timestamp(audited_row["open_date"]).date()),
                    "audited_close_date": None if pd.isna(audited_row["close_date"]) else str(pd.Timestamp(audited_row["close_date"]).date()),
                    "document_open_date_candidate": document.get("issue_open"),
                    "document_close_date_candidate": document.get("issue_close"),
                    "document_issue_window_verified": bool(document.get("issue_open") and document.get("issue_close")),
                    "cutoff_available_in_audited_schedule": available_cutoff,
                },
                "terms_and_features": {
                    "issue_size_m_present": finite(audited_row.get("issue_size_m")) is not None,
                    "lot_size_present": finite(audited_row.get("lot_size")) is not None,
                    "issue_price_present": finite(audited_row.get("issue_price")) is not None,
                    "price_band_present": finite(audited_row.get("price_low")) is not None and finite(audited_row.get("price_high")) is not None,
                    "fresh_issue_pct_present": finite(audited_row.get("fresh_issue_pct")) is not None,
                    "market_context_present_in_audited_row": all(finite(audited_row.get(k)) is not None for k in ("idx_ret_5d", "idx_ret_20d", "idx_vol_20d", "vix_level")),
                    "subscription_observation_count": len(observations),
                    "subscription_provider_counts": dict(sorted(Counter(str(obs.provider) for obs in observations).items())),
                    "filing_evidence_count": len(filings),
                    "document_price_band_candidate": [document.get("price_low"), document.get("price_high")],
                    "document_band_basis": document.get("band_basis"),
                },
                "publication_availability": {
                    "document_publication_time_verified": bool(document.get("publication_time_verified")),
                    "exact_event_join_approved": bool(document.get("exact_event_join_approved")),
                    "late_or_unproven_publication_blocks_use": not public_before(
                        document.get("publication_available_at_utc"),
                        None,
                    ),
                    "first_provable_public_availability_utc": document.get("publication_available_at_utc"),
                    "status": "not established" if not document.get("publication_time_verified") else "verified; cutoff comparison required",
                },
                "variant_eligibility": variant_results,
                "conditional_market_recovery": hypothetical,
                "conditional_structural_a_gain": bool(hypothetical.get("candidate_structural_a_eligible")),
                "actual_new_unique_event_gain": 0,
            }
        )

    if len(rows) != 25 or len({row["ipo_id"] for row in rows}) != 25:
        raise AuditError("crosswalk must contain exactly 25 unique pilot IDs")
    variant_summary = {}
    for variant in DATASET_VARIANTS:
        included = sum(row["variant_eligibility"][variant]["eligible"] for row in rows)
        reasons = Counter(
            row["variant_eligibility"][variant]["exclusion_reason"]
            for row in rows
            if not row["variant_eligibility"][variant]["eligible"]
        )
        variant_summary[variant] = {
            "pilot_membership": included,
            "pilot_excluded": 25 - included,
            "exact_exclusion_reason_counts": dict(sorted(reasons.items())),
        }
    eligible_a = sum(row["variant_eligibility"]["A_STRUCTURAL_BASELINE"]["eligible"] for row in rows)
    conditional_a = sum(row["conditional_structural_a_gain"] for row in rows)
    candidate_rows = [row for row in rows if row["conditional_market_recovery"].get("tested")]
    market_computable = sum(
        bool(row["conditional_market_recovery"].get("market_context_admissible_by_current_09a_algorithm"))
        for row in candidate_rows
    )
    docs = [row for row in rows if row["conditional_market_recovery"].get("tested")]
    all_docs_unverified = all(not row["publication_availability"]["document_publication_time_verified"] for row in docs)
    summary = {
        "pilot_rows": len(rows),
        "unique_pilot_ids": len({row["ipo_id"] for row in rows}),
        "present_in_full_audited_table": sum(row["audited_table_membership"] for row in rows),
        "present_in_09a_unique_event_universe": len(rows),
        "present_in_09a_A_eligible_1147": eligible_a,
        "present_in_09a_B_reference_2148": variant_summary["B_EXISTING_CONSOLIDATED_BENCHMARK"]["pilot_membership"],
        "actual_approved_event_joins": sum(row["stable_identity"]["event_join_approved"] for row in rows),
        "actual_verified_publication_times": sum(row["publication_availability"]["document_publication_time_verified"] for row in rows),
        "actual_new_unique_event_gain": 0,
        "actual_verified_structural_A_gain": 0,
        "conditional_candidate_window_rows": len(docs),
        "candidate_windows_with_market_context_under_existing_09a_algorithm": market_computable,
        "conditional_structural_A_ceiling_from_viable_candidate_windows": conditional_a,
        "conditional_structural_A_ceiling_caveat": "not an actual gain: exact joins and pre-cutoff publication availability are unverified; candidate dates and context are diagnostic only",
        "candidate_window_rows_all_publication_unverified": all_docs_unverified,
        "core_feature_subscription_blocker_rows": sum(
            row["terms_and_features"]["subscription_observation_count"] == 0 for row in rows
        ),
        "candidate_market_context_is_vendor_availability_proven": False,
        "variants": variant_summary,
        "correction_scenarios": {
            "actual_accepted_corrections": {"new_unique_ids": 0, "structural_A_gain": 0},
            "verified_dates_and_exact_joins_only_conditional": {
                "structural_A_ceiling": conditional_a,
                "unique_id_gain": 0,
                "remaining_subscription_trajectory_gain": 0,
            },
            "price_band_only": {"structural_A_gain": 0, "reason": "A accepts existing issue_price as price_ref; schedule/context still gate the row"},
            "fresh_issue_pct_only": {"structural_A_gain": 0, "reason": "fresh_issue_pct is reported but not an A eligibility requirement"},
            "market_context_only": {"structural_A_gain": 0, "reason": "no pre-open cutoff exists while audited opening dates are absent"},
            "subscription_only": {"structural_A_gain": 0, "reason": "A is subscription-independent; C/D/F require genuine timestamped observations absent for the pilot"},
            "11C_financial_extraction_only": {"G_variant_gain": 0, "reason": "no exact pilot joins or verified pre-cutoff publication times; 11C values remain review-only"},
        },
        "bulk_acquisition_paused": True,
        "model_retraining_paused": True,
        "dataset_rebuild_performed": False,
        "network_calls": 0,
        "mutated": False,
    }
    return {
        "schema_version": 1,
        "scope": "read-only 11D.1 replay; exact 09A predicates plus 11B dispositions; no hypothetical row enters a dataset",
        "inputs": input_manifest,
        "summary": summary,
        "per_event": sorted(rows, key=lambda row: row["ipo_id"]),
        "reproducibility": {
            "09a_content_hash": run_manifest.get("content_hash"),
            "09a_variant": run_manifest.get("dataset_variant"),
            "09a_code_version": run_manifest.get("code_version"),
            "dataset_build_rerun": False,
            "input_hashes_verified": True,
        },
    }


def public_summary(private_result: dict) -> dict:
    """Redacted aggregate suitable for checked-in documentation."""
    summary = private_result["summary"]
    return {
        "scope": private_result["scope"],
        "sample_size": summary["pilot_rows"],
        "membership": {
            "full_audited_table": summary["present_in_full_audited_table"],
            "09a_unique_event_universe": summary["present_in_09a_unique_event_universe"],
            "09a_A_eligible": summary["present_in_09a_A_eligible_1147"],
            "09a_B_reference_only": summary["present_in_09a_B_reference_2148"],
        },
        "actual_approved_joins": summary["actual_approved_event_joins"],
        "actual_verified_publication_times": summary["actual_verified_publication_times"],
        "actual_new_unique_event_gain": summary["actual_new_unique_event_gain"],
        "actual_verified_structural_A_gain": summary["actual_verified_structural_A_gain"],
        "candidate_window_rows": summary["conditional_candidate_window_rows"],
        "conditional_market_context_calculable_by_09a": summary["candidate_windows_with_market_context_under_existing_09a_algorithm"],
        "conditional_structural_A_ceiling": summary["conditional_structural_A_ceiling_from_viable_candidate_windows"],
        "conditional_ceiling_is_not_actual_gain": True,
        "variants": summary["variants"],
        "correction_scenarios": summary["correction_scenarios"],
        "controls": {
            "bulk_acquisition_paused": True,
            "model_retraining_paused": True,
            "dataset_rebuild_performed": False,
            "network_calls": 0,
            "mutated": False,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    output = args.output_dir.expanduser().resolve()
    if output.is_relative_to(ROOT):
        raise SystemExit("per-event 11D.1 evidence must stay outside the repository")
    os.umask(0o077)
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    output.chmod(0o700)
    before_audited = sha256(AUDITED_PATH)
    before_eligibility = sha256(ELIGIBILITY_PATH)
    before_manifest = sha256(DATASET_MANIFEST_PATH)
    result = build_audit()
    if sha256(AUDITED_PATH) != before_audited or sha256(ELIGIBILITY_PATH) != before_eligibility or sha256(DATASET_MANIFEST_PATH) != before_manifest:
        raise AuditError("protected audited/09A inputs changed during read-only replay")
    private_path = output / "eligibility-matrix.json"
    public_path = output / "aggregate-summary.json"
    private_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    public_path.write_text(json.dumps(public_summary(result), indent=2, ensure_ascii=False) + "\n")
    private_path.chmod(0o600)
    public_path.chmod(0o600)
    manifest = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "files": {
            private_path.name: sha256(private_path),
            public_path.name: sha256(public_path),
        },
        "matrix_content_hash": content_hash(result),
        "inputs": result["inputs"]["sha256"],
        "audited_sha256_before_after_equal": before_audited == sha256(AUDITED_PATH),
        "eligibility_sha256_before_after_equal": before_eligibility == sha256(ELIGIBILITY_PATH),
        "dataset_manifest_sha256_before_after_equal": before_manifest == sha256(DATASET_MANIFEST_PATH),
    }
    manifest_path = output / "run-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    manifest_path.chmod(0o600)
    print(json.dumps({"summary": result["summary"], "matrix_content_hash": manifest["matrix_content_hash"], "output": str(output)}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AuditError as exc:
        print(f"11D.1 audit failed closed: {exc}", file=sys.stderr)
        raise SystemExit(2)
