# Beginner issues

These are starter tasks grounded in current files and test commands. They do not require private data, network access, or forecast claims. Check the current issue tracker before taking one so work is not duplicated.

1. **Add edge cases to CLI output formatting** — Review `src/ipo_radar/cli/fmt.py` and `tests/test_cli_pure.py`. Add a small synthetic test for an empty or unusual display value, then make the smallest formatting fix if needed. Run: `.venv/bin/python -m pytest -q tests/test_cli_pure.py`.
2. **Improve snapshot timestamp validation** — Review `src/ipo_radar/live/snapshots.py` and `tests/test_live_snapshots.py`. Add a test for a malformed or timezone-naive timestamp and ensure it is handled explicitly. Run: `.venv/bin/python -m pytest -q tests/test_live_snapshots.py`.
3. **Clarify source-health output** — Review `src/ipo_radar/live/health.py` and `tests/test_live_health.py`. Improve a confusing status/help string while preserving the existing status contract. Run: `.venv/bin/python -m pytest -q tests/test_live_health.py`.
4. **Add a keyboard accessibility check or fix** — Review `gui/src/components/DetailPanel.tsx` and `gui/src/styles.css`. Ensure a visible control has a clear accessible name/focus state, with no new dependency. Run: `(cd gui && npm run build)`.
5. **Document an offline demo troubleshooting case** — Review `CONTRIBUTING.md` and `docs/RELEASE_REHEARSAL.md`. Add a concise resolution for a reproducible setup error, without claiming it was observed unless you reproduce it. Check: `git diff --check`.
6. **Add a synthetic health-report edge case** — Review `src/ipo_radar/live/observation_store.py` and `tests/test_observation_store.py`. Keep same-session potential gaps distinct from confirmed outages. Run: `.venv/bin/pytest -q tests/test_observation_store.py`.
7. **Improve a browser QA assertion** — Review `gui/qa.mjs` and `gui/server/index.test.mjs`. Use only the synthetic QA service, assert an accessible outcome, and do not treat it as volunteer usability evidence. Run the documented browser QA command in `docs/TASK_11N.md`.
8. **Clarify data-flow docs** — Review `docs/ARCHITECTURE.md`; document a component boundary without private paths or unsupported forecast claims. Check: `git diff --check`.

For all tasks, use synthetic data and avoid copying fixture content from third-party sources. Include the exact command and observed result in the pull request. Forecast quality work requires provenance and leakage review and is not a beginner starter task.
