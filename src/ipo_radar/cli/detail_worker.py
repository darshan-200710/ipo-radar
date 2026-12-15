"""Private line-oriented read-only detail worker used by the local GUI adapter."""
from __future__ import annotations

import json
import sys
from typing import Any
from pathlib import Path


def _rss_bytes() -> int | None:
    """Current resident set size on Linux; return None when the OS exposes no procfs metric."""
    try:
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        return None
    return None


def _write(message: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(message, separators=(",", ":"), allow_nan=False) + "\n")
    sys.stdout.flush()


def serve() -> None:
    """Read query JSON lines, invoke the unchanged CLI contract, return one JSON line per request."""
    from typer.testing import CliRunner

    from ipo_radar.cli.bootstrap import _read_only_app

    app = _read_only_app()
    runner = CliRunner()
    _write({"type": "ready", "rss_bytes": _rss_bytes()})
    for raw in sys.stdin:
        request_id = None
        try:
            request = json.loads(raw)
            request_id = request.get("id") if isinstance(request, dict) else None
            query = request.get("query") if isinstance(request, dict) else None
            if not isinstance(query, str) or not query.strip() or len(query) > 512:
                _write({"id": request_id, "ok": False, "error": "invalid_detail_query", "rss_bytes": _rss_bytes()})
                continue
            result = runner.invoke(app, ["show", query, "--json", "--cache-only"])
            try:
                payload = json.loads(result.stdout)
            except (TypeError, json.JSONDecodeError):
                payload = None
            if payload is None:
                _write({"id": request_id, "ok": False, "error": "invalid_cli_json", "rss_bytes": _rss_bytes()})
            else:
                _write({"id": request_id, "ok": result.exit_code == 0, "payload": payload,
                        "exit_code": result.exit_code, "rss_bytes": _rss_bytes()})
        except Exception as exc:  # keep the worker alive; never leak request inputs or paths in the protocol
            _write({"id": request_id, "ok": False,
                    "error": f"detail_worker_error:{type(exc).__name__}", "rss_bytes": _rss_bytes()})


if __name__ == "__main__":
    serve()
