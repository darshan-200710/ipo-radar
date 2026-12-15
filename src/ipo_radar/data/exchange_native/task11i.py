"""Private, fail-closed day-stage dataset from genuine observation-store records."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "11i-observation-dataset-v1"
STAGES = ("day1", "day2", "close")


def validate_private_output(output: Path) -> None:
    repository_root = Path(__file__).resolve().parents[4]
    if output.resolve().is_relative_to(repository_root):
        raise ValueError("private artifacts must be outside the repository")


def _dt(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return d.astimezone(timezone.utc) if d.tzinfo else None
    except ValueError:
        return None


def build_dataset(events: list[dict], observations: list[dict], crosswalk: dict[str, list[str]] | None = None) -> tuple[list[dict], dict]:
    """Events require explicit cutoffs; only an audited crosswalk joins provider IDs."""
    crosswalk = crosswalk or {}
    seen_events = set()
    for event in events:
        event_id = str(event.get("canonical_ipo_id") or "").strip()
        if not event_id or event_id in seen_events:
            raise ValueError("blank or duplicate canonical event ID")
        if event_id != str(event.get("canonical_ipo_id")):
            raise ValueError("canonical event ID must not contain surrounding whitespace")
        seen_events.add(event_id)
    owner = {}
    for canonical_id, ids in crosswalk.items():
        if not str(canonical_id).strip() or not ids or any(not str(x).strip() for x in ids):
            raise ValueError("crosswalk contains blank IDs")
        if len(set(map(str, ids))) != len(ids):
            raise ValueError("crosswalk contains duplicate provider IDs")
        for provider_id in ids:
            if str(provider_id) in owner and owner[str(provider_id)] != canonical_id:
                raise ValueError("ambiguous provider ID maps to multiple canonical events")
            owner[str(provider_id)] = canonical_id
    out, statuses = [], []
    for event in sorted(events, key=lambda x: str(x.get("canonical_ipo_id", ""))):
        event_id = str(event.get("canonical_ipo_id") or "")
        if not event_id:
            continue
        provider_ids = set(map(str, crosswalk.get(event_id, [])))
        matched = [r for r in observations if str(r.get("ipo_id") or "") in provider_ids]
        mapping_status = "mapped" if provider_ids else "unmatched"
        event_status = {"canonical_ipo_id": event_id, "mapping_status": mapping_status,
                        "observed_coverage_status": "observed" if matched else "no_observations_for_mapping",
                        "row_count": 0, "stages": {}}
        stage_values = {}
        for stage in STAGES:
            cutoff = _dt((event.get("cutoffs_utc") or {}).get(stage))
            eligible = []
            if cutoff:
                for r in matched:
                    src, avail = _dt(r.get("source_time_utc") or r.get("source_time")), _dt(r.get("available_at_utc") or r.get("observed_at_utc"))
                    if not src or not avail or src > avail or src > cutoff or avail > cutoff:
                        continue
                    if r.get("acquisition_mode") != "live_http" or not r.get("fingerprint"):
                        continue
                    eligible.append((src, avail, r))
            # Latest available revision per provider/category/scope, without looking beyond cutoff.
            chosen = {}
            for src, avail, row in sorted(eligible, key=lambda x: (x[1], x[0], str(x[2].get("fingerprint")))):
                key = (row.get("provider"), row.get("category"), row.get("semantic_scope"))
                chosen[key] = (src, avail, row)
            vals = []
            for key, (src, avail, r) in sorted(chosen.items(), key=lambda x: tuple(map(str, x[0]))):
                vals.append({"provider": key[0], "provider_ipo_id": r.get("ipo_id"), "category": key[1], "semantic_scope": key[2], "value": r.get("value"),
                             "unit": r.get("unit"), "denominator_scope": r.get("denominator_scope"),
                             "anchor_scope": r.get("anchor_scope"), "consolidation_scope": r.get("consolidation_scope"),
                             "source_time_utc": src.isoformat(), "available_at_utc": avail.isoformat(),
                             "quantity_bid": r.get("quantity_bid", (r.get("payload") or {}).get("quantity_bid")),
                             "quantity_offered": r.get("quantity_offered", (r.get("payload") or {}).get("quantity_offered")),
                             "revision_id": r.get("fingerprint")})
            # Never infer a zero or a derived delta from missing / incomparable observations.
            categories = {str(v["category"]) for v in vals}
            status = "eligible" if vals else "incomplete_no_eligible_observations"
            event_status["stages"][stage] = {"status": status, "eligible_rows": len(vals)}
            row = {"canonical_ipo_id": event_id, "stage": stage, "cutoff_utc": cutoff.isoformat() if cutoff else None,
                   "status": status, "category_count": len(categories), "observations": vals}
            out.append(row)
            stage_values[stage] = vals
            if vals: event_status["row_count"] += len(vals)
        prior = None
        prior_deltas = None
        for stage_row in out[-len(STAGES):]:
            deltas = []
            current = {(v["provider"], v["category"], v["semantic_scope"]): v for v in stage_row["observations"]}
            if prior is not None:
                for key, now in current.items():
                    before = prior.get(key)
                    comparable = before is not None and all(before.get(k) == now.get(k) for k in
                        ("unit", "denominator_scope", "anchor_scope", "consolidation_scope"))
                    numeric = isinstance(now["value"], (int, float)) and not isinstance(now["value"], bool) and before and isinstance(before["value"], (int, float)) and not isinstance(before["value"], bool)
                    deltas.append({"provider": key[0], "category": key[1], "semantic_scope": key[2],
                                   "status": "supported" if comparable and numeric else "unsupported_or_incomplete",
                                   "delta": now["value"] - before["value"] if comparable and numeric else None})
            accelerations = []
            current_deltas = {(d["provider"], d["category"], d["semantic_scope"]): d for d in deltas}
            if prior_deltas is not None:
                for key, delta in current_deltas.items():
                    previous_delta = prior_deltas.get(key)
                    comparable_pair = previous_delta and delta["status"] == previous_delta["status"] == "supported"
                    accelerations.append({"provider": key[0], "category": key[1], "semantic_scope": key[2],
                                          "status": "supported" if comparable_pair else "unsupported_or_incomplete",
                                          "acceleration": delta["delta"] - previous_delta["delta"] if comparable_pair else None})
            # Participation ratios require genuine raw bids and a shared denominator within provider/scope.
            participation = []
            groups = {}
            summary_rows = []
            for v in stage_row["observations"]:
                group_key = (v["provider"], v["semantic_scope"], v["denominator_scope"])
                if str(v["category"]).lower() in ("sub_total", "total"):
                    summary_rows.append((group_key, v))
                else:
                    groups.setdefault(group_key, []).append(v)
            for (provider, scope, denominator), values in groups.items():
                distinct_categories = {v["category"] for v in values}
                valid = denominator not in (None, "", "unknown") and len(distinct_categories) > 1 and all(
                    isinstance(v["quantity_bid"], (int, float)) and not isinstance(v["quantity_bid"], bool) and v["quantity_bid"] >= 0
                    for v in values)
                total = sum(v["quantity_bid"] for v in values) if valid else 0
                for v in values:
                    participation.append({"provider": provider, "category": v["category"], "semantic_scope": scope,
                                         "status": "supported" if valid and total > 0 else "unsupported_common_denominator_quantities_required",
                                         "share": v["quantity_bid"] / total if valid and total > 0 else None})
            for (provider, scope, _), v in summary_rows:
                participation.append({"provider": provider, "category": v["category"], "semantic_scope": scope,
                                      "status": "unsupported_summary_total_excluded", "share": None})
            stage_row["changes"] = deltas
            stage_row["acceleration"] = accelerations
            stage_row["category_participation"] = participation
            prior = current
            prior_deltas = current_deltas
        statuses.append(event_status)
    manifest = {"dataset_version": VERSION, "event_count": len(statuses), "eligible_event_count": sum(x["row_count"] > 0 for x in statuses),
                "events": statuses, "revision_policy": "latest available_at <= cutoff per provider/category/scope; source_time <= available_at <= cutoff",
                "feature_policy": "changes require adjacent comparable samples; acceleration requires two supported adjacent changes; participation requires common-denominator raw quantities"}
    return out, manifest


def read_store(path: Path) -> tuple[list[dict], str]:
    if not path.is_file() or path.is_symlink(): raise ValueError("observation store missing or unsafe")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    uri = f"file:{path.resolve()}?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as db:
        db.row_factory = sqlite3.Row
        rows = [json.loads(r[0]) for r in db.execute("select record_json from provider_observations order by observed_at_utc,rowid")]
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("observation store changed during immutable read")
    return rows, digest


def write_private(rows: list[dict], manifest: dict, output: Path) -> None:
    validate_private_output(output)
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700); os.chmod(output.parent, 0o700)
    output.mkdir(mode=0o700, exist_ok=True); os.chmod(output, 0o700)
    for name, data in (("dataset.json", rows), ("manifest.json", manifest)):
        path = output / name
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as f: json.dump(data, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
