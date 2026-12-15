# Task 11R.1 — final engineering verification

## Checklist

- [x] Fresh full Python suite after all Task 11O.1 / 11Q.1 code edits — **1,159 passed, 0 failed, 0 skipped in 19m 12s; exit code 0** (the first run exposed a default-path keyword regression; fixed before the successful reruns)
- [x] GUI server/worker regression tests (7 passed)
- [x] GUI production build (`tsc --noEmit` and Vite build passed)
- [ ] Portable browser QA on an isolated synthetic backend (blocked: no Chromium executable available; not run as genuine evidence)
- [x] Final non-contended RSS-inclusive 100-read benchmark
- [x] Protected private artifact checksum review (local baseline plus post-change comparison)
- [x] Review the relevant implementation diff; preserve pre-existing unrelated work (worktree remains mixed and uncommitted)
- [x] Check private artifact scope and ignored build outputs; pre-existing tracked model/Kaggle artifacts are documented below
- [x] Confirm the collector was not controlled by this task; user service active at follow-up (PID 3252)

## Protected artifact verification

The private Kaggle upload manifest was checked against all 56 listed file sizes and SHA-256 digests; all matched, and no unmanifested source files were present. A local comparison hash was recorded outside the repository for the model bundle and upload manifest. It is not a published artifact signature or a claim about upstream authenticity; it only detects any change during this engineering task. Post-change comparison confirms the bundle and manifest match the baseline; all 56 manifest-listed files still match and no unmanifested package source was found. `gui/.cache`, `gui/dist`, and `gui/node_modules` are ignored, and no private database/evidence files were newly added. Important scope note: `models/bundle.joblib` and the Kaggle upload tree are already tracked by the repository (not new changes in this task); the local Git ignore rule for `models/*.joblib` does not retroactively untrack the bundle. The private hash baseline is stored outside the repository at `/tmp/opencode/task11r1-protected-hashes.json`.

No Chromium executable is installed or discoverable in this environment, so `gui/qa.mjs` was not run against even an isolated synthetic backend. GUI unit/worker tests passed **7/7** and the production build passed. Synthetic browser QA is therefore not part of the verified baseline; it is not genuine human usability evidence.

The initial system-level check queried the wrong service scope. The read-only follow-up `systemctl --user show ipo-radar-observations -p MainPID -p ActiveState` reported active with PID 3252. This confirms process state only. No restart or recovery action was performed.

## Working-tree review boundary

The worktree contained many uncommitted files from the preceding 11A–11R work before 11R.1 began. No changes will be discarded or committed. The reviewed implementation diffs are limited to the cold-import/cache-only worker path and the calendar-year status; broad unrelated tracked and untracked work remains from earlier tasks. The model/Kaggle artifacts are pre-existing tracked files, and no private DBs, browser screenshots, or logs were added by this task. An initial benchmark overlapped the first full suite; final benchmark ran separately after the passing suite.

## Completion summary

Final verification: fresh Python run **1,159 passed, 0 failed, 0 skipped in 19m 12s; exit code 0**; GUI server/worker tests **7 passed**; GUI production build passed; isolated synthetic browser QA **not run** (no Chromium executable available); protected artifact comparison passed. The separate 100-read benchmark (17:13:51 +05:30) measured service p95 **13.44 ms**, CLI p95 **3,251.32 ms** (target missed), GUI p95 **21.03 ms** (target met), and worker RSS **477,409,280 bytes** (about 455.2 MiB). Worker remained ready after the sample; first GUI request was cold (max 2,306.76 ms). CLI cold-start target remains unmet because avoiding required model loading would violate the current prediction contract. 2027 official calendar remains unverified. Collector was confirmed active in a follow-up read-only user-service check (PID 3252) and was not controlled by this task. No GitHub publication, release, collector control, Task 12A, model retraining/tuning, or production forecast is in scope.
