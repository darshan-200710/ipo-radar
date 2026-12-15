from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("analyze_task11j", REPO / "scripts/analyze_task11j.py")
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
analyze = MODULE.analyze


def _predictions():
    rows = []
    for model in ("rolling100", "historical"):
        for i, (target, predicted, probability) in enumerate(
            ((-10.0, -5.0, .8), (5.0, 7.0, .2), (-2.0, 1.0, .4), (4.0, 3.0, .4))
        ):
            rows.append({
                "id": f"event-{i}", "year": 2021 + i % 2, "market": "IN_SME",
                "model": model, "ablation": "bands_missing", "y": target,
                "pred": predicted, "p": probability,
            })
    return pd.DataFrame(rows)


def test_oof_analysis_is_aggregate_and_reports_negative_recall_and_strata():
    features = pd.DataFrame({
        "canonical_ipo_id": [f"event-{i}" for i in range(4)],
        "issue_size_m": [10.0, 20.0, 30.0, None],
        "idx_ret_20d": [-5.0, 0.0, 5.0, None],
        "idx_vol_20d": [12.0, 13.0, 14.0, 15.0],
        "some_feature": [1.0, None, 3.0, 4.0],
    })
    tables = analyze(_predictions(), features)
    assert {"aggregates", "issue_size", "market_regimes", "missingness_vs_error"} <= set(tables)
    aggregate = tables["aggregates"]
    has_losses = aggregate["negative_n"] > 0
    assert aggregate.loc[has_losses, "negative_recall"].notna().all()
    assert aggregate["missed_negative"].sum() > 0
    missing = tables["missingness_vs_error"]
    tested = missing[missing["tested_feature"] == "some_feature"]
    assert set(tested["feature_missing"]) == {True, False}
    issue_size = tables["issue_size"]
    assert issue_size["negative_recall"].notna().any()
    assert "missing" in set(issue_size["issue_size_band"])


def test_duplicate_event_model_prediction_is_rejected():
    data = pd.concat([_predictions(), _predictions().iloc[[0]]], ignore_index=True)
    features = pd.DataFrame({"canonical_ipo_id": [f"event-{i}" for i in range(4)]})
    with pytest.raises(ValueError, match="duplicate event/model"):
        analyze(data, features)
