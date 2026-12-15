from __future__ import annotations

import hashlib
import json
from pathlib import Path
import os
import sqlite3
import subprocess
import sys

import pytest

from ipo_radar.data.exchange_native.task11m import (
    evaluate_mapping,
    load_approved_crosswalk,
    prepare_manifests,
    readiness_summary,
    validate_event_schedule,
    write_private_manifests,
)


def _schedule():
    return [{"canonical_ipo_id": "canonical-1", "cutoffs_utc": {
        "day1": "2026-12-15T09:00:00Z", "day2": "2026-12-15T10:00:00Z", "close": "2026-12-15T11:00:00Z"
    }}]


def _candidate():
    return {
        "canonical_ipo_id": "canonical-1",
        "issuer_identity": {"cin": "U12345MH2020PLC000001", "isin": "INE000A01000", "legal_name": "Example Issuer"},
        "exchange_identifiers": [{"exchange": "NSE", "provider_ipo_id": "nse-42", "issue_number": "IPO-42", "symbol": "EXAMPLE"}],
        "amendments": [{
            "revision_id": "amendment-1", "exchange": "NSE", "sha256": "b" * 64,
            "source": {"source_id": "filing-1", "sha256": "c" * 64, "evidence_type": "published_amendment",
                        "published_at_utc": "2026-12-15T08:00:00Z", "available_at_utc": "2026-12-15T08:05:00Z"},
        }],
        "evidence": {
            "issuer_identity": {"source_id": "issuer-1", "sha256": "d" * 64, "evidence_type": "stable_issuer_identity",
                                "published_at_utc": "2026-12-15T07:00:00Z", "available_at_utc": "2026-12-15T07:05:00Z"},
            "exact_listing_event": {"source_id": "listing-1", "sha256": "e" * 64, "evidence_type": "exact_exchange_listing_event",
                                    "published_at_utc": "2026-12-15T07:00:00Z", "available_at_utc": "2026-12-15T07:05:00Z"},
            "first_publication": {"source_id": "public-1", "sha256": "f" * 64, "evidence_type": "first_publication_proof",
                                  "published_at_utc": "2026-12-15T07:00:00Z", "available_at_utc": "2026-12-15T07:05:00Z"},
        },
        "review": {"reviewer_ids": ["reviewer-a", "reviewer-b"], "issuer_identity_verified": True,
                   "exact_event_verified": True, "publication_time_verified": True},
    }


def test_schedule_requires_monotonic_explicit_utc_cutoffs():
    assert validate_event_schedule([]) == ["empty_schedule"]
    assert validate_event_schedule(_schedule()) == []
    event = _schedule()[0]
    event["cutoffs_utc"]["day2"] = "2026-12-15T08:30:00Z"
    assert "nonmonotonic_stage_cutoffs" in validate_event_schedule([event])
    event["cutoffs_utc"]["day1"] = "2026-12-15T09:00:00"
    assert any(x == "invalid_or_missing_day1_cutoff" for x in validate_event_schedule([event]))


def test_identity_approval_requires_stable_ids_exact_event_and_independent_review():
    status, reasons, provider_ids = evaluate_mapping(_candidate(), {"canonical-1": _schedule()[0]})
    assert status == "approved" and not reasons and provider_ids == ["nse-42"]
    candidate = _candidate()
    candidate["issuer_identity"] = {"legal_name": "Only a name"}
    candidate["review"]["reviewer_ids"] = ["one", "one"]
    status, reasons, _ = evaluate_mapping(candidate, {"canonical-1": _schedule()[0]})
    assert status == "pending_review"
    assert "stable_issuer_identifier_missing" in reasons
    assert "independent_review_missing" in reasons


def test_late_publication_is_not_admitted_and_conflict_can_be_quarantined():
    candidate = _candidate()
    candidate["evidence"]["first_publication"]["available_at_utc"] = "2026-12-15T09:01:00Z"
    status, reasons, _ = evaluate_mapping(candidate, {"canonical-1": _schedule()[0]})
    assert status == "pending_review"
    assert "first_publication_after_earliest_stage_cutoff" in reasons
    candidate["quarantine"] = True
    status, _, _ = evaluate_mapping(candidate, {"canonical-1": _schedule()[0]})
    assert status == "quarantined"


def test_private_manifests_preserve_amendments_and_builder_only_loads_approved(tmp_path):
    schedule = _schedule()
    candidate = {"mappings": [_candidate()]}
    schedule_raw = json.dumps(schedule).encode()
    candidate_raw = json.dumps(candidate).encode()
    sm, cm = prepare_manifests(schedule, candidate,
        schedule_sha256=hashlib.sha256(schedule_raw).hexdigest(),
        candidate_sha256=hashlib.sha256(candidate_raw).hexdigest(),
        created_at_utc="2026-12-15T09:30:00Z")
    assert cm["approved_mapping_count"] == 1
    assert cm["mapping_records"][0]["amendments"][0]["revision_id"] == "amendment-1"
    output = tmp_path / "private-manifests"
    write_private_manifests(output, sm, cm)
    crosswalk_path = output / "crosswalk_manifest.json"
    assert output.stat().st_mode & 0o777 == 0o700
    assert crosswalk_path.stat().st_mode & 0o777 == 0o600
    loaded, manifest = load_approved_crosswalk(crosswalk_path)
    assert loaded == {"canonical-1": ["nse-42"]}
    assert manifest["approved_mapping_count"] == 1
    with pytest.raises(FileExistsError):
        write_private_manifests(output, sm, cm)


