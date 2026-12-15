#!/usr/bin/env python3
"""Private 11B blocker replay for the frozen 25-row 11A pilot.

Reads only the frozen pilot, its summary and the audited baseline. It never
writes a dataset, imports a row, calls the network or changes coverage. All
counterfactual dates/bands exist only in this report and are explicitly marked
hypothetical. The output must stay outside the repository.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PRIVATE = Path.home() / ".config/ipo-radar/experiments"
DEFAULT_MANIFEST = DEFAULT_PRIVATE / "task11b/document-manifest.json"
STAGES = ("pre_open", "day1", "day2", "close", "pre_listing")
CORE_RAW = {
    "pre_open": ("price_low", "price_high", "issue_size_m", "lot_size", "fresh_issue_pct", "idx_ret_20d"),
    "day1": ("sub_total_d1", "sub_qib_d1"),
    "day2": ("sub_total_d2", "sub_qib_d2"),
    "close": ("sub_total", "sub_qib", "sub_retail"),
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def number(value) -> float | None:
    if value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(result) else result


def date_value(value) -> date | None:
    if value is None or value == "":
        return None
    # pandas NaT subclasses datetime and its .date() returns NaT, so reject it first.
    try:
        if value != value:  # NaN / NaT
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value)
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None


def cutoff_availability(open_date, close_date, listing_date) -> dict[str, bool]:
    from ipo_radar.model import cutoffs

    points = cutoffs.compute_issue_cutoffs(open_date, close_date, listing_date)
    return {stage: bool(point.available) for stage, point in points.items()}


def core_ready(row: dict, stage: str) -> bool:
    """Cumulative core-feature readiness using raw audited inputs only."""
    required = list(CORE_RAW["pre_open"])
    if stage in ("day1", "day2", "close", "pre_listing"):
        required += list(CORE_RAW["day1"])
    if stage in ("day2", "close", "pre_listing"):
        required += list(CORE_RAW["day2"])
    if stage in ("close", "pre_listing"):
        required += list(CORE_RAW["close"])
    if stage == "pre_listing":
        required.append("listing_date")
    return all(number(row.get(name)) is not None if name != "listing_date" else date_value(row.get(name)) is not None
               for name in required)


def stage_map(row: dict) -> dict[str, bool]:
    cutoffs = cutoff_availability(row.get("open_date"), row.get("close_date"), row.get("listing_date"))
    return {stage: cutoffs[stage] and core_ready(row, stage) for stage in STAGES}


def blockers(row: dict, document: dict | None = None) -> list[str]:
    out = []
    if date_value(row.get("open_date")) is None:
        out.append("missing_open_date")
    if date_value(row.get("close_date")) is None:
        out.append("missing_close_date")
    if number(row.get("price_low")) is None or number(row.get("price_high")) is None:
        out.append("missing_price_band")
    if number(row.get("fresh_issue_pct")) is None:
        out.append("missing_fresh_issue_pct")
    context = ("idx_ret_5d", "idx_ret_20d", "idx_vol_20d", "vix_level")
    if any(number(row.get(name)) is None for name in context):
        out.append("missing_market_context")
    if number(row.get("sub_total_d1")) is None or number(row.get("sub_qib_d1")) is None:
        out.append("missing_day1_subscription")
    if number(row.get("sub_total_d2")) is None or number(row.get("sub_qib_d2")) is None:
        out.append("missing_day2_subscription")
    if number(row.get("sub_total")) is None or number(row.get("sub_qib")) is None or number(row.get("sub_retail")) is None:
        out.append("missing_close_subscription")
    if document is not None and document.get("quarantined"):
        out.append("quarantined_document_identity_conflict")
    elif document is not None and not document.get("reused_11a"):
        out.append("document_terms_pending_exact_join")
        if not document.get("publication_time_verified"):
            out.append("publication_time_unverified")
    elif row.get("recovery"):
        out.append("provisional_event_join")
        if not row["recovery"].get("publication_time_verified"):
            out.append("publication_time_unverified")
    else:
        out.append("no_reused_document")
        out.append("source_discovery_required")
    return out


def apply_candidate(row: dict) -> dict:
    out = dict(row)
    recovery = row.get("recovery") or {}
    if recovery:
        out["open_date"] = recovery.get("open_date") or out.get("open_date")
        out["close_date"] = recovery.get("close_date") or out.get("close_date")
        if number(recovery.get("price_low")) is not None and number(recovery.get("price_high")) is not None:
            out["price_low"] = recovery["price_low"]
            out["price_high"] = recovery["price_high"]
    return out


def apply_full_terms(row: dict) -> dict:
    """Hypothetical date and band repair only; never subscription/context/publication.

    Missing dates are derived from a known neighbour with naive calendar
    arithmetic and are explicitly hypothetical. A Monday listing can leave a
    one-session window, so `day2` may stay unavailable even after repair.
    """
    out = dict(row)
    open_d = date_value(out.get("open_date"))
    close_d = date_value(out.get("close_date"))
    listing = date_value(out.get("listing_date"))
    if open_d is None:
        if close_d is not None:
            open_d = close_d - timedelta(days=2)
        elif listing is not None:
            open_d = listing - timedelta(days=3)
    if close_d is None:
        if open_d is not None:
            close_d = open_d + timedelta(days=2)
        elif listing is not None:
            close_d = listing - timedelta(days=1)
    if open_d is not None and close_d is not None:
        if close_d < open_d:
            close_d = open_d + timedelta(days=2)
        if listing is not None and close_d >= listing:
            close_d = listing - timedelta(days=1)
        if open_d > close_d:
            open_d = close_d - timedelta(days=2)
    if open_d is not None:
        out["open_date"] = open_d.isoformat()
    if close_d is not None:
        out["close_date"] = close_d.isoformat()
    if number(out.get("price_low")) is None or number(out.get("price_high")) is None:
        price = number(row.get("issue_price"))
        if price is not None:
            out["price_low"] = price
            out["price_high"] = price
    return out


def apply_document(row: dict, document: dict) -> dict:
    """Apply reviewed candidate terms from an official document; never approve the join."""
    out = dict(row)
    open_d = date_value(document.get("issue_open"))
    close_d = date_value(document.get("issue_close"))
    if open_d is not None:
        out["open_date"] = open_d.isoformat()
    if close_d is not None:
        out["close_date"] = close_d.isoformat()
    low = number(document.get("price_low"))
    high = number(document.get("price_high"))
    if low is not None and high is not None:
        out["price_low"] = low
        out["price_high"] = high
    price = number(document.get("issue_price"))
    if price is not None:
        out["issue_price"] = price
    return out


def load_documents(path: Path, pilot: list[dict]) -> tuple[dict[str, dict], dict]:
    """Load and validate the private 11B document manifest, keeping it outside Git."""
    if not path.exists():
        return {}, {"available": False}
    manifest = load_json(path)
    documents = manifest.get("documents")
    if not isinstance(documents, list):
        raise SystemExit("document manifest has no documents list")
    pilot_ids = {str(row.get("ipo_id")) for row in pilot}
    by_id: dict[str, dict] = {}
    for document in documents:
        ipo_id = str(document.get("ipo_id"))
        if ipo_id in by_id:
            raise SystemExit(f"duplicate document entry for {ipo_id}")
        if ipo_id not in pilot_ids:
            raise SystemExit(f"document ipo_id is not in the frozen pilot: {ipo_id}")
        if document.get("quarantined") or document.get("reused_11a"):
            by_id[ipo_id] = document
            continue
        doc_path = Path(str(document.get("path", ""))).expanduser()
        if not doc_path.is_file():
            raise SystemExit(f"document file is missing: {doc_path}")
        doc_path = doc_path.resolve()
        if doc_path.is_relative_to(ROOT):
            raise SystemExit("11B documents must stay outside the repository")
        if digest(doc_path) != document.get("sha256"):
            raise SystemExit(f"document hash mismatch: {doc_path.name}")
        by_id[ipo_id] = document
    expected_no_doc = pilot_ids - set(by_id)
    declared_no_doc = {str(item.get("ipo_id")) for item in manifest.get("no_document", [])}
    if expected_no_doc != declared_no_doc:
        raise SystemExit("no-document list does not match the frozen pilot")
    return by_id, {
        "available": True,
        "path": str(path.resolve()),
        "sha256": digest(path),
        "documents": len(documents),
        "reused_11a": sum(1 for document in documents if document.get("reused_11a")),
        "new_documents": sum(1 for document in documents if not document.get("reused_11a")),
        "quarantined": sum(1 for document in documents if document.get("quarantined")),
        "viable_documents": sum(1 for document in documents if not document.get("quarantined")),
        "review_status": manifest.get("review_status"),
    }


def tally(rows: list[dict], stages_fn) -> dict[str, int]:
    counts = Counter()
    for row in rows:
        for stage, ready in stages_fn(row).items():
            if ready:
                counts[stage] += 1
    return {stage: counts[stage] for stage in STAGES}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path,
                        default=DEFAULT_PRIVATE / "task11a/pilot-rows.json")
    parser.add_argument("--summary", type=Path,
                        default=DEFAULT_PRIVATE / "task11a/summary.json")
    parser.add_argument("--audited", type=Path,
                        default=ROOT / "data/processed/ipos.audited-v2.parquet")
    parser.add_argument("--documents", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path,
                        default=DEFAULT_PRIVATE / "task11b/blocker-analysis.json")
    args = parser.parse_args()

    output = args.output.expanduser().resolve()
    if output.is_relative_to(ROOT):
        raise SystemExit("private 11B evidence must stay outside the repository")
    os.umask(0o077)
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    output.parent.chmod(0o700)

    pilot = load_json(args.pilot)
    summary = load_json(args.summary)
    if not isinstance(pilot, list) or len(pilot) != 25:
        raise SystemExit("expected the frozen 25-row pilot")
    audited_path = args.audited.resolve()
    audited_hash_before = digest(audited_path)
    if audited_hash_before != summary.get("source_hashes", {}).get(str(audited_path)):
        raise SystemExit("audited baseline hash differs from the 11A summary")

    import pandas as pd

    audited = pd.read_parquet(audited_path)
    indexed = [audited.iloc[int(row["audited_row_index"])].to_dict() for row in pilot]
    merged = []
    for pilot_row, audited_row in zip(pilot, indexed):
        combined = dict(audited_row)
        combined.update({key: value for key, value in pilot_row.items() if value is not None})
        combined["recovery"] = pilot_row.get("recovery")
        combined["company"] = pilot_row.get("company") or audited_row.get("company")
        combined["pilot_stratum"] = pilot_row.get("pilot_stratum")
        merged.append(combined)

    documents, document_meta = load_documents(args.documents, pilot)
    baseline_cutoffs = tally(merged, lambda row: cutoff_availability(
        row.get("open_date"), row.get("close_date"), row.get("listing_date")))
    baseline_ready = tally(merged, stage_map)
    candidate_rows = []
    for row in merged:
        candidate = apply_candidate(row)
        document = documents.get(str(row.get("ipo_id")))
        if document and not document.get("quarantined") and not document.get("reused_11a"):
            candidate = apply_document(candidate, document)
        candidate_rows.append(candidate)
    candidate_cutoffs = tally(candidate_rows, lambda row: cutoff_availability(
        row.get("open_date"), row.get("close_date"), row.get("listing_date")))
    candidate_ready = tally(candidate_rows, stage_map)
    hypothetical_rows = [apply_full_terms(row) for row in merged]
    hypothetical_cutoffs = tally(hypothetical_rows, lambda row: cutoff_availability(
        row.get("open_date"), row.get("close_date"), row.get("listing_date")))
    hypothetical_ready = tally(hypothetical_rows, stage_map)

    dispositions = []
    for row, candidate, hypothetical in zip(merged, candidate_rows, hypothetical_rows):
        document = documents.get(str(row.get("ipo_id")))
        publication_verified = bool((row.get("recovery") or {}).get("publication_time_verified")) or bool(
            (document or {}).get("publication_time_verified"))
        dispositions.append({
            "company": row.get("company"),
            "ipo_id": row.get("ipo_id"),
            "stratum": row.get("pilot_stratum"),
            "has_reused_document": bool(row.get("recovery")),
            "has_candidate_terms": bool(
                row.get("recovery") or (document is not None and not document.get("quarantined"))),
            "document_source": (
                "11a_reused" if document and document.get("reused_11a")
                else "11b_new" if document else None),
            "document": ({
                "issuer": document.get("issuer"),
                "type": document.get("document_type"),
                "exchange": document.get("exchange"),
                "url": document.get("url"),
                "sha256": document.get("sha256"),
                "issue_open": document.get("issue_open"),
                "issue_close": document.get("issue_close"),
                "price_low": document.get("price_low"),
                "price_high": document.get("price_high"),
                "issue_price": document.get("issue_price"),
                "band_basis": document.get("band_basis"),
                "publication_time_verified": bool(document.get("publication_time_verified")),
                "exact_event_join_approved": bool(document.get("exact_event_join_approved")),
                "quarantined": bool(document.get("quarantined")),
                "identity_status": document.get("identity_status"),
            } if document else None),
            "publication_time_verified": publication_verified,
            "exact_event_join_approved": False,
            "baseline_blockers": blockers(row),
            "blockers": blockers(candidate, document),
            "baseline_cutoffs": cutoff_availability(row.get("open_date"), row.get("close_date"), row.get("listing_date")),
            "candidate_cutoffs": cutoff_availability(candidate.get("open_date"), candidate.get("close_date"), candidate.get("listing_date")),
            "hypothetical_cutoffs": cutoff_availability(hypothetical.get("open_date"), hypothetical.get("close_date"), hypothetical.get("listing_date")),
            "baseline_ready": stage_map(row),
            "candidate_ready": stage_map(candidate),
            "hypothetical_ready": stage_map(hypothetical),
            "eligible_gain": 0,
        })

    audited_ids = set(audited["ipo_id"].astype(str))
    pilot_ids = {str(row.get("ipo_id")) for row in merged}
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "synthetic_or_hypothetical": False,
        "scope": "private read-only replay of the frozen 11A pilot; no dataset writes or network calls",
        "inputs": {
            "pilot_rows": str(args.pilot),
            "pilot_sha256": digest(args.pilot),
            "summary": str(args.summary),
            "summary_sha256": digest(args.summary),
            "audited": str(audited_path),
            "audited_sha256": audited_hash_before,
            **({"documents": document_meta["path"], "documents_sha256": document_meta["sha256"]}
               if document_meta.get("available") else {}),
        },
        "sample_rows": len(merged),
        "existing_audited_rows": len(pilot_ids & audited_ids),
        "unique_new_ipo_ids": len(pilot_ids - audited_ids),
        "document_search": document_meta,
        "baseline": {
            "cutoff_available": baseline_cutoffs,
            "core_ready": baseline_ready,
            "blocker_counts": dict(Counter(blocker for row in merged for blocker in blockers(row))),
        },
        "candidate_recoveries": {
            "documents_found": document_meta.get("documents", 0),
            "viable_documents": document_meta.get("viable_documents", 0),
            "quarantined_documents": document_meta.get("quarantined", 0),
            "no_document_rows": len(merged) - document_meta.get("documents", 0),
            "rows_with_11a_terms": sum(1 for row in merged if row.get("recovery")),
            "rows_with_new_document_terms": sum(
                1 for document in documents.values()
                if not document.get("reused_11a") and not document.get("quarantined")),
            "rows_with_candidate_terms": sum(
                1 for row in merged
                if row.get("recovery") or (
                    documents.get(str(row.get("ipo_id")))
                    and not documents[str(row.get("ipo_id"))].get("quarantined"))),
            "issue_windows_verified": sum(
                1 for document in documents.values()
                if not document.get("quarantined")
                and date_value(document.get("issue_open")) is not None
                and date_value(document.get("issue_close")) is not None),
            "bands_verified": sum(
                1 for document in documents.values()
                if not document.get("quarantined")
                and number(document.get("price_low")) is not None
                and number(document.get("price_high")) is not None),
            "final_issue_prices_verified": sum(
                1 for document in documents.values()
                if not document.get("quarantined") and number(document.get("issue_price")) is not None),
            "exact_event_joins_approved": 0,
            "publication_time_verified": sum(
                1 for row in merged
                if (row.get("recovery") or {}).get("publication_time_verified")
                or (documents.get(str(row.get("ipo_id"))) or {}).get("publication_time_verified")),
            "cutoff_available": candidate_cutoffs,
            "core_ready": candidate_ready,
            "blocker_counts": dict(Counter(
                blocker
                for row, candidate in zip(merged, candidate_rows)
                for blocker in blockers(candidate, documents.get(str(row.get("ipo_id")))))),
        },
        "hypothetical_date_and_band_repair": {
            "scope": "all 25 open/close dates and bands hypothetically repaired; subscriptions, market context and publication time are NOT fabricated",
            "cutoff_available": hypothetical_cutoffs,
            "core_ready": hypothetical_ready,
            "net_new_cutoff_rows": sum(
                1 for row, cand in zip(merged, hypothetical_rows)
                if cutoff_availability(cand.get("open_date"), cand.get("close_date"), cand.get("listing_date"))
                != cutoff_availability(row.get("open_date"), row.get("close_date"), row.get("listing_date"))),
            "net_new_core_ready_rows": sum(
                1 for row, cand in zip(merged, hypothetical_rows) if stage_map(cand) != stage_map(row)),
        },
        "decision": {
            "actual_exact_joins": summary.get("exact_event_joins_approved", 0),
            "actual_verified_precutoff_recoveries": summary.get("verified_precutoff_recoveries", 0),
            "actual_net_new_eligible_ipos": summary.get("actual_eligible_gain", 0),
            "all_pilot_rows_already_audited": len(pilot_ids - audited_ids) == 0,
            "documents_found": document_meta.get("documents", 0),
            "viable_candidate_rows": sum(
                1 for row in merged
                if row.get("recovery") or (
                    documents.get(str(row.get("ipo_id")))
                    and not documents[str(row.get("ipo_id"))].get("quarantined"))),
            "quarantined_rows": document_meta.get("quarantined", 0),
            "no_document_rows": len(merged) - document_meta.get("documents", 0),
            "unique_event_count_gain_from_terms": 0,
            "scale_bulk_acquisition": False,
            "next_blocker": "historical publication-time proof and stable identity joins; term recovery alone does not unlock subscription/context features",
        },
        "dispositions": dispositions,
    }
    text = json.dumps(report, indent=2)
    output.write_text(text + "\n", encoding="utf-8")
    output.chmod(0o600)
    audited_hash_after = digest(audited_path)
    if audited_hash_after != audited_hash_before:
        raise SystemExit("audited baseline changed during the replay")
    print(json.dumps({
        "output": str(output),
        "sample_rows": report["sample_rows"],
        "existing_audited_rows": report["existing_audited_rows"],
        "unique_new_ipo_ids": report["unique_new_ipo_ids"],
        "baseline_cutoff_available": report["baseline"]["cutoff_available"],
        "baseline_core_ready": report["baseline"]["core_ready"],
        "documents_found": report["candidate_recoveries"]["documents_found"],
        "viable_documents": report["candidate_recoveries"]["viable_documents"],
        "quarantined_documents": report["candidate_recoveries"]["quarantined_documents"],
        "no_document_rows": report["candidate_recoveries"]["no_document_rows"],
        "rows_with_candidate_terms": report["candidate_recoveries"]["rows_with_candidate_terms"],
        "issue_windows_verified": report["candidate_recoveries"]["issue_windows_verified"],
        "bands_verified": report["candidate_recoveries"]["bands_verified"],
        "candidate_cutoff_available": report["candidate_recoveries"]["cutoff_available"],
        "candidate_core_ready": report["candidate_recoveries"]["core_ready"],
        "hypothetical_cutoff_available": report["hypothetical_date_and_band_repair"]["cutoff_available"],
        "hypothetical_core_ready": report["hypothetical_date_and_band_repair"]["core_ready"],
        "audited_unchanged": True,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
