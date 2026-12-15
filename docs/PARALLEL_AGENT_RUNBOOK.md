# IPO Radar parallel agent assignments after 11R.1

Give the coordinator the whole document. Give each worker the shared rules, its numbered assignment and the handoff template. These are work assignments. No approval, live operation, dataset build or release is implied.

## Coordinator prompt

Act as supervising engineer. Keep the verified 11R.1 baseline intact. Deliver evidence for a stable analytics release and identify whether prospective research can advance. Own prioritization, integration, independent review and the final decision. Delegate the bounded assignments below. Avoid new infrastructure where an existing command or checklist answers the question.

Use GPT-6.3 Astra as advisor, GPT-6.1 Sol medium for coding and GPT-6 Luna low for bounded lookup and read-only inventory if the host offers those models. Otherwise report the actual available assignment. A model cannot sign as a human reviewer, maintainer or volunteer. Keep one coordinator and up to three concurrent workers. Reuse worker slots as each wave finishes. No nested delegation.

### Start here

1. Read repository instructions, [future plan](FUTURE_TASK_PLAN.md), [11R](TASK_11R.md), [11R.1](TASK_11R_1.md) and [release checklist](RELEASE_CHECKLIST.md). Check the current worktree before relying on historical reports.
2. Record HEAD, branch, tracked changes and untracked paths privately. The tested state includes uncommitted files. Do not check out HEAD into a clean directory and assume it represents this baseline. Preserve user edits. Use disjoint write ownership. Pause edits to any file being changed by another process and resolve overlap with the coordinator.
3. Record baseline hashes of the production bundle, audited Parquet, 07D.1 research bundle and manifest. Keep all private output outside Git in a unique 0700 run directory with 0600 files. Use umask 077. Never print secrets, personal paths or raw provider records in reports.
4. Maintain a single decision log in a proposed `docs/POST_11R_STATUS.md`. Only the coordinator edits that log, the roadmap, README or shared release documents. Workers return findings to the coordinator. Add separate implementation reports only for material changes.
5. Baseline for comparison is 1,159 Python passes, seven GUI server/worker passes, GUI build and synthetic browser QA passed. Cached service and warm GUI p95 were 10.36 ms and 14.01 ms. Cold CLI p95 was 3,481.18 ms under contention. Historical results do not establish current health.

### Execution order

| Wave | Slot 1 | Slot 2 | Slot 3 | Exit |
|---|---|---|---|---|
| A, parallel | 1. Collector and calendar | 2. Identity evidence | 3. Distribution audit | Return three evidence summaries, including blockers |
| B, parallel | 4. Volunteer readiness | 5. Blind review custody | 6. CLI profiling preparation | Confirm synthetic isolation and select one benchmark run |
| C, exclusive | 6. Benchmark and conditional fix | Idle | Idle | Baseline and post-change comparison or documented no-change decision |
| D, integration | Coordinator runs final verification | Independent review of changed files | Idle | One consolidated decision with remaining owners |

Start human-dependent requests as soon as their packets are ready through the operator. Do not contact anyone directly. Continue independent tasks while waiting. A missing external decision is a valid pending result. Do not keep spawning replacement tasks.

## Shared rules for all workers

- Read the linked files before acting. Check current CLI help before using commands. Use the repository virtual environment and the existing GUI dependencies. Return the exact command and exit code for every claimed run.
- No live polling, collector controls, service installation, machine sleep, logout, reboot, permission changes to live storage, credential access, provider bypass, paid access, bulk acquisition, external upload or publication. Public official-source lookups are allowed for assignments 1 and 2. Never send private records to a search service.
- No commits, pushes, tags, visibility changes, Git history edits, file resets or destructive cleanup. No mutation of live databases, evidence, historical inputs or existing model artifacts. Do not alter thresholds to pass a check.
- No 11I materialization, 11D.3 rebuild, 12A benchmarking, model fitting, promotion or GPU provisioning. Performance timing of existing software is allowed. Avoid triggering production predictions or alerts.
- Label each result verified, failed, pending external evidence, or not run. Never infer a pass from a file existing. No independent attestation by an agent. Use aggregate public reporting and private evidence references.
- Run only focused offline checks against temporary fixtures during parallel work. The coordinator alone runs the full suite. Do not run concurrent benchmarks, Pytest or builds during timing.

## 1. Operations and calendar worker — 10D and 11Q.1

**Role** — Luna low for inspection. Return reproducible defects to the coordinator for Sol review. Read [10D](TASK_10D.md), [11H](TASK_11H.md), [11Q](TASK_11Q.md) and [11Q.1](TASK_11Q_1.md).

