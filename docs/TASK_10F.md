# Task 10F — Validate the user workflows

Checked 15 December 2026 (IST). Scope: automated rehearsal, fixture regression, and backend rebenchmark against the 10F acceptance criteria in [FUTURE_TASK_PLAN.md](FUTURE_TASK_PLAN.md). Human walkthrough results are **not** collected; no usability success rate is claimed.

## Status

| Item | Status | Evidence |
|---|---|---|
| Isolated synthetic scenario generation | Complete | `/tmp/opencode/10f/walkthrough-03/` (private, outside Git) |
| Automated CLI workflow rehearsal | Complete | `live`, `show DEMO19`, `show DEMO20`, `timeline`, `history`, `doctor`, `outcomes demo` |
| Automated GUI/server rehearsal | Complete | 4/4 server tests, copied `dist/`, local HTTP list/detail/timeline |
| Cached service benchmark (100 reads) | Complete | p95 7.73 ms, target < 500 ms |
| Cold CLI/GUI detail benchmark (100 opens each) | Complete | p50 ~1.93 s, startup-dominated |
| Five real volunteers × two clients × five tasks | **Pending** | No volunteers available |
| Unaided-completion target (≥4/5 per task) | **Pending** | Cannot be evaluated without participants |

Because the volunteer component is pending, this task is **not cleared** for 10G. The automated rehearsal does not substitute for human task success.

## Automated rehearsal

A fresh fixture was generated with:

```bash
.venv/bin/python scripts/prepare_walkthrough.py --output /tmp/opencode/10f/walkthrough-03
```

The offline wrapper was then exercised against the isolated config, cache and snapshot store. Observed results, saved under `/tmp/opencode/10f/`:

- `live --json` — cache fresh (144.7 s at read), both providers `ok`, zero parser failures, model `available: false` with the explicit “model not trained yet” message, `network_calls` blocked by the wrapper. Missing active categories keep provider health `INCOMPLETE`; no demand value is rendered as zero.
- `show DEMO19 --json` — synthetic open issue, phase “issue day 2 of 7”, QIB `now: null` with no invented observation, historical peer count 19, distribution suppressed with the insufficient-coverage explanation.
- `show DEMO20 --json` — same shape, historical peer count 20, ten strictly negative outcomes, subscription percentile present, one future-listing row excluded.
- `timeline` — aged total and retail observations with source and observation timestamp; QIB has no observed history; velocity remains suppressed and the recorded partial-coverage gap is disclosed.
- `history` and `doctor` — complete without network access; doctor reports the expected incomplete-coverage state rather than a false healthy claim.
- `outcomes demo` — synthetic-only, `network_calls: 0`, `integrity_verified: true`, revised label reconciled, one secondary-exchange observation excluded, backup bundle created inside the fixture.
- GUI rehearsal — the copied GUI served list, both issue details and timeline over local HTTP using the same offline data. No browser interaction or human interpretation was involved.

## Fixture defect found and fixed

The first generated fixture failed because `scripts/prepare_walkthrough.py` built history rows with a reduced column set, so the reader’s full `ALL_COLS` schema did not match and historical queries raised. The script also needed synthetic index rows, a coverage file, and explicit exclusion of future-only rows from browsable history.

Fix: emit the full history schema, add synthetic indices and coverage metadata, and keep future-only rows out of history while retaining them for cohort-exclusion checks. Regression coverage added in `tests/test_walkthrough_fixture.py`; the focused test passes.

## Benchmark

Clean run, 100 reads per tier, recorded 15 December 2026 at 12:23 IST. No other workload was using the machine.

Machine: AMD Ryzen 7 7445HS (12 logical CPUs), Linux 7.3.8, Python 3.12.16, Node 22.23.4.

| Tier | p50 | p95 | Target | Result |
|---|---|---|---|---|
| Cached service detail | 6.17 ms | 7.73 ms | < 500 ms | Pass |
| Cold CLI `show` end-to-end | 1932.30 ms | 2005.98 ms | Report only | Startup-dominated |
| Cold GUI detail end-to-end | 1934.18 ms | 2215.44 ms | Report only | Startup-dominated |

A contended run (other build/test processes active) measured cached service p50 5.5 ms / p95 10.31 ms. Both runs are archived in `/tmp/opencode/10f/backend-benchmark-clean.json` and `backend-benchmark.json`.

Interpretation: the cached analysis path is far inside the 500 ms budget. CLI and GUI cold opens are dominated by interpreter/process startup, not by the analytics call. The plan says to prototype snapshot serving or a persistent worker only if startup “still dominates and impedes users”; without volunteer timing there is no evidence of user impact, so no prototype is started. That decision should be revisited if volunteer timings show annoyance or task failure attributable to startup.

## Pending volunteer protocol

Use the generated fixture as-is and the tasks in [LOCAL_WORKFLOWS.md](LOCAL_WORKFLOWS.md):

1. Locate a category change; name both observations and their source.
2. Identify the old observation; distinguish observation age from cache age; explain why missing coverage is not zero demand.
3. Explain why velocity is absent and why intraday totals cannot be compared with final totals.
4. Inspect DEMO19 (19 peers) and state what is withheld; inspect DEMO20 (20 peers) and identify matching criteria and negative outcomes.
5. Explain whether the historical distribution predicts the issue and identify the separate unavailable forecast state.

Run each task on both CLI and GUI, including a narrow viewport and keyboard-only navigation for the GUI. Record participant ID (P1–P5), client, task, unaided success, duration, exact confusion and follow-up fix in the generated `score-sheet.csv`. Target at least four of five unaided completions on **each** task. Any participant reading historical returns as a forecast, or missing demand as zero, blocks the walkthrough exit check and requires a comprehension fix followed by a rerun with fresh participants or a fresh fixture.

Facilitator controls: do not show `facilitator-answer-key.json` before the tasks; use the isolated `bin/ipo` wrapper, never the ordinary executable; keep scores outside the repository. Delete only the generated fixture directory when finished.

### Session readiness and privacy checklist

- [ ] Recruit five participants who did not author the feature; assign P1–P5 codes only. Do not put names, contact details, employer or other identifying information in the score sheet.
- [ ] Explain the synthetic-only exercise, voluntary participation, what is recorded (task success, duration, confusion/feedback), and how to stop. Obtain the participant's agreement before starting; do not record audio/video or collect demographic data unless separately approved.
- [ ] Create a fresh isolated fixture under `/tmp/opencode/10f/` and verify its wrapper blocks network access. Confirm both clients use the same fixture state and the facilitator answer key stays hidden.
- [ ] Counterbalance CLI/GUI order across participants where practical. Give the same task wording and no hints; if help is needed, mark unaided success as no and record the intervention.
- [ ] Run the five tasks on both clients, including keyboard-only and narrow-viewport GUI checks. Record one row per participant × client × task in the private score sheet.
- [ ] After each session, verify the recorded row count and protect the folder with private permissions. Do not copy raw session notes into Git.
- [ ] Evaluate ≥4/5 unaided completions separately for every task/client required by the protocol. Any reading of historical returns as a forecast or missing demand as zero blocks exit; document a fix and rerun with fresh participants.

No volunteer data has been collected by adding this checklist. The existing score sheet is blank; the task remains pending until actual sessions are completed.

## Blocker

Five real volunteers are unavailable in this environment. The task remains open with the automated evidence above; 10G should not claim 10F clearance until the score sheet is filled with real observations and the ≥4/5 target is evaluated per task.

No participant result, usability rate or preference is inferred from the technical rehearsal.
