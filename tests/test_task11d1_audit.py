from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("audit_11d1_eligibility", REPO / "scripts/audit_11d1_eligibility.py")
assert SPEC and SPEC.loader
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)
AuditError = AUDIT.AuditError
id_index = AUDIT.id_index
market_context_admissible = AUDIT.market_context_admissible
public_before = AUDIT.public_before
unique_event_crosswalk = AUDIT.unique_event_crosswalk
variant_exclusion_reason = AUDIT.variant_exclusion_reason


def test_duplicate_ids_fail_closed():
    with pytest.raises(AuditError, match="duplicate ipo_id"):
        id_index([{"ipo_id": "same"}, {"ipo_id": "same"}], "ipo_id", label="pilot")


def test_ambiguous_event_join_fails_closed():
    record = SimpleNamespace(canonical_ipo_id="pilot-id")
    event = SimpleNamespace(historical_records=[record])
    with pytest.raises(AuditError, match="2 audited-event matches"):
        unique_event_crosswalk({"ipo_id": "pilot-id"}, {"a": event, "b": event})


def test_late_or_unproven_publication_is_rejected():
    cutoff = "2021-06-30T04:15:00+00:00"
    assert not public_before("2021-06-30T04:16:00+00:00", cutoff)
    assert not public_before(None, cutoff)
    assert public_before("2021-06-30T04:15:00+00:00", cutoff)


def test_missing_market_session_context_is_rejected():
    admissible, missing = market_context_admissible(
        {
            "idx_ret_5d": 1.0,
            "idx_ret_20d": 2.0,
            "idx_vol_20d": 10.0,
            "vix_level": float("nan"),
            "stale": False,
        }
    )
    assert not admissible
    assert "vix_level" in missing


def test_absent_subscription_trajectory_remains_excluded():
    event = SimpleNamespace(
        quarantined=False,
        identity_untrusted=False,
        observations=[],
        historical_records=[],
        filings=[],
        identity=None,
    )
    result = (False, False, True, {}, [], {})
    assert variant_exclusion_reason("F_SUBSCRIPTION_TRAJECTORY", event, result) == (
        "no_genuine_timestamped_subscription_observations"
    )
