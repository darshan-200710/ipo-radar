# Task 11M — prospective identity and schedule crosswalk

## Contract

`scripts/prepare_task11m_manifests.py` validates a private schedule JSON array and private candidate identity-evidence JSON, then emits versioned, create-only manifests under a new private output directory (`0700`; files `0600`). It stores the exact input hashes, explicit UTC stage cutoffs, crosswalk status/reason codes, exchange event identifiers, stable issuer identifiers, source references/hashes, and amendment revision lineage. It does not fetch, promote evidence, or create an 11I dataset.

A mapping is approved only when it has a stable CIN or ISIN (issuer name alone is insufficient), an exchange + provider IPO ID + issue/listing number, separately hashed evidence for issuer identity, exact event identity and first publication, valid published/available clocks with first-publication proof available by the earliest stage cutoff, and two distinct reviewers who explicitly attest to all three checks. Conflicts can be explicitly quarantined. Missing or inconsistent evidence stays pending/quarantined. Each schedule must have unique event IDs and explicit monotonic `day1 <= day2 <= close` UTC cutoffs. Amendments retain exchange, revision ID, content hash, source proof and separate publication/availability times; invalid clocks/order fail approval. No evidence is created by the validator.

The 11I CLI now requires a versioned 11M manifest and checks its pinned schedule hash before materialization. Only its `approved_mappings` projection is passed into the builder. Direct pure-function fixtures remain available for deterministic algorithm testing. The separate 11M CLI reads the observation store read-only and emits aggregate counts of mapped events with any cutoff-valid observation by stage (`dataset_eligibility: not_computed`, `dataset_generated: false`); it does not write event-level readiness rows or call `build_dataset`. One observation is not equivalent to complete event or model eligibility.

```sh
.venv/bin/python scripts/prepare_task11m_manifests.py \
  --schedule /private/schedule.json \
  --candidates /private/identity-candidates.json \
  --output ~/.config/ipo-radar/experiments/task11m/run-001
```

Use no `--output` directory already containing artifacts. Keep all issuer identifiers and evidence local. Run `scripts/build_11i_dataset.py` only after explicit authorization, schedule/crosswalk review, and sufficient real observations; this task does not authorize that build.

## Current evidence and readiness

The 11D.2 independent evidence review found **0/14** approved exact event joins and **0/14** verified cutoff-time first-publication proofs; one material conflict remains quarantined. Thus current approved crosswalk count is **zero**. The 11F ledger covers four NSE provider IDs, not canonical issuer events, and has no BSE evidence. A provider ID cannot be silently equated with a canonical ID. No private identity candidate file or approved schedule was available for a current-row join, so 11I event-stage eligibility is **not computable**, not zero demand. No 11I dataset was generated.

## Verification / limitations

Synthetic tests cover explicit/monotonic stage cutoffs, stable identifiers, event evidence, independent-review requirements, late-publication rejection, quarantine, amendment retention, private permissions/create-only outputs, approved-only builder loading, and aggregate-only readiness. These tests validate software rules, not the truth of supplied reviewer attestations or source evidence. An independent reviewer must still inspect source records and exact listing-event links.
