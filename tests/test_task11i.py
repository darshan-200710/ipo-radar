from ipo_radar.data.exchange_native.task11i import build_dataset
from pathlib import Path
import pytest


def test_cutoff_clocks_revisions_and_incomplete_events():
    events = [{"canonical_ipo_id": "a", "cutoffs_utc": {k: "2026-12-15T10:00:00Z" for k in ("day1", "day2", "close")}},
              {"canonical_ipo_id": "b", "cutoffs_utc": {}}]
    base = {"ipo_id": "a", "provider": "nse", "category": "sub_qib", "semantic_scope": "nse_single_exchange", "acquisition_mode": "live_http", "value": 1, "fingerprint": "one", "source_time_utc": "2026-12-15T09:00:00Z", "available_at_utc": "2026-12-15T09:01:00Z"}
    revised = dict(base, fingerprint="two", value=2, source_time_utc="2026-12-15T09:30:00Z", available_at_utc="2026-12-15T09:31:00Z")
    late = dict(base, fingerprint="late", value=100, available_at_utc="2026-12-15T10:01:00Z")
    inverted = dict(base, fingerprint="bad", source_time_utc="2026-12-15T09:02:00Z", available_at_utc="2026-12-15T09:01:00Z")
    rows, manifest = build_dataset(events, [base, revised, late, inverted], {"a": ["a"]})
    assert all(r["observations"][0]["value"] == 2 for r in rows[:3])
    assert rows[3]["status"] == "incomplete_no_eligible_observations"
    assert manifest["event_count"] == 2 and manifest["eligible_event_count"] == 1
    assert manifest["events"][0]["mapping_status"] == "mapped"
    assert manifest["events"][1]["mapping_status"] == "unmatched"
    assert rows[1]["changes"][0]["status"] == "supported"
    assert rows[1]["changes"][0]["delta"] == 0


def test_cli_first_build_verify_creates_private_directory(tmp_path):
    import json
    import hashlib
    import os
    import sqlite3
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    store = tmp_path / "observation_store.sqlite"
    with sqlite3.connect(store) as db:
        db.execute("create table provider_observations (record_json text, observed_at_utc text)")
        record = {"ipo_id": "provider-1", "provider": "nse", "category": "sub_qib", "semantic_scope": "nse_single_exchange",
                  "acquisition_mode": "live_http", "value": 1.0, "fingerprint": "f1", "source_time_utc": "2026-12-15T09:00:00Z",
                  "available_at_utc": "2026-12-15T09:01:00Z"}
        db.execute("insert into provider_observations values (?,?)", (json.dumps(record), "2026-12-15T09:01:00Z"))
    events = tmp_path / "events.json"
    events.write_text(json.dumps([{"canonical_ipo_id": "canonical-1", "cutoffs_utc": {s: "2026-12-15T10:00:00Z" for s in ("day1", "day2", "close")}}]))
    crosswalk = tmp_path / "crosswalk.json"
    from ipo_radar.data.exchange_native.task11m import prepare_manifests, write_private_manifests
    schedule_records = json.loads(events.read_text())
    source = lambda source_id, digest, evidence_type: {
        "source_id": source_id, "sha256": digest * 64, "evidence_type": evidence_type,
        "published_at_utc": "2026-12-15T08:00:00Z", "available_at_utc": "2026-12-15T08:01:00Z",
    }
    candidate = {
        "canonical_ipo_id": "canonical-1", "issuer_identity": {"isin": "INE000A01000"},
        "exchange_identifiers": [{"exchange": "NSE", "provider_ipo_id": "provider-1", "issue_number": "IPO-1"}],
        "amendments": [], "evidence": {
            "issuer_identity": source("issuer", "a", "stable_issuer_identity"),
            "exact_listing_event": source("event", "b", "exact_exchange_listing_event"),
            "first_publication": source("publication", "c", "first_publication_proof"),
        },
        "review": {"reviewer_ids": ["reviewer-1", "reviewer-2"], "issuer_identity_verified": True,
                   "exact_event_verified": True, "publication_time_verified": True},
    }
    schedule_manifest, crosswalk_manifest = prepare_manifests(
        schedule_records, {"mappings": [candidate]}, schedule_sha256=hashlib.sha256(events.read_bytes()).hexdigest(),
        candidate_sha256=hashlib.sha256(json.dumps({"mappings": [candidate]}).encode()).hexdigest(),
        created_at_utc="2026-12-15T09:30:00Z")
    crosswalk_dir = tmp_path / "crosswalk-manifests"
    write_private_manifests(crosswalk_dir, schedule_manifest, crosswalk_manifest)
    crosswalk = crosswalk_dir / "crosswalk_manifest.json"
    output = tmp_path / "private" / "task11i"
    command = [sys.executable, str(root / "scripts/build_11i_dataset.py"), "--events", str(events), "--store", str(store),
               "--crosswalk", str(crosswalk), "--output", str(output)]
    env = dict(os.environ, PYTHONPATH=str(root / "src"))
    first = subprocess.run(command, check=False, capture_output=True, text=True, env=env)
    assert first.returncode == 0, first.stderr
    assert output.is_dir() and (output.stat().st_mode & 0o777) == 0o700
    assert (output / "dataset.json").stat().st_mode & 0o777 == 0o600
    subprocess.run(command + ["--verify"], check=True, capture_output=True, text=True, env=env)