def test_readiness_is_aggregate_and_does_not_generate_dataset():
    event = _schedule()[0]
    statuses = [{"canonical_ipo_id": "canonical-1", "status": "approved"}]
    observations = [{"ipo_id": "nse-42", "acquisition_mode": "live_http", "fingerprint": "revision-1",
                     "source_time_utc": "2026-12-15T08:00:00Z", "available_at_utc": "2026-12-15T08:05:00Z"}]
    report = readiness_summary([event], observations, {"canonical-1": ["nse-42"]}, statuses)
    assert report["approved_mapping_events"] == 1
    assert report["stage_readiness"]["day1"]["events_with_any_point_in_time_observation"] == 1
    assert report["dataset_eligibility"] == "not_computed"
    assert report["dataset_generated"] is False
    assert set(report) == {"scheduled_events", "approved_mapping_events", "unmapped_or_unapproved_events", "stage_readiness", "dataset_eligibility", "dataset_generated"}


def test_ambiguous_aliases_are_quarantined_and_manifest_tampering_fails(tmp_path):
    schedule = _schedule() + [{"canonical_ipo_id": "canonical-2", "cutoffs_utc": _schedule()[0]["cutoffs_utc"]}]
    first, second = _candidate(), _candidate()
    second["canonical_ipo_id"] = "canonical-2"
    second["exchange_identifiers"] = [{**second["exchange_identifiers"][0], "issue_number": "IPO-43"}]
    candidates = {"mappings": [first, second]}
    schedule_bytes, candidate_bytes = json.dumps(schedule).encode(), json.dumps(candidates).encode()
    sm, cm = prepare_manifests(schedule, candidates, schedule_sha256=hashlib.sha256(schedule_bytes).hexdigest(),
                               candidate_sha256=hashlib.sha256(candidate_bytes).hexdigest(),
                               created_at_utc="2026-12-15T09:30:00Z")
    assert cm["approved_mapping_count"] == 0
    assert all(row["status"] == "quarantined" for row in cm["mappings"])
    out = tmp_path / "ambiguous"
    write_private_manifests(out, sm, cm)
    loaded, _ = load_approved_crosswalk(out / "crosswalk_manifest.json")
    assert loaded == {}

    # Approved manifests also re-evaluate their source evidence and cannot be
    # altered by flipping the projection/status after validation.
    clean = {"mappings": [_candidate()]}
    raw = json.dumps(_schedule()).encode()
    cm2_schedule, cm2 = prepare_manifests(_schedule(), clean,
        schedule_sha256=hashlib.sha256(raw).hexdigest(),
        candidate_sha256=hashlib.sha256(json.dumps(clean).encode()).hexdigest(),
        created_at_utc="2026-12-15T09:30:00Z")
    out2 = tmp_path / "approved"
    write_private_manifests(out2, cm2_schedule, cm2)
    manifest_path = out2 / "crosswalk_manifest.json"
    data = json.loads(manifest_path.read_text())
    data["mappings"][0]["status"] = "pending_review"
    manifest_path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="status/reason codes"):
        load_approved_crosswalk(manifest_path)


def test_manifest_cli_reports_readiness_without_materializing_dataset(tmp_path):
    root = Path(__file__).resolve().parents[1]
    schedule_path = tmp_path / "schedule.json"
    candidates_path = tmp_path / "candidates.json"
    store_path = tmp_path / "observations.sqlite"
    schedule_path.write_text(json.dumps(_schedule()))
    candidates_path.write_text(json.dumps({"mappings": []}))
    with sqlite3.connect(store_path) as conn:
        conn.execute("CREATE TABLE provider_observations (record_json TEXT, observed_at_utc TEXT)")
    output = tmp_path / "task11m" / "run-1"
    env = dict(os.environ, PYTHONPATH=str(root / "src"))
    result = subprocess.run([
        sys.executable, str(root / "scripts/prepare_task11m_manifests.py"),
        "--schedule", str(schedule_path), "--candidates", str(candidates_path),
        "--store", str(store_path), "--output", str(output),
    ], capture_output=True, text=True, env=env, check=True)
    summary = json.loads(result.stdout)
    assert summary["approved_mapping_events"] == 0
    assert summary["dataset_generated"] is False
    assert not (output / "dataset.json").exists()
    assert (output.stat().st_mode & 0o777) == 0o700
    assert (output / "crosswalk_manifest.json").stat().st_mode & 0o777 == 0o600