1. Inspect the user unit and the read-only observation commands below. Report the check time, service state, lock status, most recent successful cycle and source age separately. Do not assume the previous PID persists.
2. Compare the last two eligible sessions with the earlier snapshot. Report distinct IPOs, category coverage numerator and denominator, revisions, duplicates, missing versus unknown observations, parser issues and source failures. Treat inferred missed intervals as estimates. Record disk use and recovery evidence if available.
3. Check official NSE capital-market trading circulars for 2027, later amendments and special sessions. Distinguish trading, settlement and banking holidays. Record official link, publication date, segment, effective date and document hash when obtainable. Keep 2027 provisional if incomplete. Propose a reviewed calendar diff privately. Do not update the live calendar.
4. Review the existing recovery run sheet. Identify an operator-approved window outside active polling, stop conditions, pre/post counts, expected lock behavior and rollback. Leave restart, sleep, logout and reboot pending until genuinely exercised.
5. Run `tests/test_calendar_11q1.py` and relevant observation tests for any isolated candidate correction. Report discrepancies without restarting the collector.

```bash
systemctl --user show ipo-radar-observations -p MainPID -p ActiveState
.venv/bin/ipo research observations scheduler-status --json
.venv/bin/ipo research observations health-report --json
.venv/bin/ipo research observations verify --json
```

**Return** — A dated health delta, calendar evidence, operational risk list and next operator action. Running service, verified integrity and complete coverage are three separate statements.

## 2. Prospective identity worker — 11M and 11I readiness

**Role** — Sol medium for validation. Read [11M](TASK_11M.md), [11I](TASK_11I.md), [11D.2](TASK_11D_2.md), `scripts/prepare_task11m_manifests.py` and `tests/test_task11m.py`.

1. Start with genuinely observed prospective issues. Keep the 14 historical candidate windows separate. Use already authorized private inputs only. If no schedule exists, return the missing fields and stop before manifest creation.
2. For each candidate, check CIN or ISIN, exchange, provider IPO ID, unique issue/listing number, amendment revision and exact event window. Issuer-name similarity cannot establish an event join.
3. Obtain separate official evidence for issuer identity, event identity and first public availability. Preserve original source links and hashes privately. Record publication, availability, retrieval and observation times separately. Verify first-publication evidence by the earliest stage cutoff. A later download cannot establish earlier availability.
4. Check unique event IDs, ordered UTC day-one, day-two and closing cutoffs, amendment history and schedule hash. Two distinct qualified reviewers must explicitly attest to all three evidence checks. Do not manufacture IDs or approval fields. Quarantine conflicts and report missing evidence per reason.
5. Validate supplied, authorized candidate inputs using the existing 11M workflow in a fresh private directory only. Never overwrite an approved manifest. Check schedule mismatch and unapproved mapping rejection with synthetic fixtures. Do not invoke the 11I builder on real records.

```bash
.venv/bin/python -m pytest -q tests/test_task11m.py tests/test_task11i.py --tb=short
```

**Return** — Observed, reviewed, approved, pending and quarantined counts with denominators, required human decisions and stage coverage if actually computed. Report dataset eligibility as uncomputed unless a later authorized build establishes it. Zero approvals is acceptable.

## 3. Release and repository worker — 10E

**Role** — Luna low for inventory. Read [10E](TASK_10E.md), [release notes](RELEASE_NOTES.md), [release checklist](RELEASE_CHECKLIST.md) and the current package allowlist.

1. Inventory the tracked tree, untracked changes, historical model/Kaggle uploads, fixtures, automatic GitHub archives, curated ZIP and wheel separately. Distinguish current exposure from risks in future releases.
2. Compare release claims with actual RC2 platform evidence. Check installation, GUI checkout requirements, private dependencies and prediction limitations. Identify contradictions by file and line.
3. Review source origin, license evidence, redistribution scope and unresolved attribution for each asset class. Report secret findings by type and redacted location only. Tell the coordinator immediately about a plausible active secret. Do not copy its value.
4. Return proposed decisions for every pending row of the existing maintainer form, including options, impact and rollback. Do not sign the form or assume that an ignore entry removes tracked material. No tag changes or archive replacement.

**Return** — Surface-by-surface distribution matrix, prioritized recommended changes and the exact decisions still owed by the maintainer. Stable 10G remains blocked until disposition and verification.

## 4. Usability worker — 10F

**Role** — Luna low. Read [10F](TASK_10F.md), [local workflows](LOCAL_WORKFLOWS.md), [11N](TASK_11N.md) and `scripts/prepare_walkthrough.py`.

1. Reuse the existing protocol. Confirm the synthetic wrapper blocks network access and isolates all storage. Check a fresh score sheet has zero participants. Preserve the 19-versus-20 peer distinction, stale data and unavailable model scenario.
2. Check that the facilitator guide covers installation, issue lookup, subscription timeline, missing/stale interpretation and historical comparison across CLI and GUI. Avoid coaching. Record client, anonymous participant ID, task, unaided success, time, help and misunderstanding.
3. If genuine records were supplied, validate unique participants, missing tasks and denominator per task and client. Report failures individually. Require at least four of five unaided completions for every task and resolve any forecast-versus-history confusion. Repeat affected tasks after fixes.
4. If records are absent, return the existing session checklist and remaining actions. Do not simulate participants, infer usability from browser QA or recruit anyone.

