# Task 10D — Real collection and recovery verification

**Evidence window** 14 December 2026 10:36 UTC to 15 December 2026 06:44 UTC (16:06–12:14 IST) · **Base commit** `f666d46` · **Operator** existing `ipo-radar-observations.service`; review performed read-only

**Status** — **Partially complete.** Two consecutive live trading-window cycles were observed, the observation store verified, and an isolated backup restore passed. A controlled graceful restart, sleep/logout test and reboot test remain **pending** because they must run outside the 10:00–17:00 IST bidding window. No forecast, promotion or inferred backfill occurred.

## Service state

- Unit: `ipo-radar-observations.service`, `Type=simple`, `Restart=on-failure`, `RestartSec=300`, `UMask=0077`, `TimeoutStopSec=90`.
- Command: `.venv/bin/ipo research observations run --live --provider nse --poll-interval 300 --json`.
- At review time: PID 3252, started 15 December 11:43:50 IST, lock held, `MODE_C_OBSERVATION_ONLY`, `stop_requested=false`, provider health `INCOMPLETE`.
- `scheduler-status --json` reported `running=true`, `lock_held=true`, one metadata record for PID 3252, and zero forecasts.
- Configuration directory mode `0700`; observation store mode `0600`; backup bundle directory `0700`; all four backup files `0600` at capture time.

## Observed cycles

The observation store held 16 cycles and 334 rows at the end of the window (the earlier snapshot at 06:29 UTC held 13 cycles and 292 rows). The two most recent consecutive cycles were:

| Cycle | Observed UTC | Observed IST | Provider state | Rows inserted | Duplicate | Revision | Rejected cells | Parser failures |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `ec482084…` | 2026-12-15 06:39:36 | 12:09:36 | `INCOMPLETE` | 14 | 0 | 0 | 82 | 0 |
| `cddfa346…` | 2026-12-15 06:44:43 | 12:14:43 | `INCOMPLETE` | 14 | 0 | 0 | 82 | 0 |

Both cycles made a successful live HTTP fetch (`acquisition_mode=live_http`, `coverage_scope=nse_single_exchange`), returned 12 issues (`row_count=12`), accepted 14 subscription cells, and stored 14 rows. The 82 rejected cells are **missing values**, not parser or provider failures: 64 belong to inactive issues and 18 to active issues. Missing values are never treated as zero.

Earlier cycles were healthy (`provider_state=HEALTHY`) until the 15 December 06:13 UTC cycle, when active issues without complete categories changed the state to `INCOMPLETE`. Across the whole store: 292 rows / 13 cycles at the 06:29 snapshot, 306 rows / 14 cycles in the 06:34 backup, and 334 rows / 16 cycles at 06:44. Revisions stayed at 0 throughout.

### Active issues and source age

Latest cycle, 15 December 06:44:43 UTC (12:14:43 IST):

| Issue | Observed categories | Active missing cells | Oldest source timestamp |
| --- | ---: | ---: | --- |
| `atomberg technologies` | 7 | 1 (`sub_shareholder`) | 2026-12-15 06:40:30 UTC (3m 13s before observation) |
| `oravel stays` | 7 | 1 (`sub_shareholder`) | 2026-12-15 06:40:30 UTC (3m 13s before observation) |
| `alps digital devices` | 0 | 8 (all categories; `sub_total` lacks a source timestamp) | none |
| `dasra healthcare` | 0 | 8 (all categories; `sub_total` lacks a source timestamp) | none |

The coverage detail reported 12 issues by segment: 2 `IN_MAIN`, 8 `IN_SME` and 2 `OTHER`. Only the two mainboard issues supplied numeric subscription cells; the SME and other issues contributed no stored observations. This is a segment coverage gap, not evidence of zero demand. Earlier issues `lalbaba engineering` and `social worth technologies` stopped being observed after 14 December 13:31 UTC, consistent with their windows ending; their history is retained.

