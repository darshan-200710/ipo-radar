# Task 11C — Validate financial extraction on unseen issuers

Checked 15 December 2026. Scope: a separate conservative extractor for restated filing statements, synthetic layout fixtures, a pre-frozen reference scorecard, and a post-freeze screen of unseen official prospectuses. All source PDFs, references, extractions and the detailed scorecard remain outside Git under `~/.config/ipo-radar/experiments/task11c/` (0700/0600). No database import, eligibility change, publication-time inference or model use occurred.

## Status

| Item | Result |
|---|---|
| Synthetic parser fixtures | 10 tests, all passing |
| Pre-frozen P&L references | 6 issuers, 18 annual records, 36 values |
| Exact agreement after unit normalization | **36/36 (100%)** |
| Missing years or value mismatches | 0 |
| Unit match | 6/6 documents |
| Basis match | 6/6 documents |
| Page match | 4/6 exact; 6/6 include the reviewed page among duplicate statements |
| Summary balance-sheet development check | 3/3 assets, 3/3 net worth, 3/3 borrowings decisions; no mismatches |
| Unseen-document screen (12 official prospectuses) | 1 extracted for review, 11 abstained, **0 values admitted** |
| Eligible historical events added | **0** |

The P&L extraction is validated against reviewed values for the six reference documents. The unseen screen is a coverage/abstention measurement only: those documents have no independent value review, so none of their extracted values are admitted to 11D.

## Freeze before rule work

The reference values were reviewed on 14 December 2026, before the 11C extractor existed, and were frozen on 15 December at 06:59 UTC:

| Private artifact | SHA-256 |
|---|---|
| `frozen-references.json` (09E reviewed values plus 09D reconciled values) | `74ab05ab6b545c059b0252e9d902e0ec82ad7fbcbe4c08db8eaa5112cb32e1d6` |
| `reserved-unseen.json` (12 11B prospectuses, hashes verified) | `61d9163bd379124b9149c498ca400ef921fef079dc7cf7749952065239f8ef80` |
| `freeze-manifest.json` | recorded with the two hashes above |

The reserved set was created from the [11B document manifest](TASK_11B.md) before extraction rules were written. Twelve PDFs carried private paths and matching SHA-256 values; three 11B rows reused already-known documents without an additional path and are not part of the screen.

The six P&L references are:

| Issuer | Basis | Unit | Reviewed page | Reference source |
|---|---|---|---:|---|
| Kay Cee Energy & Infra | standalone, unqualified heading | INR lakh | 145 | 09E review |
| Simca Advertising | standalone, unqualified heading | INR lakh | 227 | 09E review |
| Dhoot Transmission | consolidated | INR million | 345 | 09E review |
| Danish Power | standalone, unqualified heading | INR lakh | 212 | 09E review |
| Mahanadi Coalfields | consolidated | INR million | 325 | 09D reconciliation |
| Foodlink F&B Holdings | consolidated | INR million | 314 | 09D reconciliation |

Kay Cee, Danish and the two 09D issuers contain duplicate statement pages. The extractor selected an identical duplicate in each case; all reviewed pages are recorded in `duplicate_statement_pages`.

## Extractor

`scripts/extract_filing_financials_11c.py` is independent of the narrower 09D script. It uses local `pdftotext -layout` and requires, on one page:

- exactly one restated statement heading, with `Profit and Loss` or `Profit & Loss`;
- exactly one revenue-from-operations row and one profit-after-tax row;
- a tax-expense row between revenue and PAT;
- exactly one explicit INR/₹/Rs lakh, million or crore unit in the statement header;
- March 31 annual period columns, with interim columns identified and excluded;
- matching revenue/PAT column counts and PAT amounts aligned to the revenue columns;
- no duplicate fiscal year, no conflicting duplicate statement values, and no unsupported multi-line PAT row.

It preserves statement basis, unit, scale, fiscal period, sign, page, heading and row evidence, source SHA-256 and actual extraction time. Parenthesized amounts become negative decimals. Indian digit grouping is accepted. Lakh and crore values are converted only for normalized comparison (`INR_lakh` × 0.1, `INR_crore` × 10); raw values stay in the source unit. A printed dash is unavailable, never zero. Every record carries `restatement_flag: true`, `publication_evidence.status: not_established`, `publication_time_inferred: false` and `database_imported: false`.

A `--statement balance` mode handles summary balance sheets with total assets, net worth via total shareholders' funds, and borrowings. Borrowings are admitted only when both long- and short-term components are numeric in the same period, or when a total-borrowings row is numeric. It is a development feature, not part of the 100% P&L hold-out result.

## Synthetic fixtures

`tests/fixtures/11c/` and `tests/test_task11c_financials.py` cover the required edge cases without PDFs or network access:

