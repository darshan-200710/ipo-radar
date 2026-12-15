# Task 11P — open-source contributor experience

Improved the clean-checkout workflow in `CONTRIBUTING.md`, documented component/data trust boundaries in `docs/ARCHITECTURE.md`, added offline/synthetic starter tasks in `docs/BEGINNER_ISSUES.md`, clarified redaction in the bug template, and extended the PR checklist for browser QA and collector/store isolation. `SECURITY.md` already provides a private vulnerability route and advises synthetic, temporary reproductions; it remains the canonical security policy.

Development setup is Python 3.12+ with `python -m pip install -e '.[dev]'`; the offline synthetic demo and tests use temporary/local fixtures. GUI work is optional and requires Node 22.12+, `npm ci`, build and browser assertions. Automated QA is explicitly not volunteer research. No private artifacts, provider payloads or unsupported forecast claims were added.

Clean-clone setup is documented, but a new clone/venv install was not repeated during this task because the full repository suite and toolchain already existed in the workspace. Platform checks not run: Windows and macOS. No issue tracker or GitHub publication was performed.
