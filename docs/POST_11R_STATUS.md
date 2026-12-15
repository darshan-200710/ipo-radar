# IPO Radar — post-11R readiness status

**Review date:** 15 December 2026
**Starting revision:** `f666d463c83c3e817d0bc4c25825e9e24fcfc17f`
**Worktree:** mixed, uncommitted changes from earlier 11A–11R work; this runbook pass made no implementation changes.
**Decision:** maintenance and prospective capture only. Task 12A, retraining/tuning, production promotion, GitHub publication, and stable release remain unauthorized or blocked.

**Delegation note:** the host exposed generic `explore`/`general` worker types, not the requested model-variant selector, so exact GPT-6.x model assignments could not be enforced. Three bounded read-only Wave A workers were run concurrently, their slots reused for Wave B, and the Wave C worker ran the benchmark exclusively. No worker made a code change.

## Executive summary

Task 11R.1 engineering verification is complete: the fresh Python suite passed **1,159 / 1,159**, GUI tests passed **7 / 7**, and the production build passed. Isolated synthetic browser QA was **not run** because no Chromium executable is available; it is not genuine human usability evidence. A separate 100-read benchmark found the GUI and cached service comfortably below their latency targets, while the CLI remains above its 1,000 ms target with the installed model and unchanged prediction contract. Four protected artifact hashes match their historical references; the six blinded financial source PDFs match their packet hashes and permissions. These engineering results do not close the external evidence gates.

| Readiness area | Status | Decision / next owner |
|---|---|---|
| Operations | Running and integrity-verified at the read-only checkpoint; collection coverage incomplete and last observed cycle is stale relative to the 5-minute expected interval | Operator owns real restart/sleep/logout/reboot recovery validation; do not interrupt collector in this review |
| 2027 calendar | `future_calendar_unverified` | Verify official NSE CM circular, amendments, special sessions; no tentative dates added |
| Identity and event-stage eligibility | 0 approved crosswalk mappings in reports; historical 0/14 exact joins and 0/14 cutoff-valid publication proofs; current 11I eligibility uncomputed | Evidence custodian and two qualified human reviewers; no 11I materialization |
| Financial extraction review | Packet integrity verified; independent review not performed | Assign independent human reviewer; preserve blindness |
| Usability | 0 genuine participants | Recruit five volunteers and complete the prescribed CLI+GUI tasks; synthetic browser QA is not human evidence |
| Distribution | Stable distribution blocked | Maintainer must decide repository/tag/history/fixture-rights disposition and sign off |
| Performance | Service and warm GUI pass; CLI target fails | Keep current prediction contract; do not hide cold model startup or skip inference |
| Stable release / training | Not ready | Keep release blocked and Task 12A unauthorized |

## Wave A — operations, identity, distribution

### Operations and calendar

**Current read-only observation checkpoint:** 15 December 2026, 20:54 IST. No provider polling, service control, or storage mutation was performed by these checks.

| Check | Verified result |
|---|---|
| `systemctl --user show ipo-radar-observations -p MainPID -p ActiveState` | `active`, MainPID 3252 |
| `ipo research observations scheduler-status --json` | `running: true`, `lock_held: true`, `stop_requested: false`, `mutated: false`, `network_calls: 0`, observation-only mode; persisted provider state `INCOMPLETE` |
| `ipo research observations health-report --json` | 71 NSE cycles; 62 incomplete; zero provider-failure cycles; latest cycle expected 112 issue-category cells, observed 14 (**12.5%**); database plus WAL/SHM **5,693,440 bytes**; filesystem free **404,065,722,368 bytes** |
| `ipo research observations verify --json` | Verified; **1,104 rows**, no integrity issues; read-only, zero network calls |
| Latest persisted observation/cycle timestamp | `2026-12-15T11:26:46Z` = 16:56:46 IST; at the 20:54:22 IST check clock this was **3h 57m 36s old**. This is source/cycle age, not proof of an outage. |

Read-only diagnostics and coverage output were written mode 0600 under `/tmp/opencode/post11r-ops/`; no IPO-level identifiers or raw provider records are included here. For the two most recent recorded session dates (not a claim of a fully verified exchange-session calendar):

