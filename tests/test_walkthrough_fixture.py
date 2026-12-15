"""Regression cover for the isolated synthetic walkthrough fixture.

The fixture must carry the full audited-v2 schema so `ipo history` and `ipo doctor`
read it without schema errors, and future listings used only for peer exclusion must
not leak into the browsable history table.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pandas as pd

REPO = Path(__file__).resolve().parents[1]


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=REPO, capture_output=True, text=True, check=False)


def test_walkthrough_history_schema_and_offline_commands(tmp_path: Path) -> None:
    output = tmp_path / "walkthrough"
    prepared = _run([
        sys.executable,
        str(REPO / "scripts/prepare_walkthrough.py"),
        "--output",
        str(output),
    ])
    assert prepared.returncode == 0, prepared.stderr
    assert json.loads(prepared.stdout)["participants_observed"] == 0

    history_path = output / "root/data/processed/ipos.audited-v2.parquet"
    history = pd.read_parquet(history_path)
    from ipo_radar.schema import ALL_COLS

    assert set(ALL_COLS).issubset(history.columns)
    assert history["open_date"].notna().all()
    assert not history["ipo_id"].astype(str).str.contains("SYNTHETIC-FUTURE").any()

    cli = output / "bin" / "ipo"
    history_result = _run([str(cli), "history", "--sort", "gain", "--limit", "5", "--json"])
    assert history_result.returncode == 0, history_result.stderr
    rows = json.loads(history_result.stdout)
    assert len(rows) == 5
    assert all(row["open_date"] for row in rows)
    assert all(str(row["ipo_id"]).startswith("SYNTHETIC-PEER") for row in rows)

    doctor_result = _run([str(cli), "doctor", "--json"])
    payload = json.loads(doctor_result.stdout)
    data_checks = {
        check["name"]: check
        for check in payload["checks"]
        if check["name"] in {"history table", "indices", "coverage report", "newest IPO row"}
    }
    assert set(data_checks) == {"history table", "indices", "coverage report", "newest IPO row"}
    assert all(check["result"] == "ok" for check in data_checks.values()), data_checks