| Fixture | Expected behaviour |
|---|---|
| Standalone lakh with Indian grouping and a parenthesized loss | Extract; negative sign preserved; ×0.1 normalization |
| Consolidated million with shifted headers and an interim column | Extract two annual records; exclude the nine-month column |
| Crore unit | Extract; ×10 normalization |
| Split/multi-page table | Abstain: missing PAT row |
| Dashed PAT cell | Abstain: amount-column mismatch; dash is not zero |
| Conflicting lakh/million unit lines | Abstain: ambiguous unit |
| Unlabelled period column | Abstain: missing period date |
| Conflicting duplicate statements | Abstain: conflicting values |
| Empty/scanned page | Abstain: no statement heading |
| Summary balance sheet with a dashed borrowing component | Extract assets/net worth; leave borrowings null with a recorded abstention |

The suite also checks that identical duplicates select deterministically. Run:

```bash
.venv/bin/python -m pytest tests/test_task11c_financials.py -q
# 10 passed
```

## Held-out scorecard

Reproduce privately:

```bash
.venv/bin/python scripts/score_11c_extraction.py \
  --references ~/.config/ipo-radar/experiments/task11c/frozen-references.json \
  --reserved ~/.config/ipo-radar/experiments/task11c/reserved-unseen.json \
  --balance-reference ~/.config/ipo-radar/experiments/task11c/balance-reference.json \
  --output ~/.config/ipo-radar/experiments/task11c/scorecard.json
```

Result: 6/6 documents extracted, 18/18 annual records, 18/18 revenue values and 18/18 PAT values exactly equal to the frozen references after unit normalization. There were no missing years, extra years or value mismatches. Basis matched on all six; the two standalone statements with unqualified headings were selected only through `--basis standalone`, and this selection is recorded in `basis_selection`.

The private scorecard (`scorecard.json`, SHA-256 `93a17b3221733e79a8dc0151d9d11633cf8a473627f08641c8618efe2fe6c05f`) contains field-level provenance. Extractor SHA-256 at scoring time: `6a792875b50a8c4ac5d025ab80e89b25d0de5e4de1a0bb720b3d502143703fa2`. Scoring script SHA-256: `2f3e5e60034e6f76eca436f177e9457a20e420044fdcbda5ac66f70c3f3bc958`.

### Summary balance sheet

A separate operator-reviewed example from Simca's summary balance sheet (PDF page 68, printed page 63) was added after the P&L freeze. It is explicitly **not** a held-out P&L score. The extractor matched total assets and net worth in all three years and reproduced the borrowings decision in all three: ₹28.19 lakh for FY2025 when both components are numeric, and `null` for FY2024/FY2023 where a printed dash makes a component unavailable. The private reference is `balance-reference.json`, SHA-256 `e344669fed75fbb085d48bba9c4741d408647b11197914cc0f2aeceec08d5cdd`.

## Unseen-document screen

The 12 reserved 11B prospectuses were passed through the frozen extractor after the P&L rules were final. Results:

| Outcome | Documents |
|---|---:|
| P&L extracted for review | 1 |
| P&L abstained | 11 |
| Summary balance sheet extracted | 0 |
| Summary balance sheet abstained | 12 |
| Values admitted | **0** |

Abstention reasons: 6 had no matching restated statement heading, 4 had a wrapped/multi-line PAT row that the row-based extractor refuses, 1 had multiple statement bases and no explicit selection, and 1 produced a review-only extraction. The single extraction is not evidence of correctness: it has no independent transcription, so its values stay unreviewed.

Failure reasons observed in the screen were **not** used to relax rules. Broader heading support and wrapped-row association would be tuning on the screen and must be tested on a new independent batch. The conservative 1/12 result is the honest coverage of this extractor on unfamiliar SME prospectus layouts.

## Model eligibility

Extraction success is separate from eligibility:

- Added eligible events: **0**.
- Publication time: not established for any extracted table; all records remain retrospective.
- Exact event join: not performed.
- Database import: none.
- Balance-sheet values: review-only; no accepted values are used in 11D.

The extractor therefore improves review throughput and field-level evidence, not coverage. Any future use in 11D must take only fields whose reference review is recorded, preserve the statement basis, and re-run eligibility independently.

## Limitations

- One reviewer produced the frozen references; independent second review remains pending.
- Only revenue from operations and profit after tax are in the 100% hold-out score. Assets, net worth and borrowings were checked against one additional development example, not a held-out batch.
- Net worth is a proxy equal to total shareholders' funds; the source row is recorded.
- The extractor does not support scanned PDFs, multi-page split tables, wrapped PAT labels or annual periods not ending March 31.
- Summary balance-sheet support requires a summary-style table; full two-sided balance sheets are abstained.
- The 12-document screen is purposive, not a population estimate.

## Independent verification follow-up (11C.1)

A blind second-review protocol and blank private transcription packet have been prepared in `~/.config/ipo-radar/experiments/task11c/review-11c1/`. The packet is populated only with source paths and verified source hashes, not extractor/reference values. No reviewer has been assigned and no independent values have been collected. See [TASK_11C_1.md](TASK_11C_1.md); keep this gate pending until a reviewer completes and freezes the transcript and a separate comparison is documented.

## Next step for 11D

Use only reviewed P&L fields with their statement basis and page evidence. Keep the balance-sheet feature excluded until an independent batch is reviewed. No eligibility claim should be made from this task, and no extracted value should bypass the publication-time or event-identity gates.