**Return** — Actual participant count, completion table or pending status, reproducible UX defects and retest plan. Run `tests/test_walkthrough_fixture.py` only if fixture behavior needs verification.

## 5. Financial evidence custodian — 11C.1

**Role** — Luna low, packet integrity only. Read [11C.1](TASK_11C_1.md). Preserve reviewer blindness.

1. Confirm presence, permissions and hashes of the six PDFs and the blank 18-row transcription template without exposing answers. Do not send the packet or copy it into Git.
2. Confirm the reviewer receives source pages, blank fields and instructions only. The reviewer must independently transcribe values, periods, units, signs, basis and page references. Keep the frozen references and extractor output withheld until submission is sealed.
3. If no independent submission exists, stop at packet readiness. If an authorized submission exists, verify reviewer independence and immutable submission hash before reconciling. Preserve original discrepancies and unresolved items. Do not edit the reference to match a result.
4. Keep the unseen extraction and unsupported balance-sheet features excluded. This review cannot establish historical publication time or approve a training record.

**Return** — Packet integrity, genuine independent review status, discrepancy totals when available and remaining reviewer action. Never record an agent as the independent reviewer.

## 6. CLI performance worker — 11O.1

**Role** — Sol medium. Read [11O.1](TASK_11O_1.md), `scripts/benchmark_backend.py`, the CLI service and backend loader, and GUI detail worker tests.

1. During Wave B inspect benchmark fixture isolation, cache TTL, proxy controls, response parity and timing boundaries. Use the existing script's help. Reserve a quiet run with the coordinator. Never clear live caches.
2. During Wave C measure 100 reads per tier against the same isolated fixture. Report hardware, Python version, sample count, cold first request, p50, p95, maximum, RSS and failures. Use actual timings. Compare the default CLI detail path with the historical result. Separate startup, imports, model loading, data access and rendering using a bounded profile.
3. Targets are cached service p95 below 100 ms, warm GUI detail below 500 ms and end-to-end CLI detail below 1,000 ms. If the quiet run meets targets, stop. If it misses, identify the dominant cost. Implement only a narrow, evidence-backed correction in explicitly assigned CLI files and regression tests. Avoid redesigning the process model.
4. Preserve default backend call compatibility, explicit cache-only semantics, JSON keys, numerical precision, missing data, provenance, stale fallback, error codes, model availability and alert isolation. Never skip required model work, serve stale responses as fresh or hide startup from CLI timing.
5. Test missing and corrupt caches, worker exit, concurrent reads and CLI/GUI parity. Repeat the identical benchmark after changes. Return a truthful miss if preserving functionality prevents the target. Do not overwrite another contributor's edits.

```bash
.venv/bin/python scripts/benchmark_backend.py --help
.venv/bin/python -m pytest -q tests/test_cli_commands.py tests/test_backend_hardening.py --tb=short
npm --prefix gui test
```

**Return** — Before/after benchmark table, profile evidence, changed files, parity tests, limitations and rollback. Benchmark outputs stay private.

## Coordinator integration and final decision

1. Review each worker's actual diff against the starting state. Confirm no unauthorized changes, private outputs, hidden snapshot rewrites or new unreviewed data. Check new untracked files separately because `git diff --check` does not cover them. Recompute the protected hashes.
2. If implementation changed, run one complete verification after all edits. Capture logs and exit codes privately. When only documents changed, validate links, whitespace, claims and private path hygiene. Cite earlier test results as historical.
3. For GUI changes also run `node gui/qa.mjs` with a verified Playwright Chromium path, a loopback URL for the synthetic fixture, and an external private screenshot directory per [11N](TASK_11N.md). Never point QA at a real backend. Never count this as volunteer evidence.

```bash
env -u TERM .venv/bin/python -m pytest -q --tb=short
npm --prefix gui test
npm --prefix gui run build
git diff --check
```

4. Keep operational recovery, calendar, distribution, usability, financial review, identity approval, model evidence and CLI latency as separate decisions. A passing suite clears only the checks it ran.
5. Return a stable-release recommendation only after distribution review, five-person usability, analytics safety and same-revision release checks. A later operator decision is required for publication. Forecast qualification remains separate.
6. Keep 12A paused until approved evidence yields a meaningful eligible cohort change or a documented evaluation correction and authorization is granted. If all remaining actions depend on genuine evidence, switch to maintenance. Do not create another engineering phase to fill time.

### Required handoff from each worker

```text
Assignment and status
Starting revision and pre-existing edits
Files read and changed
Commands, exit codes and measured results
Evidence counts, denominators and missing information
Checks explicitly not run
Protected-artifact and live-state impact
Remaining blocker, owner and exact next action
Rollback for any change
```
