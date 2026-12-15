# Task 11D.2 — Identity and publication provenance verification

**Status: evidence review complete; no pilot event approved.** This read-only review rechecked the 11B source manifest and 11D.1 crosswalk, separating issuer identity clues, exact listing-event identity, document retrieval, and first provable public availability. It did not download source documents, alter a row, make a network request, or use an inferred timestamp.

## Results

| Measure | Result |
|---|---:|
| 11D.1 viable candidate windows reviewed | 14 |
| Candidate identity notes that claim issuer/CIN agreement | 11 |
| Audited table has CIN or ISIN column for independent comparison | No |
| Exact document-to-audited listing-event joins approved | 0 |
| Verified first-public timestamps at the relevant prediction cutoffs | 0 |
| Candidate with a material issuer/event/price conflict quarantined | 1 additional document; not a viable candidate |
| Candidate-source retrieval timestamps present in the 11B manifest | 12 |

The CIN matches are claims recorded by the original single reviewer, not independently corroborated against an identifier in the audited row. A prospectus can establish the issuer named in that document; it does not alone prove that the document is for the audited listing event, particularly where the row lacks CIN/ISIN, exchange notice number, and listing notice. The 11A-reused evidence also has incomplete retrieval metadata. No exact event join is promoted.

For 12 retrieved source files, the manifest records retrieval on 15 December 2026. That demonstrates only that those URLs returned a file at that later retrieval time. It does **not** establish when the file first became public or that it was available before its issue-window cutoff. Three reused sources have no retrieval time in the 11B manifest. Date/time text embedded in BSE filenames is treated as a locator clue, not publication proof. No document creation date, URL naming convention, search-engine date, listing date, or final subscription total was used as a substitute for publication provenance.

## Identity and availability admission rule

Keep issuer-level identity separate from event identity. An exact event join requires an independently attributable stable issuer key (for example CIN/ISIN) **and** exchange/listing evidence that ties that issuer to this particular event and audited listing date. Ambiguous relistings or conflicting issue terms remain quarantined. To establish point-in-time availability, require an exchange/SEBI filing receipt, dated public listing/archive record, or trustworthy timestamped archive capture for the exact document/version, with the evidence time at or before the feature cutoff. A later retrieval can set an “available no later than retrieval” bound, never a historical first-publication time.

## Private evidence and reproducibility

The per-event cross-check is stored outside Git at `~/.config/ipo-radar/experiments/task11d2/identity-publication-review.json` (mode 0600; parent mode 0700), SHA-256 `30ab2691aba5cd43263373a253c67c6bcb04c5341b5a5d67cd97a5c26317b23f`. It records the 11B retrieval timestamps, source hashes/URLs, identity-note claims and quarantine status per pilot row. Inputs were the frozen 11D.1 private matrix, 11B blocker report and 11B document manifest. No source file was changed.

## Decision

**Actual eligibility gain remains zero.** Do not backfill identities, dates, terms or features, and do not start bulk acquisition. The next admissible step is a bounded, non-bulk search for exact exchange listing/ISIN evidence and timestamped filing receipts for only the candidate events. Re-run identity review independently before admitting any candidate. SAR Televenture remains quarantined unless an exchange notice and stable identifier resolve the conflict.
