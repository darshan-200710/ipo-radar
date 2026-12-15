# Task 11D.1 — Frozen-pilot eligibility audit

**Decision: keep the dataset rebuild, bulk acquisition, and model retraining paused.** The audit reconciles the frozen 25-event 11A pilot against the audited table, the frozen 09A A baseline, and the A–G variant predicates. It is read-only: no data rows were imported or changed, no network calls were made, and no model was trained.

## Reconciliation

| Membership / disposition | Pilot events |
|---|---:|
| Frozen pilot IDs | 25 unique |
| Full audited table | 25 |
| 09A unique-event universe | 25 |
| 09A A structural baseline (1,147 eligible overall) | 0 |
| 09A B existing-consolidated reference benchmark | 25 |
| Approved exact document-to-event joins | 0 |
| Verified first-publication times | 0 |
| Actual new unique-event or verified A gain | 0 |

B is reference-only and does not constitute exchange-native evidence or core readiness. For A, all 25 stored 09A eligibility rows have the reason codes `missing_open_date` and `missing_market_index_context`. Per-event detail, including audited identifiers and evidence, remains private.

## Variant replay (pilot membership)

| Variant | Included | Excluded | Exact exclusion reason across excluded rows |
|---|---:|---:|---|
| A — structural baseline | 0 | 25 | Missing opening date and market-index context |
| B — existing consolidated benchmark | 25 | 0 | — (reference-only) |
| C — NSE native | 0 | 25 | No genuine NSE timestamped observations |
| D — BSE native | 0 | 25 | No genuine BSE timestamped observations |
| E — verified consolidated exchange | 0 | 25 | Identity not verified for consolidation |
| F — subscription trajectory | 0 | 25 | No genuine timestamped subscription observations |
| G — fundamental plus market context | 0 | 25 | Pre-open cutoff or listing schedule unavailable |

All 25 lack a genuine timestamped subscription trajectory, so candidate structural recovery does not make the pilot core-ready. The variant reason counts are also in the private matrix.

## Recovery and leakage assessment

The frozen 11B dispositions classify 14 candidate issue windows as viable terms. Under those *hypothetical* dates, the existing 09A cutoff code calculates market context for all 14 and the structural A predicate conditionally passes all 14. This is a conditional ceiling, **not an eligibility gain**: none of the event joins or first-publication times is approved/verified, and candidate terms were not written to the audited dataset. The index archive's dated observations can supply these values under the current point-in-time algorithm, but the archive does not establish when the historical vendor data first became public. No final subscription totals were used to infer intraday demand.

One additional prospectus has a material identity/window/price conflict and is quarantined; it is not included in the 14 viable-window diagnostic. Price-band-only recovery and fresh-issue-percentage-only recovery yield no A gain. Subscription-only recovery does not satisfy A and does not establish C/D/F without genuine timestamped exchange observations. 11C financial extractions remain review-only and provide no G gain absent approved joins and pre-cutoff filing availability.

## Reproducibility and private evidence

Run the read-only audit twice into distinct private directories:

```bash
.venv/bin/python scripts/audit_11d1_eligibility.py --output-dir ~/.config/ipo-radar/experiments/task11d1/run-1
.venv/bin/python scripts/audit_11d1_eligibility.py --output-dir ~/.config/ipo-radar/experiments/task11d1/run-2
```

Both runs produced matrix content hash `21110c9db9dd08fc3165061fe4d071668a2b70427f6dc7b5b97a946e52e01a7a`. Run 1's private `eligibility-matrix.json` SHA-256 is `0bb7bb4fbb97e6787b494e4a88852c26ecec0b478e1ff1ef7e950f949ef5a7ed`. Input hashes are embedded in each private run manifest; the audited parquet, 09A eligibility artifact, and 09A dataset manifest hashes were identical before and after each replay. The private matrix and per-event identifiers/evidence must not be committed.

Focused regression tests cover duplicate IDs, ambiguous event joins, late or unknown publication timestamps, missing market-session inputs, and absent subscription trajectories: **5 passed**. The public aggregate intentionally omits all issuer/event-level evidence.

## Gate

Do not rebuild, bulk-acquire, or retrain based on these diagnostics. Reconsider only after exact event joins and first-publication evidence are independently verified at the relevant cutoffs, then rerun the audit with those accepted inputs. The present evidence supports no actual gain.
