#!/usr/bin/env python3
"""Aggregate-only diagnostics of existing Task 09B out-of-fold predictions.

This script never fits, tunes, promotes or modifies a model. Prediction-level
data and the optional feature table must stay outside the repository.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"rolling100", "historical", "catboost"}


def _metrics(group: pd.DataFrame) -> dict:
    negative = group["negative"]
    detected = group["detected"]
    tp = int((negative & detected).sum())
    fp = int((~negative & detected).sum())
    fn = int((negative & ~detected).sum())
    positive_n = int((~negative).sum())
    return {
        "n": len(group),
        "mae_pp": float(group["abs_error"].mean()),
        "rmse_pp": float(np.sqrt(group["squared_error"].mean())),
        "negative_n": int(negative.sum()),
        "detected_negative": tp,
        "false_positive": fp,
        "missed_negative": fn,
        "negative_recall": tp / (tp + fn) if tp + fn else None,
        "false_positive_rate": fp / positive_n if positive_n else None,
    }


def _write_csv(frame: pd.DataFrame, path: Path) -> None:
    frame.to_csv(path, index=False)
    path.chmod(0o600)


def analyze(predictions: pd.DataFrame, features: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    required = {"id", "year", "market", "model", "ablation", "y", "pred", "p"}
    if not required.issubset(predictions.columns):
        raise ValueError(f"missing prediction columns: {sorted(required - set(predictions.columns))}")
    data = predictions.loc[
        predictions["ablation"].eq("bands_missing") & predictions["model"].isin(MODELS)
    ].copy()
    if data.empty:
        raise ValueError("no registered bands_missing OOF predictions for supported models")
    for col in ("y", "pred", "p"):
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data = data.dropna(subset=["y", "pred", "p"])
    data["negative"] = data["y"] < 0
    data["detected"] = data["p"] >= 0.5
    data["abs_error"] = (data["y"] - data["pred"]).abs()
    data["squared_error"] = (data["y"] - data["pred"]) ** 2

    tables: dict[str, pd.DataFrame] = {}
    aggregate_rows = []
    group_cols = ["model", "market", "year"]
    for keys, group in data.groupby(group_cols, dropna=False, sort=True):
        aggregate_rows.append(dict(zip(group_cols, keys)) | _metrics(group))
    tables["aggregates"] = pd.DataFrame(aggregate_rows)

    if features is None:
        return tables
    if "canonical_ipo_id" not in features:
        raise ValueError("features need canonical_ipo_id")
    if features["canonical_ipo_id"].duplicated().any():
        raise ValueError("features must have at most one row per canonical_ipo_id")
    if data.duplicated(["id", "model"]).any():
        raise ValueError("prediction comparison contains duplicate event/model rows")
    feat = features.copy()
    feat = feat.rename(columns={"canonical_ipo_id": "id"})
    data = data.merge(feat, on="id", how="left", validate="many_to_one", suffixes=("", "_feature"))
    numeric_features = [
        col for col in features.columns
        if col != "canonical_ipo_id" and pd.api.types.is_numeric_dtype(features[col])
    ]

    # Outcome errors by issue size, keeping missing size explicit.
    if "issue_size_m" in data:
        size = pd.to_numeric(data["issue_size_m"], errors="coerce")
        data["issue_size_band"] = "missing"
        known = size.notna()
        if known.sum():
            data.loc[known, "issue_size_band"] = pd.qcut(
                size.loc[known], q=5, duplicates="drop"
            ).astype(str)
        rows = []
        for keys, group in data.groupby(["model", "market", "issue_size_band"], dropna=False, sort=True):
            rows.append(dict(zip(["model", "market", "issue_size_band"], keys)) | _metrics(group))
        tables["issue_size"] = pd.DataFrame(rows)

    # Market-regime summaries are descriptive only, year-stratified and not causal.
    regimes = [col for col in ("idx_ret_20d", "idx_vol_20d", "vix_level") if col in data]
    regime_rows = []
    for feature in regimes:
        values = pd.to_numeric(data[feature], errors="coerce")
        bands = pd.Series("missing", index=data.index, dtype="object")
        known = values.notna()
        if known.sum():
            bands.loc[known] = pd.qcut(values.loc[known], q=3, duplicates="drop").astype(str)
        tmp = data.copy()
        tmp["regime_feature"] = feature
        tmp["regime_band"] = bands
        for keys, group in tmp.groupby(["model", "market", "year", "regime_feature", "regime_band"], dropna=False, sort=True):
            cols = ["model", "market", "year", "regime_feature", "regime_band"]
            regime_rows.append(dict(zip(cols, keys)) | _metrics(group))
    if regime_rows:
        tables["market_regimes"] = pd.DataFrame(regime_rows)

    # Compare errors for missing vs present numeric features, aggregated by model
    # and market/year. This is descriptive; it does not impute or refit.
    missing_rows = []
    for feature in numeric_features:
        absent = data[feature].isna()
        tmp = data.copy()
        tmp["tested_feature"] = feature
        tmp["feature_missing"] = absent
        for keys, group in tmp.groupby(
            ["model", "market", "year", "tested_feature", "feature_missing"],
            dropna=False,
            sort=True,
        ):
            cols = ["model", "market", "year", "tested_feature", "feature_missing"]
            missing_rows.append(dict(zip(cols, keys)) | _metrics(group))
    if missing_rows:
        tables["missingness_vs_error"] = pd.DataFrame(missing_rows)
    return tables


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--features", type=Path, help="Optional private 09A features.parquet")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    output = args.output.expanduser().resolve()
    if output.is_relative_to(ROOT):
        raise SystemExit("diagnostic output must remain outside the repository")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    output.chmod(0o700)
    features = pd.read_parquet(args.features) if args.features else None
    tables = analyze(pd.read_csv(args.predictions), features)
    for name, table in tables.items():
        _write_csv(table, output / f"{name}.csv")
    # Paired MAE planning assumptions, not estimated from the prediction file.
    sd_pp, delta_pp, zsum = 20.0, 5.0, 1.96 + 0.841621
    n = int(np.ceil((zsum * sd_pp / delta_pp) ** 2))
    planning = (
        f"Paired event-level MAE-difference planning: SD={sd_pp:.1f}pp (assumed), "
        f"target={delta_pp:.1f}pp, alpha=.05 two-sided, power=.80; n={n} independent events.\n"
        "Optimistic IID normal approximation; year clustering, repeated issuers, "
        "attrition, nonstationarity and subgroup multiplicity increase the requirement. "
        f"With design effect 1.5–2.0, plan {int(np.ceil(n*1.5))}–{n*2} evaluable events.\n"
        "These assumptions are not estimated from the OOF outcomes.\n"
    )
    path = output / "sample_size.txt"
    path.write_text(planning, encoding="utf-8")
    path.chmod(0o600)
    print(f"wrote {len(tables)} aggregate tables to private output directory {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
