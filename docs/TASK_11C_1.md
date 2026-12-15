# Task 11C.1 — Independent financial extraction verification

**Status: prepared; independent review not yet performed.** This follow-up asks a second reviewer to independently transcribe the six frozen reference prospectuses and compare those transcriptions with the already-frozen reference values and extractor scorecard. It is not a request to tune extraction rules, admit the unseen screen value, or infer publication-time availability.

## Reviewer independence and blinding

1. Assign a reviewer who did not create the frozen reference values, extraction rules, scorecard, or source-page transcription. Record a reviewer code and date, not personal details in the evidence artifact.
2. Give the reviewer read access to the six exact source PDFs and the blank worksheet under `~/.config/ipo-radar/experiments/task11c/review-11c1/`. Confirm source SHA-256 values before review.
3. Do **not** show the reviewer `frozen-references.json`, `scorecard.json`, extractor output JSON, or prior evidence excerpts until their independent transcription is complete and frozen. The worksheet contains source paths and document hashes only.
4. For each source, locate the restated annual statement independently. Record fiscal year, statement basis, printed unit/scale, revenue from operations, profit after tax, page and enough row/column context to reproduce the reading. Preserve signs, parentheses, dashes, and unavailable amounts; do not convert or impute while transcribing.
5. The reviewer should report ambiguity or abstention rather than negotiate a value. Any adjudication occurs only after the independent worksheet has been hashed and frozen.

## Reconciliation after freeze

The maintainer (or a third person) compares reviewer entries with the frozen references and extractor scorecard after the reviewer signs off. Normalize units using the documented conversion rules only for comparison; retain the raw transcription. Report separately:

- exact agreement by document, fiscal year, and field;
- unit, basis, period, page and sign agreement;
- independent reviewer abstentions and disagreements, with adjudication evidence;
- whether the existing 36/36 reference comparison remains valid;
- limitations: only six reference documents, one reviewer, and no new unseen-document values admitted.

Do not change extraction code or references during this verification. A mismatch is a review finding, not permission to alter the reference in place. Preserve original artifacts, create a versioned adjudication record, and rerun the scorecard only after an explicit reviewed correction.

## Current private packet

The blank worksheet is at `~/.config/ipo-radar/experiments/task11c/review-11c1/independent-transcription.csv`; reviewer instructions and the restricted source map are in the same mode-0700 directory. The six PDFs are the frozen sources named by `frozen-references.json`; four are under the private 09E experiment and two under 09C. The packet contains no extractor values or frozen expected values. Do not commit the packet, PDFs, source map, or completed worksheets.

## Acceptance gate

11C.1 remains **pending** until an independent reviewer has completed and frozen the transcript, the comparison is reproducible, disagreements are adjudicated with evidence, and the resulting report is added here in redacted aggregate form. Until then, all unseen extraction values remain excluded from datasets and model features; no publication timestamp or event identity is inferred.