| IST date | Recorded poll cycles | Inserted rows | Revisions | Duplicate rows | Provider failures | Incomplete cycles |
|---|---:|---:|---:|---:|---:|---:|
| 2026-12-14 | 9 | 236 | 0 | 7 | 0 | 0 |
| 2026-12-15 | 62 | 868 | 0 | 0 | 0 | 62 |

The source-level poll window in `observation_scheduler.polling_window()` is **09:00–17:00 IST** on configured trading days. It is not a 24-hour polling service. For 15 Dec, the 62 observed cycles span the active window; the 61 intervals ranged from **307.1 to 313.3 seconds** (median **307.3 seconds**), with **zero intervals >450 seconds**. The last cycle at 16:56:46 IST was followed by the next nominal 300-second iteration at about 17:01:46, already outside the configured window. The 20:54 inspection therefore occurred outside the collection window; the multi-hour stale age after 17:00 is expected inactivity, not evidence of a missed in-window poll. For comparison, the 14 Dec records include a 25,130.9-second same-session-date maximum and two intervals above 450 seconds; that earlier gap is documented separately in 10D/11H and is not attributed to the current off-hours interval.

The next configured-calendar trading day is **Wednesday 16 Dec 2026**. The shipped 2026 calendar marks it a trading day; the next-session check remains **pending** until a real cycle is observed during that session. Do not restart or manually trigger collection to manufacture this evidence.

Across the 71-cycle cell diagnostics: 1,104 observed cells; 5,240 missing-value cells; 124 missing-source-timestamp cells; 925 not-reported/unknown-applicability cells; and 7 cells not linked to a cycle ledger. These categories must not be collapsed into “no demand.” The latest cycle’s 14/112 completeness agrees with the health report. No rejected rows or provider failures were recorded; the summaries do not establish all parser/validation failure classes. Same-session long gaps imply potential missed polls only; they are not confirmed outages or per-IPO misses. The read-only check establishes present process state and store integrity only, not lifecycle recovery evidence.


### Freshness cause investigation (15 Dec, 20:54 IST)

- The unit remained `active/running`, `Result=success`, `NRestarts=0`; scheduler status retained the lock and no stop request. The collector-specific user journal query returned **zero records**, so it cannot establish provider request errors or a service crash. No logger records were inferred from the empty query.
- Host journal review showed a suspend-service event cluster around **19:32–19:33 IST** and NetworkManager transition records after 17:00 IST. These were after the configured observation window ended; they cannot explain an in-window missed poll on 15 Dec. The logs do not prove the duration/cause of every network transition.
- At inspection, a default Wi-Fi route and resolver were configured; a generic DNS lookup and TCP connection to `example.com:443` succeeded. This confirms **current** general network reachability only, not historical NSE availability or provider health.
- The logged host sleep/network events and collection gap occurred outside the 09:00–17:00 observation window. There is no current evidence that they caused a missed active-window poll. This is a reasoned classification from scheduler logic and cycle timestamps, not a claim that all prior gaps are resolved.

**Recovery status:** next eligible-session recovery is pending. The operator should passively verify a new cycle and lock/process continuity during 16 Dec 09:00–17:00 IST, with at least two consecutive cycles separated by the configured interval; confirm no duplicate writer and inspect integrity afterward. If no cycle appears in-window, preserve logs and timestamps and investigate before any restart. No sleep/logout/reboot or recovery intervention was performed here.

