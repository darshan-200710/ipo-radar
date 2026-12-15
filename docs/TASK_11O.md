# Task 11O — backend performance investigation

## Reproduction

Ran the existing 100-request offline benchmark using a seeded temporary cache/database and a localhost blackhole proxy. Machine: Linux x86_64, AMD Ryzen 7 7445HS, 12 CPUs, Python 3.12.16, Node 22.23.4. No operator cache/store or collector was used.

| Tier | p50 | p95 | max | Target | Result |
|---|---:|---:|---:|---:|---|
| Cached Python service detail | 4.80 ms | 5.21 ms | 6.40 ms | <100 ms | Pass |
| CLI detail end-to-end | 1813.70 ms | 1853.66 ms | 2153.99 ms | <1000 ms | Fail |
| GUI detail end-to-end | 1845.38 ms | 2111.43 ms | 2268.94 ms | <500 ms | Fail |

The service path is not the bottleneck. GUI calls coalesce concurrent matching requests but each completed cold detail request invokes a separate CLI process; measured CLI/GUI cost is dominated by Python process initialization/import and process/JSON overhead, about 1.9 seconds. Snapshot serving currently accelerates the dashboard list, not arbitrary detail requests. Service serialization and cached data access are not material under this benchmark. A `cProfile` import-only run of the full `ipo_radar.cli.app` imported 791 modules in 0.543s; unrelated alert modules consumed about 0.496s cumulatively, pandas about 0.348s, and the shared CLI backend about 0.366s (overlapping cumulative import paths, not additive wall time).

## Optimization decision

The `ipo` entry point now uses a small bootstrap for `show` and `timeline`; it avoids importing unrelated alert, research, and historical data commands for these read-only paths. A missing-model bundle guard also avoids importing LightGBM/scikit-learn in the ordinary no-model case. Other commands still use the full Typer application. The final benchmark after both changes still misses CLI/GUI targets (CLI p95 1,853.66 ms; GUI p95 2,111.43 ms); the service target remains met at 5.21 ms. No performance-target claim is made. No persistent worker or detail-result cache was enabled. A long-lived process changes process lifecycle, concurrency isolation, configuration reload semantics, memory retention, crash recovery, and freshness; a TTL detail cache can serve outdated source data. Either optimization needs a separate design, explicit cache-age contract, concurrent-request/reload/failure tests, RSS and leak measurements, and an operator-safe rollout. Retain coalescing and atomic snapshot replacement.

The run used synthetic fixture values and did not issue alerts or external requests; duplicate-alert behavior was not exercised. The existing Node API coalescing/stale-snapshot fallback tests remain in force. Per-process RSS was not sampled. Since no resident worker was introduced, no new long-lived process crash-recovery behavior requires validation; RSS/leak and kill/restart testing are prerequisites if a persistent worker is proposed later.
