#!/usr/bin/env python3
"""Build/verify private Task 11I artifacts. Input schedule JSON: [{canonical_ipo_id,cutoffs_utc:{day1,day2,close}}]."""
import argparse
import hashlib
import json
from pathlib import Path

from ipo_radar import config
from ipo_radar.data.exchange_native.task11i import build_dataset, read_store, validate_private_output, write_private
from ipo_radar.data.exchange_native.task11m import load_approved_crosswalk

p = argparse.ArgumentParser()
p.add_argument("--events", type=Path, required=True)
p.add_argument("--store", type=Path, default=config.CONFIG_DIR / "observation_store.sqlite")
p.add_argument("--crosswalk", type=Path, help="private approved versioned 11M identity crosswalk manifest")
p.add_argument("--output", type=Path, default=Path.home() / ".config/ipo-radar/experiments/task11i")
p.add_argument("--verify", action="store_true", help="verify existing artifact hashes against source and schedule")
a = p.parse_args()
validate_private_output(a.output)
events = json.loads(a.events.read_text())
if not a.crosswalk:
    raise SystemExit("--crosswalk must point to an approved versioned 11M crosswalk manifest")
crosswalk, crosswalk_manifest = load_approved_crosswalk(a.crosswalk)
schedule_sha = hashlib.sha256(a.events.read_bytes()).hexdigest()
if crosswalk_manifest.get("schedule_sha256") != schedule_sha:
    raise SystemExit("crosswalk manifest was prepared for a different schedule")
obs, store_hash = read_store(a.store)
rows, manifest = build_dataset(events, obs, crosswalk)
manifest.update({"source_store_sha256": store_hash, "schedule_sha256": hashlib.sha256(a.events.read_bytes()).hexdigest(),
                  "crosswalk_sha256": hashlib.sha256(a.crosswalk.read_bytes()).hexdigest(),
                  "schedule_manifest_sha256": crosswalk_manifest.get("schedule_manifest_sha256"),
                 "dataset_sha256": hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()})
if a.verify:
    existing = json.loads((a.output / "manifest.json").read_text())
    if existing != manifest or json.loads((a.output / "dataset.json").read_text()) != rows:
        raise SystemExit("verification failed: source-derived content differs")
    print("verified", manifest["dataset_sha256"])
else:
    write_private(rows, manifest, a.output)
    print(json.dumps({"events": manifest["event_count"], "eligible_events": manifest["eligible_event_count"], "dataset_sha256": manifest["dataset_sha256"]}))