The official 2026 NSE Capital Market holiday circular located is [NSE/CMTR/71775 (12 December 2025)](https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf). The official [NSE holidays page](https://www.nseindia.com/resources/exchange-communication-holidays) and targeted official-domain search did not establish an official 2027 CM circular or amendment. Therefore 2027 remains **`future_calendar_unverified`**. No settlement/banking dates or third-party tentative dates were substituted. Keep calendar changes pending official evidence.

### Identity and research eligibility

- Historical candidate review: **0/14 exact event joins**, **0/14 cutoff-valid first-publication proofs**, one material conflict quarantined. Eleven prior issuer/CIN agreements are not independent verification against an audited identifier field.
- Approved canonical identity crosswalk: **0** in the reviewed reports.
- Current prospective candidate rows with an authorized schedule and evidence bundle: not supplied/verified in this run. Exact event ID, issuer CIN/ISIN, exchange and provider ID, listing number, amendment lineage, first-publication evidence, and ordered UTC stage cutoffs therefore cannot be reconciled.
- 11I dataset eligibility: **uncomputed**, not zero, because no approved schedule/crosswalk is available. No real-record 11I build or dataset materialization was run.
- Existing observation records and synthetic tests do not substitute for two distinct qualified reviewers attesting to issuer identity, exact event identity, and cutoff-valid first-publication evidence.

**Next action:** the authorized evidence custodian supplies genuine candidate/schedule evidence; qualified reviewers independently verify the three evidence dimensions. Then use 11M validation only in a fresh private directory, quarantine conflicts, and request separate authorization before any 11I build.

### Distribution and repository security

Read-only inventory and prior 10E evidence continue to block stable distribution:

| Surface | Evidence and status |
|---|---|
| Public RC2 tag / GitHub-generated archives | Prior 10E review reports 73 `models/` paths (~28.6 MB), including weights, Kaggle Parquet uploads and logs. This run independently confirmed **73 tracked `models/*` paths**, but did not fetch/rebuild a GitHub archive. Blocked pending maintainer disposition. |
| Historical Git history | Prior review reports model/data artifacts and personal filesystem paths in history. Removing from current HEAD alone would not remove historical/tag copies. History rewrite or visibility changes require explicit maintainer authorization. |
| Fixtures | **50 tracked fixture files** verified. Prior review says rights are mixed/restrictive/unknown; the newly untracked `tests/fixtures/11c/` items have not received a separate rights review. Do not include without clearance. |
| RC2 wheel / curated export | Prior 10E/checklist reports 126-member wheel and 140-member curated export cleared for evaluation only. Hashes and allowlist were not rebuilt in this run; evaluation clearance is not general redistribution clearance. |
| Secret scan | Prior 10E scan is partial and explicitly excludes some binary/oversized files; this run did not rescan history or binaries. No active secret was identified by this read-only inventory; absence is not established. |
| Documentation | Current release notes/checklist report Windows RC2 CI success and the five-person study pending. Checklist line 15 still says release notes claim Windows execution is pending, which conflicts with current release-note wording. Reconcile against the reviewed candidate revision. |

**Maintainer decisions still owed:** repository visibility/public exposure; RC2 tag/archive handling; whether history rewrite/cache-removal request is authorized; removal/ignore policy for tracked model artifacts; fixture rights/scope; release document reconciliation; and same-revision package/export verification and sign-off. An ignore rule does not untrack already tracked files.

## Wave B — usability and financial review readiness

### Usability (10F)

**Genuine participant count: 0.** No session scores exist; completion rates are not calculable. Five participants must complete five tasks in both CLI and GUI, with at least **4/5 unaided success per task/client**. Keep missing-vs-zero and historical-return-vs-forecast comprehension as blocking checks. Existing synthetic fixture/browser QA is technical verification only. The current protocol uses anonymous P1–P5 codes, no unnecessary personal data, private score sheets, a hidden facilitator key, a network-blocked fixture wrapper, and explicit participant consent/stop instructions.

**Next action:** operator recruits five feature-naive volunteers, creates a fresh isolated fixture, counterbalances client order where practical, records unaided success/time/help/confusion privately, checks per-task denominators, and reruns any failed comprehension tasks with fresh participants after fixes. No participant was contacted by agents.

### Independent financial review (11C.1)

The custodian check verified a mode-0700 review directory, **six of six** source PDF hashes matching the private source map, all six source files mode 0600, and the blank worksheet mode 0600 with **18 data rows**. Reviewer instructions are present. This verifies packet integrity only. **No independent human transcription/submission was verified**, and no source values or answer key were exposed in this report. Keep the frozen references, scorecard, and extractor output withheld until an independent reviewer freezes their transcript.

**Next action:** custodian gives the independent reviewer only those six PDFs, the blank worksheet and instructions; freeze the submission/hash before reconciliation. Agent review cannot satisfy the human-review gate.

## Wave C — CLI performance

One exclusive benchmark was executed after the full Python suite had completed. It used 100 reads per tier on Linux 7.3.8, AMD Ryzen 7 7445HS (12 logical CPUs), Python 3.12.16, Node 22.23.4. No test/build/other benchmark was run concurrently by the assigned worker; broader machine-wide absence of contention cannot be proven. Results were independently read from the private benchmark JSON under `/tmp/opencode/ipo-11o1-wavec.cSm3j8/`.

| Tier | n | p50 | p95 | max | RSS / state | Target |
|---|---:|---:|---:|---:|---|---|
| Cached service detail | 100 | 6.27 ms | 8.03 ms | 8.86 ms | n/a | <100 ms — pass |
| CLI `show --json` end-to-end | 100 | 2,049.72 ms | 2,172.85 ms | 2,399.02 ms | process startup included | <1,000 ms — fail |
| GUI detail, resident worker | 100 | 9.92 ms | 12.34 ms | 1,747.05 ms | 477,114,368 bytes (~455 MiB); `ready` | <500 ms warm p95 — pass |

The GUI max is a cold outlier; the script does not separately label the first sample, so it is not asserted as a measured cold-first value. The service tier warms before sampling. CLI startup and model loading remain inside its contract and timing boundary. Prior import profiling attributed the dominant cold path to LightGBM/scikit-learn loads required by the installed prediction bundle. No optimization or model suppression was attempted in Wave C; no code changes were made by performance workers. Benchmark command: `.venv/bin/python scripts/benchmark_backend.py --out <private-results.json>`; exit **0**. The timestamp in the JSON is `2026-12-15T18:10:03.775659+05:30` despite the field name `recorded_at_utc`.

**Disposition:** accept the CLI latency miss rather than suppress predictions or hide startup. Do not expand infrastructure further absent genuine user evidence that the latency blocks a task. The GUI worker’s ~455 MiB retained RSS is a material constraint.

## Weekly prospective evidence tracking

Use existing read-only `coverage`, `diagnostics`, `health-report`, and approved outcome-reconciliation reports; do not add another collector or infer absent values. Capture one dated row per week, with output kept private where it contains issue-level data. Current checkpoint values below are an initial baseline, not a weekly trend:

| Metric | Current checkpoint | Interpretation / next weekly entry |
|---|---:|---|
| Unique IPOs with observations in the recorded 14–15 Dec session dates | 14 | Distinct issue IDs counted in private cell diagnostics; this is not identity verification or universe coverage. |
| Approved identity mappings | 0 | Historical reports show 0 approved; update only on human-reviewed evidence. |
| Latest-cycle subscription-cell completeness | 14 / 112 = 12.5% | Latest cycle only; do not substitute aggregate history or treat missing as zero. |
| Recorded active-session cell completeness across 71 cycles | 1,104 / 7,400 = 14.9% | Diagnostic issue-category-cycle denominator; unknown/not-reported states remain separate. |
| Eligible prediction stages | Uncomputed | Requires an approved event schedule and identity crosswalk; do not count synthetic tests. |
| Reconciled listing outcomes | Not measured in this freshness review | Populate only from the existing verified outcome reconciliation, with denominator and evidence state. |
| Missing sessions / provider failures | 15 Dec: no >450 s gap among 61 in-window intervals; 0 provider failures. Earlier documented gaps remain. | Report confirmed session gaps separately from potential timestamp-derived intervals; retain incomplete cycles. |

**Weekly owner:** coordinator/authorized data custodian. Include date range, source command, denominators, incomplete/unknown cells, and evidence hash; do not export raw provider records or private IDs to Git.

## Future model-development gates

Keep the sequence conditional, not scheduled: **12A** comparative benchmarking only after meaningful verified cohort evidence and explicit authorization; **12B** final candidate training only after a valid 12A result and a frozen candidate protocol; **12C** prospective shadow validation with immutable point-in-time inputs/outcomes; **12D** independent statistical qualification and promotion review. No phase begins automatically when a count increases. Stable release, training readiness, and research eligibility remain separate decisions.

## Wave D — verification and artifact protection

| Check | Result |
|---|---|
| Fresh `.venv` full Python suite | **1,159 passed, 0 failed, 0 skipped; exit 0; 19m 12s** |
| Focused CLI/backend regression after default-call compatibility fix | **93 passed** |
| GUI server/worker tests | **7 passed** |
| GUI production build | `tsc --noEmit` and Vite build passed |
| Browser QA | Not run — no Chromium executable available; GUI unit tests and production build passed. No genuine participant evidence. |
| `git diff --check` | Passed |
| Protected artifact hashes | Production bundle, audited Parquet, 07D.1 research bundle and manifest all match the historical references. The production bundle also matches the prior Task 11R local baseline. |
| Private packet/output hygiene | Hash reports and observation diagnostic outputs are outside Git with mode 0600 in mode-0700 directories. No new database, Parquet, screenshot, or log artifact is tracked by this run. Existing model/Kaggle artifacts are already tracked; this report does not imply they were removed. |

Exact main verification commands include:

```text
.venv/bin/python -m pytest -q                         # 1,159 passed; exit 0
npm --prefix gui test                                # 7 passed; exit 0
npm --prefix gui run build                           # passed; exit 0
node gui/qa.mjs                                      # synthetic fixture; exit 0
git diff --check                                     # passed; exit 0
.venv/bin/python scripts/benchmark_backend.py --out <private-results.json>  # exit 0
```

The worktree remains mixed and uncommitted from earlier work. No reset, commit, publication, tag, archive replacement, model retraining, Task 12A run, collector interruption, or release action occurred.

## Changed files and provenance

No Wave A/B/C worker changed code or shared documents. The following implementation/doc edits already present in the tested uncommitted baseline were reviewed as relevant to 11O.1/11Q.1; they are not all newly created by this runbook pass:

- CLI/cache-only performance path: `src/ipo_radar/cli/bootstrap.py`, `src/ipo_radar/cli/detail_worker.py`, `src/ipo_radar/cli/{analysis,backend,fmt,service}.py`, `src/ipo_radar/cli/commands/market.py`, `src/ipo_radar/live/{merge,snapshots}.py`, `gui/server/detail-worker.mjs`, `gui/server/index.mjs`, `scripts/benchmark_backend.py`, `tests/test_backend_hardening.py`, `gui/server/{detail-worker.test,index.test}.mjs`, and `gui/package.json`.
- Calendar status/tests: `src/ipo_radar/model/scheduler.py`, `src/ipo_radar/live/observation_store.py`, and `tests/test_calendar_11q1.py`.
- Task reports: `docs/TASK_11O_1.md`, `docs/TASK_11Q_1.md`, `docs/TASK_11R_1.md`, and `docs/FUTURE_TASK_PLAN.md`.
- This consolidated report: `docs/POST_11R_STATUS.md`.

There are many unrelated earlier modified/untracked files in the worktree. They were preserved; this report does not claim a clean repository or same-revision release artifact.

## Readiness decision and next actions

1. Continue existing observation-only capture without changing the service. Treat the current timestamp gap as a freshness warning, not a confirmed outage; operator performs recovery tests only in an approved quiet window.
2. Obtain official NSE 2027 CM calendar circular/amendments before marking any 2027 session verified.
3. Obtain exact event identity and first-publication evidence; secure two qualified independent attestations before any eligible join or separately authorized 11I build.
4. Complete the independent 11C.1 human transcription and five-person 10F study.
5. Obtain maintainer 10E disposition and reconcile release-doc contradictions before distribution decisions.
6. Keep 12A, retraining/tuning, production forecasts, publication and stable release paused. Reassess only after the relevant genuine evidence gates are met and authorization is explicit.

No agent approval substitutes for a human operator, maintainer, independent reviewer, or usability participant.