Provider health `INCOMPLETE` is therefore correct and must remain visible. `rejected_rows=1085` is an aggregate of missing cells across cycles, dominated by inactive issues; it is not a count of fetch failures. `provider_failures=0` and `parser_failures=0` throughout.

## Duplicate and revision behavior

- Seven duplicate rows appeared in the 14 December 11:05:58 UTC cycle: 27 attempted, 20 inserted, 7 duplicates, 0 revisions. No rejection reason was recorded and no stored fingerprint is duplicated.
- All other cycles inserted every accepted row with zero duplicates.
- No revisions or overwrites were observed. Deduplication preserved the append-only history.
- The store's 334 stored rows have unique fingerprints and 64-character checksums on every cycle and observation record; `PRAGMA integrity_check` returned `ok`.

## Missed polls and gaps

| Gap | Cause and classification |
| --- | --- |
| 14 Dec 10:36:37 → 10:45:29 UTC (8m 52s) | A foreground cycle preceded the systemd start at 16:15:21 IST. Short startup gap, not a provider failure. |
| 14 Dec 10:45–11:16 UTC | Normal 300-second polling while the service ran. |
| 14 Dec 11:16:13 → 18:15:04 UTC (6h 59m) | Service stopped at 16:49:54 IST, before the 17:00 close, and the host rebooted. The last 10–14 minutes of the bidding session were unobserved. Not backfilled. |
| 14 Dec 18:15:04 → 15 Dec 06:13:59 UTC (11h 59m) | Overnight gap after the host boot; no eligible bidding session. Expected. |
| 15 Dec before 06:13:59 UTC | Service started at 11:43:50 IST, so 10:00–11:43 IST was not observed. Operator start gap, not a collector crash. |
| 15 Dec 06:13:59–06:44:43 UTC | Seven consecutive ~5-minute cycles; no gap above the polling interval. |

The 14 December stop/start and host reboot are visible in the journal; a prior unit-configuration error (`WorkingDirectory` relative path) was logged at 22:06:42 IST and resolved by 22:06:54 IST. The current unit has an absolute path. These are recorded as operational gaps, not silent repairs.

## Backup and restore

- Backup bundle: `bundle-20261215T063432Z-0bb8ce`, created 15 December 06:34:32 UTC (12:04:32 IST).
- Contents: state DB (968 snapshots), research ledger (0 experiments, 0 forecasts, 1 audit event), scheduler DB (empty), observation DB (306 rows / 14 cycles).
- Isolated restore: `ipo research storage verify-restore --json` returned `verified=true`, `isolated_temp_restore=true`, `mutated_live_storage=false`, `errors=[]`.
- Restored observation DB: `integrity_ok=true`, 306 rows / 14 cycles, `acquisition_verified=true`, no verification issues.
- State, research-ledger and scheduler restores also passed integrity checks.
- The live store continued to grow after the backup (334 rows / 16 cycles), so the backup is a valid earlier point-in-time snapshot rather than the current maximum.

## Disk and permissions

- Observation store: 1.66 MB after 16 cycles, mode `0600`.
- Backup bundle: approximately 2.2 MB including SQLite sidecars, directory mode `0700`, files `0600`.
- Configuration root: mode `0700`; lock file mode `0600`.
- At the observed rate (about 21 rows/cycle), growth is small. Continue monitoring; no rotation or deletion was performed.

## Calendar and year rollover

`NSE_2026_HOLIDAYS` includes 25 December 2026 but no 2027 dates. A scheduler using this calendar will treat 1 January 2027 as an ordinary trading day unless the exchange calendar is extended and verified first. This must be checked before 31 December 2026. No calendar change was made in this task.

## Pending operational tests

These require a window outside 10:00–17:00 IST and were not simulated as passed:

