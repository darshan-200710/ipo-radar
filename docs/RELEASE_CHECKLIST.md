# Local release candidate review

Reviewed 15 December 2026 against `v0.2.0-rc.2` (`f666d46`) by the automated 10E package review; maintainer sign-off pending. Full evidence and remediation options: [TASK_10E.md](TASK_10E.md).

| Check | Decision |
| --- | --- |
| Private training reproducibility | Pass. Two local runs agreed on serialized weights, membership and reload probes. |
| Forecast qualification | Blocked. No qualified prospective cohort. Keep weights and forecast outputs out of distribution. |
| RC2 wheel | Cleared for evaluation. SHA-256 `f039400773b17fa50473c3ceb59ef6dd85e8b1151b4627e5c84b2884432be8dd`; 126 members; no models, data, fixtures or private paths. |
| Curated source export | Cleared for evaluation. SHA-256 `68a98dd713037b16f2249dd01933b0ed6e7ec93009b9ce645c46c07ed9f39d95`; 140 members; no history, tests, GUI, fixtures or models. |
| Public Git tag and generated source archives | **Blocked.** `v0.2.0-rc.2` exposes 73 `models/` paths (28.6 MB), including `models/bundle.joblib`, Kaggle Parquet uploads and logs. GitHub-generated archives include them. Do not distribute the public checkout as a reviewed artifact. Maintainer decision on visibility, history rewrite or tag handling is pending. |
| Original Git history | Exclude. History contains model uploads, weights, reports, logs and personal filesystem paths. Removing files from `HEAD` does not remove earlier copies. |
| Fixture rights | Exclude. 50 third-party fixture files require individual review; several licences are non-commercial, share-alike, unknown or absent. |
| Secret review | Partial pass. No private-key, AWS, GitHub, OpenAI-style or Slack token signatures found in 674 scanned text blobs. Ten credential-like assignments are test code only; one email is synthetic. The scan skipped 11 binary or oversized blobs, including both joblib bundles and Parquet, and does not prove absence in binaries, archives or deleted GitHub artifacts. Historical home paths remain in 13 blobs. |
| Documentation alignment | Partial. RC2 Windows install, demo and synthetic training passed CI, but `docs/RELEASE_NOTES.md` still says Windows execution is pending. README archived-model context is stale after Task 09B. Corrections are queued for `main`; RC2 assets stay immutable. |
| Linux wheel and offline demo | Passed RC2 CI and a fresh install on 15 December 2026 (Python 3.15, empty state, no training files); demo reported `integrity_verified` and `closing_committed`. |
| Windows execution | Passed RC2 wheel installation, demo and synthetic training in CI runs `49337462280` and `49341431698` (Windows and Ubuntu). |
| Five-person walkthrough | Pending genuine user feedback. Automated rehearsal is recorded separately in [TASK_10F.md](TASK_10F.md) and is not a substitute. |
| Stable release | Blocked pending 10E maintainer clearance, 10F results, accurate data-age behavior and a clean candidate revision. |

Recheck hashes after any edit. Do not ship a source checkout, raw notebooks, provider responses, private configuration, logs, trained weights, Git metadata, fixtures or historical reports. A clean wheel or curated export does not establish redistribution rights for excluded upstream data.
