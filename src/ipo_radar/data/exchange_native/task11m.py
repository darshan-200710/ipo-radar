"""Versioned, evidence-gated identity and schedule manifests for Task 11M.

The module validates supplied evidence metadata; it does not establish that a
reviewer or source is trustworthy. Admission therefore requires explicit,
independently reviewed source references and is fail-closed by default.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ipo_radar.data.exchange_native.task11i import STAGES, _dt, validate_private_output

MANIFEST_VERSION = "11m-identity-schedule-v1"


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _valid_hash(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_event_schedule(events: list[dict]) -> list[str]:
    """Return aggregate-safe errors; require explicit UTC prediction-stage cutoffs."""
    errors: list[str] = []
    if not events:
        return ["empty_schedule"]
    seen: set[str] = set()
    for event in events:
        event_id = str(event.get("canonical_ipo_id") or "").strip()
        if not event_id or event_id in seen:
            errors.append("blank_or_duplicate_canonical_event_id")
            continue
        seen.add(event_id)
        cutoffs = event.get("cutoffs_utc")
        if not isinstance(cutoffs, dict):
            errors.append("missing_stage_cutoffs")
            continue
        parsed = {}
        for stage in STAGES:
            value = cutoffs.get(stage)
            dt = _dt(value)
            explicit_utc = False
            if isinstance(value, str):
                try:
                    raw_dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    explicit_utc = raw_dt.tzinfo is not None and raw_dt.utcoffset() == timedelta(0)
                except ValueError:
                    pass
            if dt is None or not explicit_utc:
                errors.append(f"invalid_or_missing_{stage}_cutoff")
            else:
                parsed[stage] = dt
        if len(parsed) == len(STAGES) and not (parsed["day1"] <= parsed["day2"] <= parsed["close"]):
            errors.append("nonmonotonic_stage_cutoffs")
    return errors


def _valid_source(source: Any, *, evidence_type: str) -> bool:
    return (
        isinstance(source, dict)
        and _nonempty(source.get("source_id"))
        and _valid_hash(source.get("sha256"))
        and _dt(source.get("published_at_utc")) is not None
        and _dt(source.get("available_at_utc")) is not None
        and source.get("evidence_type") == evidence_type
    )


def evaluate_mapping(mapping: dict, events_by_id: dict[str, dict]) -> tuple[str, list[str], list[str]]:
    """Return status, reason codes and provider IDs; never approves on issuer name alone."""
    reasons: list[str] = []
    canonical_id = str(mapping.get("canonical_ipo_id") or "")
    event = events_by_id.get(canonical_id)
    if event is None:
        reasons.append("event_not_in_schedule")

    issuer = mapping.get("issuer_identity")
    if not isinstance(issuer, dict) or not any(_nonempty(issuer.get(k)) for k in ("cin", "isin")):
        reasons.append("stable_issuer_identifier_missing")
    exchange_ids = mapping.get("exchange_identifiers")
    if not isinstance(exchange_ids, list) or not exchange_ids:
        reasons.append("exchange_event_identifier_missing")
        exchange_ids = []
    provider_ids: list[str] = []
    seen_exchange_ids: set[tuple[str, str]] = set()
    for item in exchange_ids:
        if not isinstance(item, dict) or not all(_nonempty(item.get(k)) for k in ("exchange", "provider_ipo_id", "issue_number")):
            reasons.append("invalid_exchange_event_identifier")
            continue
        provider_id = str(item["provider_ipo_id"]).strip()
        exchange_key = (str(item["exchange"]).strip().lower(), provider_id)
        if exchange_key in seen_exchange_ids:
            reasons.append("duplicate_exchange_event_identifier")
        seen_exchange_ids.add(exchange_key)
        provider_ids.append(provider_id)
        # Event identifiers preserve exchange-specific listing identity; aliases are not deduplicated.

    evidence = mapping.get("evidence") if isinstance(mapping.get("evidence"), dict) else {}
    identity_evidence = evidence.get("issuer_identity")
    event_evidence = evidence.get("exact_listing_event")
    publication_evidence = evidence.get("first_publication")
    if not _valid_source(identity_evidence, evidence_type="stable_issuer_identity"):
        reasons.append("issuer_identity_evidence_unverified")
    if not _valid_source(event_evidence, evidence_type="exact_exchange_listing_event"):
        reasons.append("exact_event_evidence_unverified")
    if not _valid_source(publication_evidence, evidence_type="first_publication_proof"):
        reasons.append("first_publication_evidence_unverified")

    reviewer = mapping.get("review") if isinstance(mapping.get("review"), dict) else {}
    reviewers = reviewer.get("reviewer_ids") if isinstance(reviewer.get("reviewer_ids"), list) else []
    reviewers = {str(x).strip() for x in reviewers if _nonempty(x)}
    if len(reviewers) < 2:
        reasons.append("independent_review_missing")
    if reviewer.get("issuer_identity_verified") is not True:
        reasons.append("issuer_identity_not_approved")
    if reviewer.get("exact_event_verified") is not True:
        reasons.append("exact_listing_event_not_approved")
    if reviewer.get("publication_time_verified") is not True:
        reasons.append("publication_time_not_approved")

    # Publication proof and every retained amendment must be available by the
    # earliest stage cutoff; later evidence cannot be backdated into prediction.
    if event is not None:
        cutoffs = [_dt((event.get("cutoffs_utc") or {}).get(stage)) for stage in STAGES]
        earliest = min((x for x in cutoffs if x is not None), default=None)
        for label, source in (("issuer_identity", identity_evidence), ("exact_listing_event", event_evidence),
                              ("first_publication", publication_evidence)):
            if isinstance(source, dict):
                available = _dt(source.get("available_at_utc"))
                published = _dt(source.get("published_at_utc"))
                if not available or not published or published > available:
                    reasons.append(f"{label}_clock_invalid")
                elif earliest is not None and available > earliest:
                    reasons.append(f"{label}_after_earliest_stage_cutoff")

    amendments = mapping.get("amendments")
    if amendments is None:
        amendments = []
    if not isinstance(amendments, list):
        reasons.append("amendment_history_invalid")
        amendments = []
    seen_hashes: set[str] = set()
    previous_publication = None
    for amendment in amendments:
        if not isinstance(amendment, dict) or not _valid_hash(amendment.get("sha256")):
            reasons.append("amendment_hash_missing")
            continue
        digest = amendment["sha256"]
        if digest in seen_hashes:
            reasons.append("duplicate_amendment_revision")
        seen_hashes.add(digest)
        if not _nonempty(amendment.get("revision_id")) or not _nonempty(amendment.get("exchange")):
            reasons.append("amendment_identity_missing")
        if not _valid_source(amendment.get("source"), evidence_type="published_amendment"):
            reasons.append("amendment_publication_evidence_unverified")
        else:
            src = amendment["source"]
            published, available = _dt(src.get("published_at_utc")), _dt(src.get("available_at_utc"))
            if published and available and published > available:
                reasons.append("amendment_clock_invalid")
            if published and previous_publication and published < previous_publication:
                reasons.append("amendment_order_invalid")
            if published:
                previous_publication = published

    return ("approved" if not reasons else "quarantined" if mapping.get("quarantine") is True else "pending_review"), sorted(set(reasons)), sorted(set(provider_ids))


def prepare_manifests(schedule: list[dict], candidates: dict, *, schedule_sha256: str,
                      candidate_sha256: str, created_at_utc: str | None = None) -> tuple[dict, dict]:
    schedule_errors = validate_event_schedule(schedule)
    if schedule_errors:
        raise ValueError("schedule validation failed: " + ",".join(sorted(set(schedule_errors))))
    if not _valid_hash(schedule_sha256) or not _valid_hash(candidate_sha256):
        raise ValueError("input SHA-256 invalid")
    mappings = candidates.get("mappings") if isinstance(candidates, dict) else None
    if not isinstance(mappings, list):
        raise ValueError("crosswalk candidates require a mappings array")
    event_ids = [str(e["canonical_ipo_id"]) for e in schedule]
    events_by_id = {str(e["canonical_ipo_id"]): e for e in schedule}
    if len(set(event_ids)) != len(event_ids):
        raise ValueError("duplicate event IDs in schedule")
    seen: set[str] = set()
    statuses = []
    all_provider_owners: dict[str, set[str]] = {}
    for mapping in mappings:
        if not isinstance(mapping, dict):
            raise ValueError("mapping entries must be objects")
        canonical_id = str(mapping.get("canonical_ipo_id") or "").strip()
        if not canonical_id or canonical_id in seen:
            raise ValueError("blank or duplicate mapping canonical ID")
        seen.add(canonical_id)
        status, reasons, provider_ids = evaluate_mapping(mapping, events_by_id)
        statuses.append({"canonical_ipo_id": canonical_id, "status": status, "reason_codes": reasons,
                         "provider_ids": provider_ids})
        for provider_id in provider_ids:
            all_provider_owners.setdefault(provider_id, set()).add(canonical_id)
    ambiguous_provider_ids = {pid for pid, owners in all_provider_owners.items() if len(owners) > 1}
    for status in statuses:
        if ambiguous_provider_ids.intersection(status["provider_ids"]):
            status["status"] = "quarantined"
            status["reason_codes"] = sorted(set(status["reason_codes"]) | {"ambiguous_provider_identifier"})
    now = created_at_utc or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    schedule_manifest = {
        "manifest_version": MANIFEST_VERSION,
        "created_at_utc": now,
        "schedule_sha256": schedule_sha256,
        "event_count": len(schedule),
        "events": schedule,
        "cutoff_policy": "explicit UTC day1 <= day2 <= close; prediction features available by their named stage cutoff",
    }
    crosswalk_manifest = {
        "manifest_version": MANIFEST_VERSION,
        "created_at_utc": now,
        "schedule_manifest_sha256": sha256_bytes(json.dumps(schedule_manifest, sort_keys=True, separators=(",", ":")).encode()),
        "schedule_manifest": schedule_manifest,
        "schedule_sha256": schedule_sha256,
        "candidate_crosswalk_sha256": candidate_sha256,
        "mapping_count": len(statuses),
        "approved_mapping_count": sum(x["status"] == "approved" for x in statuses),
        "quarantined_mapping_count": sum(x["status"] == "quarantined" for x in statuses),
        "pending_mapping_count": sum(x["status"] == "pending_review" for x in statuses),
        "mappings": statuses,
        # Retain stable IDs, exchange aliases, issuer identifiers and amendment
        # lineage only in the private, permission-restricted manifest.
        "mapping_records": mappings,
        "approval_policy": "stable issuer ID + exact exchange event + cutoff-valid first-publication proof + two independent reviewers",
    }
    return schedule_manifest, crosswalk_manifest


def load_approved_crosswalk(path: Path) -> tuple[dict[str, list[str]], dict]:
    """Read a 11M manifest and project only its approved provider-ID mappings."""
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("manifest_version") != MANIFEST_VERSION:
        raise ValueError("11I CLI requires a versioned 11M identity crosswalk manifest")
    schedule_manifest = manifest.get("schedule_manifest")
    if (not isinstance(schedule_manifest, dict)
        or schedule_manifest.get("manifest_version") != MANIFEST_VERSION
        or not _valid_hash(manifest.get("schedule_sha256"))
        or not _valid_hash(manifest.get("candidate_crosswalk_sha256"))
        or sha256_bytes(json.dumps(schedule_manifest, sort_keys=True, separators=(",", ":")).encode())
        != manifest.get("schedule_manifest_sha256")
        or schedule_manifest.get("schedule_sha256") != manifest.get("schedule_sha256")):
        raise ValueError("crosswalk schedule manifest hash/version mismatch")
    events = schedule_manifest.get("events")
    if not isinstance(events, list) or validate_event_schedule(events):
        raise ValueError("crosswalk schedule is missing or invalid")
    records = manifest.get("mapping_records")
    recorded_statuses = manifest.get("mappings")
    if not isinstance(records, list) or not isinstance(recorded_statuses, list):
        raise ValueError("crosswalk evidence records or statuses are missing")
    event_by_id = {str(item["canonical_ipo_id"]): item for item in events}
    recomputed = []
    owner: dict[str, set[str]] = {}
    seen_canonical: set[str] = set()
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("crosswalk evidence record is malformed")
        status, reasons, ids = evaluate_mapping(record, event_by_id)
        canonical_id = str(record.get("canonical_ipo_id") or "")
        if not canonical_id or canonical_id in seen_canonical:
            raise ValueError("crosswalk evidence records contain blank or duplicate canonical IDs")
        seen_canonical.add(canonical_id)
        recomputed.append({"canonical_ipo_id": canonical_id, "status": status,
                           "reason_codes": reasons, "provider_ids": ids})
        for provider_id in ids:
            owner.setdefault(provider_id, set()).add(canonical_id)
    ambiguous = {pid for pid, ids in owner.items() if len(ids) > 1}
    for row in recomputed:
        if ambiguous.intersection(row["provider_ids"]):
            row["status"] = "quarantined"
            row["reason_codes"] = sorted(set(row["reason_codes"]) | {"ambiguous_provider_identifier"})
    if recomputed != recorded_statuses:
        raise ValueError("crosswalk approval status/reason codes do not match evidence")
    expected_counts = {
        "mapping_count": len(recomputed),
        "approved_mapping_count": sum(item["status"] == "approved" for item in recomputed),
        "quarantined_mapping_count": sum(item["status"] == "quarantined" for item in recomputed),
        "pending_mapping_count": sum(item["status"] == "pending_review" for item in recomputed),
    }
    if any(manifest.get(key) != value for key, value in expected_counts.items()):
        raise ValueError("crosswalk mapping counts differ from validated evidence")
    approved = manifest.get("approved_mappings")
    if not isinstance(approved, list):
        raise ValueError("crosswalk manifest has no approved_mappings")
    output: dict[str, list[str]] = {}
    owners: dict[str, str] = {}
    for item in approved:
        if not isinstance(item, dict) or item.get("status") != "approved":
            raise ValueError("approved_mappings contains a non-approved record")
        canonical = str(item.get("canonical_ipo_id") or "").strip()
        ids = item.get("provider_ids")
        if not canonical or not isinstance(ids, list) or not ids:
            raise ValueError("approved mapping lacks canonical/provider IDs")
        if canonical in output:
            raise ValueError("duplicate approved canonical ID")
        for provider_id in ids:
            provider_id = str(provider_id).strip()
            if not provider_id or (provider_id in owners and owners[provider_id] != canonical):
                raise ValueError("ambiguous or blank approved provider ID")
            owners[provider_id] = canonical
        output[canonical] = ids
    expected_approved = [
        {"canonical_ipo_id": item["canonical_ipo_id"], "provider_ids": item["provider_ids"], "status": item["status"]}
        for item in recomputed if item["status"] == "approved"
    ]
    if approved != expected_approved or manifest.get("approved_mapping_count") != len(expected_approved):
        raise ValueError("approved mapping projection/count differs from validated evidence")
    return output, manifest


def readiness_summary(events: list[dict], observations: list[dict], crosswalk: dict[str, list[str]], statuses: list[dict]) -> dict:
    """Aggregate cutoff-valid observation coverage without claiming dataset eligibility."""
    event_ids = {str(e["canonical_ipo_id"]): e for e in events}
    by_status = {str(m.get("canonical_ipo_id")): m.get("status") for m in statuses}
    stage_counts = {stage: {"events_with_any_point_in_time_observation": 0,
                            "events_without_point_in_time_observations": 0} for stage in STAGES}
    mapped = {event_id for event_id in event_ids if event_id in crosswalk and by_status.get(event_id) == "approved"}
    for event_id, event in event_ids.items():
        provider_ids = set(map(str, crosswalk.get(event_id, []))) if event_id in mapped else set()
        matched = [r for r in observations if str(r.get("ipo_id") or "") in provider_ids]
        for stage in STAGES:
            cutoff = _dt((event.get("cutoffs_utc") or {}).get(stage))
            found = False
            if cutoff is not None:
                for row in matched:
                    source = _dt(row.get("source_time_utc") or row.get("source_time"))
                    available = _dt(row.get("available_at_utc") or row.get("observed_at_utc"))
                    if (row.get("acquisition_mode") == "live_http" and row.get("fingerprint")
                        and source and available and source <= available <= cutoff):
                        found = True
                        break
            field = ("events_with_any_point_in_time_observation" if found
                     else "events_without_point_in_time_observations")
            stage_counts[stage][field] += 1
    return {"scheduled_events": len(events), "approved_mapping_events": len(mapped),
            "unmapped_or_unapproved_events": len(events) - len(mapped), "stage_readiness": stage_counts,
            "dataset_eligibility": "not_computed",
            "dataset_generated": False}


def write_private_manifests(output: Path, schedule_manifest: dict, crosswalk_manifest: dict) -> None:
    validate_private_output(output)
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    os.chmod(output, 0o700)
    # External summaries deliberately contain hashes and reason codes, not raw source files.
    crosswalk_manifest = dict(crosswalk_manifest)
    crosswalk_manifest["approved_mappings"] = [
        {"canonical_ipo_id": item["canonical_ipo_id"], "provider_ids": item["provider_ids"], "status": item["status"]}
        for item in crosswalk_manifest["mappings"] if item["status"] == "approved"
    ]
    for name, value in (("schedule_manifest.json", schedule_manifest), ("crosswalk_manifest.json", crosswalk_manifest)):
        path = output / name
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
            f.write("\n")
