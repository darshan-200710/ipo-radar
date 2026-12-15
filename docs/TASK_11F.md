# Task 11F — Prospective observation coverage audit

**Snapshot:** 15 December 2026, ending 08:47:44 UTC (14:17:44 IST) · **Method:** SQLite immutable/read-only view of the active collector store. The collector was not interrupted, restarted, or otherwise controlled. The store SHA-256 was identical before and after the read-only measurement; SQLite integrity check returned `ok`.

## Aggregate coverage

| Measure | Snapshot result |
|---|---:|
| Observation cycles / accepted observation rows | 40 / 670 |
| Distinct provider IPO identifiers | 4 |
| Collection scope | NSE single exchange only |
| Provider state | 9 `HEALTHY`, 31 `INCOMPLETE` cycles |
| Parser failures / provider failures / revisions | 0 / 0 / 0 |
| Duplicate rows | 7 (deduplicated; no revision) |
| Subscription categories expected / observed | 8 / 7 |
| `sub_shareholder` observations | 0 |

The seven observed categories were `sub_qib`, `sub_nii`, `sub_snii`, `sub_bnii`, `sub_retail`, `sub_employee`, and `sub_total`. Employee observations covered three of the four provider identifiers; each other observed category appeared for all four. Category row totals are repeated samples over time, not unique event counts.

In the latest cycle, four active issue identifiers were represented in the missing-category ledger. There were 32 expected issue/category cells, 14 accepted timestamped values, and 18 missing cells: 16 reported as missing values and 2 as missing source timestamps. That is **43.75% active-cell completeness** for this cycle; it is not a claim about overall exchange coverage. The provider's `INCOMPLETE` state is appropriate. No missing field is converted to zero.

## Timestamp and session checks

- All 670 stored records carried `timestamp_provenance=provider_explicit`, a source time, and an application `available_at_utc`; no source-after-availability or missing-clock inconsistencies were found.
- Median source-to-availability lag was about 200 seconds; maximum was about 24,247 seconds. Publication-time fields were absent from all 670 records. Provider source timestamps therefore document source-update time, while `available_at_utc` documents local collection; neither is a retrospective first-publication timestamp.
- Median cycle interval was about 307 seconds. Two gaps exceeded ten minutes, both associated with the previously documented service/host/overnight gaps. The first left approximately the final 14 minutes of the 14 December bidding session unobserved; the next-day service start left the 15 December opening interval unobserved. No gap was backfilled.
- This store contains no BSE observations. There is no measured BSE category or session completeness to report.

## Reproduction and limits

Private aggregate: `~/.config/ipo-radar/experiments/task11f/prospective-coverage-summary.json`, mode 0600; parent directory 0700. SHA-256: `0ea1d403fbee78a54701a1d3733a3279b8993cfa69a244146c3a597d64ea2457`. It contains aggregate counts only, no issuer identifiers. The measurement used an immutable SQLite URI (`mode=ro&immutable=1`), selected from `provider_observation_cycles` and `provider_observations`, checked source time ≤ availability time, summarized explicit timestamp provenance and category sets, and checked the database hash before/after. Because the collector is active, this is a point-in-time snapshot; rerun at a later checkpoint to measure change.

**Conclusion:** prospective NSE capture is operating and timestamps are internally ordered, but substantive coverage is incomplete, shareholder category is absent, two active identifiers had no current category values, and BSE scope is unsupported. Do not relax eligibility. Prioritize adapter/category coverage and missed-session monitoring; keep gaps explicit.