1. **Graceful restart** — `systemctl --user stop`, confirm the lock is released and no process remains, start again, verify exactly one lock holder, no duplicate writes, resumed polling and unchanged history counts. Earliest safe window: after 17:05 IST on a trading day, or a weekend/holiday with an explicit note that no session existed.
2. **Sleep/logout** — suspend and resume or log out and back in, then verify service recovery, lock release, first-cycle timestamp and gap accounting.
3. **Reboot** — reboot the host, verify the user service starts (or document that it requires login), lock ownership, first post-boot cycle and no duplicate/revision rows.
4. **Always-on host evaluation** — only if repeated laptop downtime keeps producing session gaps. Preserve one owner, private storage and an explicit cutover; stop the old process before starting a replacement.

### Operator run sheet (not yet executed)

Use a separate private evidence file for each operation. Before starting, record operator, host, local/UTC time, service state, active lock owner, observation DB hash/counts, and whether the exchange calendar says the session is closed. Do not test stop/start, suspend or reboot during 10:00–17:00 IST on an active bidding day. Do not launch a second collector or delete/restore over live storage.

| Test | Safe procedure | Pass evidence to capture | Stop / rollback condition |
|---|---|---|---|
| Graceful restart | Outside bidding hours: capture baseline; stop the user unit; confirm clean exit, released lock and no collector process; start the same unit once. | Unit result, lock/process count (exactly one after start), first successful cycle, source timestamps, DB integrity and before/after row/fingerprint/revision counts. | If lock/process ownership is ambiguous, integrity fails, or duplicate/revision behavior is unexpected: stop further actions, preserve logs and DB, do not delete or repair history. |
| Sleep / resume | With no active bidding session: record state, suspend using the normal OS path, resume, and observe the configured service behavior. Test logout separately if user-service lifetime may differ. | Whether the unit remains active, restart policy, lock ownership, first post-resume cycle, gap duration and explicit reason. | If the service starts twice or history changes unexpectedly, stop and preserve evidence; do not test during a live session. |
| Reboot | With no active bidding session and after saving work: record state, perform a normal reboot, then inspect unit state before manually starting anything. | Whether it auto-starts or requires login, one lock holder, first cycle, observed gap, integrity and row/fingerprint/revision deltas. | Never manually launch if a service may already own the lock. If startup is ambiguous, leave it stopped and investigate. |

For each test, record **not run** rather than infer success if the safe window or operator is unavailable. Keep raw diagnostics private and redact personal paths before adding aggregate evidence here.

## Exit criteria

- [x] Inspect the last two eligible trading-window cycles and record UTC/IST times, fetches, active issues, source age, missing categories and failures.
- [x] Distinguish missing values, inactive issues, expected overnight gaps and service/host gaps.
- [x] Verify the observation store and an isolated backup restore with counts and integrity.
- [x] Record duplicate/revision behavior and permissions.
- [ ] Graceful restart outside bidding hours.
- [ ] Sleep/logout and reboot recovery.
- [ ] Extend and verify the 2027 exchange calendar before rollover.
- [ ] Resolve the SME/other numeric coverage gap or document it as a provider limitation.

No live forecast was generated, no hypothetical row was backfilled, and `INCOMPLETE` health remains visible.

## Follow-up observation (15 December 2026)

A read-only status and integrity check was performed at 12:53:59 IST while the collector remained active. It showed **23 cycles / 432 rows** (up from 16 cycles / 334 rows at 12:14 IST), four distinct IPO identities, seven deduplicated rows, zero revisions, zero provider failures and `PRAGMA`-backed verification `verified=true`, `issues=[]`. The store's earliest source observation remains 14 December 10:33:11 UTC; latest source time is 15 December 07:16:21 UTC (12:46:21 IST), recorded at 07:20:34 UTC (12:50:34 IST). The latest cycle inserted 14 rows and rejected 82 unavailable cells (80 missing values, two missing source timestamps); parser failures remained zero. Active issues and category gaps remain as described above, so provider state correctly remains `INCOMPLETE`.

The service was still the sole lock holder (PID 3252), `stop_requested=false`; it was not stopped or restarted during the 10:00–17:00 IST bidding window. Graceful restart, sleep/logout and reboot tests therefore remain pending. This is a point-in-time follow-up, not evidence that a restart test passed. The 2027 calendar and SME/other coverage blockers are also unchanged.
