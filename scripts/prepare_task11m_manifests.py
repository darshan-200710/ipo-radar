#!/usr/bin/env python3
"""Validate private Task 11M identity/schedule inputs and report aggregate readiness only."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from ipo_radar import config
from ipo_radar.data.exchange_native.task11i import read_store
from ipo_radar.data.exchange_native.task11m import (
    prepare_manifests,
    readiness_summary,
    write_private_manifests,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schedule", type=Path, required=True, help="private JSON event schedule with explicit UTC stage cutoffs")
    parser.add_argument("--candidates", type=Path, required=True, help="private identity evidence candidate JSON")
    parser.add_argument("--store", type=Path, default=config.CONFIG_DIR / "observation_store.sqlite")
    parser.add_argument("--output", type=Path, required=True, help="new private output directory; create-only")
    args = parser.parse_args()

    schedule_bytes = args.schedule.read_bytes()
    candidate_bytes = args.candidates.read_bytes()
    schedule = json.loads(schedule_bytes)
    candidates = json.loads(candidate_bytes)
    if not isinstance(schedule, list) or not isinstance(candidates, dict):
        raise SystemExit("schedule must be a JSON array and candidates a JSON object")
    schedule_manifest, crosswalk_manifest = prepare_manifests(
        schedule, candidates,
        schedule_sha256=hashlib.sha256(schedule_bytes).hexdigest(),
        candidate_sha256=hashlib.sha256(candidate_bytes).hexdigest(),
    )
    # This is a read-only assessment. It does not materialize, export, or save dataset rows.
    observations, store_hash = read_store(args.store)
    mapped = {
        row["canonical_ipo_id"]: row["provider_ids"]
        for row in crosswalk_manifest["mappings"] if row["status"] == "approved"
    }
    readiness = readiness_summary(schedule, observations, mapped, crosswalk_manifest["mappings"])
    crosswalk_manifest["observation_store_sha256_for_readiness"] = store_hash
    crosswalk_manifest["readiness_summary"] = readiness
    write_private_manifests(args.output, schedule_manifest, crosswalk_manifest)
    print(json.dumps({
        "manifest_version": crosswalk_manifest["manifest_version"],
        "scheduled_events": readiness["scheduled_events"],
        "approved_mapping_events": readiness["approved_mapping_events"],
        "unmapped_or_unapproved_events": readiness["unmapped_or_unapproved_events"],
        "stage_readiness": readiness["stage_readiness"],
        "dataset_eligibility": readiness["dataset_eligibility"],
        "dataset_generated": False,
        "private_manifest_dir": "written (private)",
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
