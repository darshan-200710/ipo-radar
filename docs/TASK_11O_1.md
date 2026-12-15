# Task 11O.1 — cold-start latency remediation

## Profile findings

The previous 100-read 11O benchmark measured cached service p95 near 5 ms and CLI/GUI cold detail p95 around 1.9–2.1 seconds. `PYTHONPROFILEIMPORTTIME=1` on the real benchmark fixture showed the valid local `models/bundle.joblib` loads LightGBM/scikit-learn; these imports are needed to preserve the current detail prediction contract. The detail path also imported pandas through utility/type-only modules. Removing those eager imports was safe and focused, but did not remove the ML dependency when an installed bundle is present. Cached service access remains a small fraction of cold end-to-end latency.

## Implementation

- `ipo show` and `ipo timeline` retain the lightweight `ipo_radar.cli.bootstrap` entry path; other commands use the original Typer app. The missing-bundle fast path avoids importing ML packages when the bundle is absent.
- Pandas is now deferred from CLI formatting, service/backend type-only paths and snapshot export until history/export operations require it.
- Added a hidden `ipo show --cache-only` mode used only by the GUI resident worker. It reads the current local cache, marks stale data explicitly, and makes no provider calls, cache refreshes, observation writes or alerts. The public `ipo show` default behavior remains unchanged.
- The GUI starts a single line-protocol Python detail worker on demand. Requests are coalesced by query at the API layer and serialized in the worker; responses use the existing `ipo show --json` schema. Worker PID/current RSS are available in local `/api/meta`. Child failure rejects in-flight work, allowing the existing stale-dashboard detail fallback; the next request starts a fresh worker. An older CLI without the worker entry point falls back to the prior one-process-per-request behavior.
- No detail-result cache, database snapshot copy, persistent collector, or data-refresh behavior was introduced.

## Safety and memory

The worker runs the same detail analysis and model output, but explicitly in local-cache-only mode. Stale cached values remain marked stale; missing cache returns the existing no-live-data error and uses the GUI's prior snapshot fallback if available. It never calls exchange providers or writes collector/snapshot state. An isolated protocol smoke test started at about 36.7 MB RSS and reached about 476.8 MB after first detail/model load. The expected retained footprint is therefore roughly 455 MiB in this environment; deployments with tighter memory budgets can disable the worker using `detailWorker: false` in embedded app usage or continue using the CLI fallback. This is a material memory cost and must be considered before enabling the GUI in constrained environments.

The final RSS-inclusive 100-read run completed at 2026-12-15 17:13:51 +05:30 after the Python suite had completed. It recorded cached-service p95 13.44 ms, CLI p95 3,251.32 ms, GUI p95 21.03 ms, and resident worker RSS 477,409,280 bytes (about 455.2 MiB); the worker remained ready after 100 requests. The CLI misses its 1,000 ms target even without test-suite overlap: preserving the prediction contract with the installed bundle requires the cold LightGBM/scikit-learn imports. The service and warm GUI p95 targets are met. The GUI max sample (2,306.76 ms) reflects its cold first request; p95 reflects subsequent warm requests. The earlier 16:35 run overlapped the initial full-suite run and is retained only as a contention-affected comparison.

| Tier | p95 | Target | Result |
|---|---:|---:|---|
| Cached Python service detail | 13.44 ms | <100 ms | Pass |
| CLI detail end-to-end | 3,251.32 ms | <1,000 ms | Fail; cold ML load remains required |
| GUI detail end-to-end (resident worker) | 21.03 ms p95; 477,409,280-byte retained RSS | <500 ms | Pass; first request remains cold |

## Regression coverage

`tests/test_backend_hardening.py` checks stale/no-cache cache-only reads do not fetch or mutate. `gui/server/detail-worker.test.mjs` checks correlated concurrent requests, RSS reporting, process exit/recovery, and rejection of interrupted requests. `gui/server/index.test.mjs` checks API coalescing and stale fallback. Full final Python and GUI test/build results belong in Task 11R.1.