def test_acceleration_and_participation_fail_closed(tmp_path):
    event = {"canonical_ipo_id": "e", "cutoffs_utc": {"day1": "2026-12-15T09:10:00Z", "day2": "2026-12-15T09:20:00Z", "close": "2026-12-15T09:30:00Z"}}
    rows = []
    for i, (minute, value) in enumerate(((5, 2), (15, 5), (25, 11))):
        rows.append({"ipo_id": "p", "provider": "nse", "category": "sub_qib", "semantic_scope": "nse",
                     "acquisition_mode": "live_http", "fingerprint": str(i), "value": value,
                     "source_time_utc": f"2026-12-15T09:{minute:02d}:00Z", "available_at_utc": f"2026-12-15T09:{minute:02d}:30Z",
                     "unit": "x", "denominator_scope": "issue", "quantity_bid": None})
    data, _ = build_dataset([event], rows, {"e": ["p"]})
    assert data[0]["changes"] == []
    assert data[1]["changes"][0]["delta"] == 3
    assert data[2]["acceleration"][0]["acceleration"] == 3
    assert data[0]["category_participation"][0]["share"] is None
    assert data[0]["category_participation"][0]["status"] == "unsupported_common_denominator_quantities_required"


def test_duplicate_events_and_ambiguous_crosswalk_rejected():
    event = {"canonical_ipo_id": "e", "cutoffs_utc": {}}
    with pytest.raises(ValueError, match="duplicate"):
        build_dataset([event, event], [])
    with pytest.raises(ValueError, match="ambiguous"):
        build_dataset([event, {"canonical_ipo_id": "f", "cutoffs_utc": {}}], [], {"e": ["p"], "f": ["p"]})


def test_private_writer_is_create_only_and_verify_path_is_private(tmp_path, monkeypatch):
    from ipo_radar.data.exchange_native.task11i import validate_private_output, write_private
    output = tmp_path / "out"
    write_private([], {}, output)
    dataset = output / "dataset.json"
    original = dataset.read_bytes()
    with pytest.raises(FileExistsError):
        write_private([{"new": True}], {}, output)
    assert dataset.read_bytes() == original
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="outside the repository"):
        validate_private_output(Path(__file__).resolve().parents[1] / "in-repo")


def test_category_shares_exclude_summary_total():
    event = {"canonical_ipo_id": "e", "cutoffs_utc": {s: "2026-12-15T10:00:00Z" for s in ("day1", "day2", "close")}}
    records = []
    for category, qty in (("sub_qib", 30), ("sub_retail", 70), ("sub_total", 100)):
        records.append({"ipo_id": "p", "provider": "nse", "category": category, "semantic_scope": "nse",
                        "acquisition_mode": "live_http", "fingerprint": category, "value": 1,
                        "source_time_utc": "2026-12-15T09:00:00Z", "available_at_utc": "2026-12-15T09:01:00Z",
                        "denominator_scope": "issue", "quantity_bid": qty})
    data, _ = build_dataset([event], records, {"e": ["p"]})
    shares = data[0]["category_participation"]
    detail = [x for x in shares if x["category"] != "sub_total"]
    summary = next(x for x in shares if x["category"] == "sub_total")
    assert sum(x["share"] for x in detail) == 1
    assert summary["status"] == "unsupported_summary_total_excluded" and summary["share"] is None
