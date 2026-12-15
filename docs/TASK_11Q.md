# Task 11Q — operational monitoring and recovery

## Read-only monitoring

Added `ipo-radar research observations health-report --json` (optional `--db`, `--config-dir`, and `--expected-interval-seconds`). It reads persisted cycles, reports latest-cycle accepted/missing cells, provider failures/incomplete cycles, database size, available filesystem space, configured calendar version and whether the next calendar year needs official review. For timestamp gaps it reports only **potential missed poll intervals inferred within the same recorded session**; it does not call them confirmed outages or per-IPO misses. No collector/service control, network fetch, store write, alert, or forecast occurs.

The existing `observations diagnostics` keeps per-cycle and session category states separate, and treats deduplicated/unlinked observations as unknown. `observations verify` performs read-only ledger integrity checks. The built-in 2026 NSE calendar metadata is not evidence for 2027: upcoming-year schedule coverage is explicitly pending official exchange-calendar review. Task 11Q.1 records that the official [NSE 2026 Capital Market circular](https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf) is the latest year-specific circular located; no official 2027 circular was found in the targeted review. Calendar context and each serialized stage window now expose `future_calendar_unverified` rather than silently presenting 2027 as verified.

At the read-only checkpoint on 15 Dec 2026, the report found 51 NSE cycles; 42 were `INCOMPLETE`, none was a provider failure, and the latest cycle had 14 accepted rows against 104 issue/category cells (13.46%). It recorded two same-session gaps over 1.5× the expected 300-second interval and 82 **potential missing poll intervals** across same-session gaps; these are timestamp-derived diagnostics, not confirmed missed issue observations or downtime. The local observation database plus WAL/SHM was about 4.22 MB and the filesystem had about 404.9 GB free at measurement. A separate read-only ledger integrity check verified all 838 observation rows with no issues. The collector remained active (no restart/stop or write was performed). This is a dated local snapshot, not a guarantee of current health.

## Backup and recovery

The existing SQLite backup uses the online backup API for WAL consistency; existing restore verification restores into an isolated temporary directory and checks integrity/counts. `tests/test_acquisition_backup.py` passed 8 isolated tests, and `test_backup_restore_verification_and_fault_injection_and_systemd_template` passed its 13 isolated failure scenarios. Tests used temporary stores; this task did not create a backup of the operator store, modify retention, or restore over live storage. Failure recovery is to preserve the original database, copy evidence to a new isolated path, run integrity/restore verification there, and obtain operator approval before any production recovery action. No fault injection was directed at the running collector.

## Limits

Read-only reporting cannot confirm an outage from a gap alone; unrecorded collector downtime, host sleep and market inactivity require operational logs/calendar evidence. No source polling was used to validate future holidays. Disk free space is a point-in-time filesystem statistic, not a growth-rate forecast.
