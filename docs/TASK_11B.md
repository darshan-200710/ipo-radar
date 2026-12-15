# Task 11B — Recover verified historical events

Run on December 15, 2026 with `scripts/analyze_11b_blockers.py` over the frozen 25-row 11A pilot. This is a private, read-only replay plus a bounded official-source document search. It performs no dataset import, no audited-data edit, no training, no promotion and no in-repository evidence write. Documents, the manifest and the replay report stay under `~/.config/ipo-radar/experiments/task11b/`, outside Git, with directory mode 0700 and file mode 0600.

```bash
.venv/bin/python scripts/analyze_11b_blockers.py
```

The script rejects an output path inside the repository, validates the audited baseline against the 11A source hash, verifies every new private PDF against its recorded SHA-256, and rejects a document manifest whose `no_document` list does not match the frozen pilot. It never approves an identity join or a historical publication time.

## Frozen inputs

| Input | SHA-256 |
|---|---|
| `task11a/pilot-rows.json` | `30cf2915e164b1dc3bb32660dd13064088b4af077f84dffeaaa6efb2e2cf249a` |
| `task11a/summary.json` | `2e0d798976d4980c10926ba043927bf0fa4b24f6234e77c06d8fb3c11a45bce5` |
| `data/processed/ipos.audited-v2.parquet` | `9b319ffcd14c80ccc93b6903f5765f432bc0f545e13f0f0c4a2c02b8b64eeacb` |
| `task11b/document-manifest.json` | `0f2ffc3121bb0b6bdc7bee73ee98540a541675b3db39c6f7cfbd99138f715e7a` |
| `task11b/blocker-analysis.json` | `4d4fde4c051f6d58b82d51f3b7ed265f5002d388a94ccc3dac1f02a833362aa2` |

The audited file was hashed before and after the replay and did not change. All 25 pilot IDs already exist in the audited baseline; `unique_new_ipo_ids` is **0**. Term recovery therefore cannot add unique events by itself.

## Bounded official-source search

The plan's first search pass prioritised permitted exchange notices, offer documents and amendments. This pass used manual web search restricted to official NSE, BSE and issuer hosts, with no automated crawling and no paid archives. Twelve new public prospectuses were retrieved and hashed. Three documents were already reused from 11A. Ten rows produced no official prospectus in this bounded pass. One row produced a document that conflicts with the audited row and was quarantined.

**Documents found: 15/25.** **Viable candidate rows: 14/25.** **New documents this pass: 12.** **Reused 11A documents: 3.** **Quarantined: 1.** **No document: 10.**

Finding a prospectus is not proof that it was publicly available at a historical prediction cutoff. Every candidate retains `publication_time_verified=false` and `exact_event_join_approved=false`. A retrieval timestamp in 2026 does not establish 2015, 2021 or 2024 availability.

### New documents

| Issuer | Doc / host | Issue window | Price band (₹) | SHA-256 prefix | Identity note |
|---|---|---|---|---|---|
| Focus Business Solution Limited | BSE prospectus | 2021-06-30 to 2021-07-05 | 19 fixed | `46c9ca2cd5f2ce97` | Audited close date is identical; listing notice not retrieved |
| Supreme (India) Impex Limited | NSE prospectus | 2015-03-16 to 2015-03-18 | 60 fixed | `e75e3aa1471bf9fd` | Name, CIN and price match; listing notice not retrieved |
| Cool Caps Industries Limited | NSE prospectus | 2022-03-10 to 2022-03-15 | 36–38 | `e4c89efb98beadc0` | Name, CIN and final price match; listing notice not retrieved |
| Pritika Engineering Components Limited | NSE prospectus | 2022-11-25 to 2022-11-30 | 29 fixed | `093d62107d9f8e18` | Name, CIN and price match; listing notice not retrieved |
| Global Pet Industries Limited | NSE prospectus | 2023-06-29 to 2023-07-03 | 49 fixed | `c3230a73c246426c` | Name, CIN and price match; listing notice not retrieved |
| Supreme Power Equipment Limited | NSE prospectus | 2023-12-21 to 2023-12-26 | 61–65 | `f796b68eeec9cc02` | Name, CIN and final price match; listing notice not retrieved |
| AIK Pipes and Polymers Limited | BSE prospectus | 2023-12-26 to 2023-12-28 | 89 fixed | `9c50eaea1e744bf4` | Name, CIN and price match; listing notice not retrieved |
| SAR Televenture Limited | NSE prospectus | 2023-11-01 to 2023-11-03 | 55 final only | `9eed4ff3d9807201` | **Quarantined**: audited row is ₹210 with a 2024-07-29 listing |
| Anya Polytech & Fertilizers Limited | NSE prospectus | 2024-12-26 to 2024-12-30 | 13–14 | `d213f86f73be910d` | Name, CIN and final price match; listing notice not retrieved |
| Supertech EV Limited | Issuer-hosted prospectus | 2025-06-25 to 2025-06-27 | 87–92 | `fcbf17391bd25d4d` | BSE SME issuer copy; name, CIN and final price match; listing notice not retrieved |
| Vashishtha Luxury Fashion Limited | Issuer-hosted prospectus | 2025-09-05 to 2025-09-10 | 109–111 | `4a0211ef878b1528` | BSE SME issuer copy; name, CIN and final price match; listing notice not retrieved |
| SPEB Adhesives Limited | NSE prospectus | 2025-12-01 to 2025-12-03 | 52–56 | `048405928a44beba` | Name, CIN and final price match; listing notice not retrieved |

Source URLs:

- `https://bseindia.com/corporates/download/329404/SME_IPO%20Open/Prospectus%20-%20Focus%20Business%20Solution%20Limited_20210624174303.pdf`
- `https://nsearchives.nseindia.com/emerge/corporates/content/Supreme_Impex_Prospectus.pdf`
- `https://nsearchives.nseindia.com/emerge/corporates/content/CoolCaps_PROSP.pdf`
- `https://nsearchives.nseindia.com/emerge/corporates/content/PritikaEngineering_PROSP.pdf`
- `https://nsearchives.nseindia.com/emerge/corporates/content/GPIL_PROSP.pdf`
- `https://nsearchives.nseindia.com/emerge/corporates/content/SupremePower_PROSP.pdf`
- `https://bseindia.com/corporates/download/383092/SME_IPO%20Open/1.%20AIK_Prospectus_20231219180814.pdf`
- `https://nsearchives.nseindia.com/emerge/corporates/content/SAR_Televenture_PROSP.pdf`
- `https://nsearchives.nseindia.com/emerge/corporates/content/AnyaPolytech&FertilizersLimited_PROSP.pdf`
- `https://supertechev.com/wp-content/uploads/2025/08/Prospectus_Supertech-Ev.pdf`
- `https://vashishthaluxuryfashion.com/wp-content/uploads/2025/09/Prospectus_compressed-sept25.pdf`
- `https://nsearchives.nseindia.com/emerge/corporates/content/SpebAdhesivesLimited_PROSP.pdf`

Full URLs, retrieval timestamps, byte counts, page references, evidence tokens, CINs and full hashes are in the private manifest. The 11A documents for Kay Cee, Identical Brains and Simca remain referenced by their 09E/11A receipts.

### Quarantine

SAR Televenture is the only new document collision. The official prospectus describes a ₹55 fixed-price SME issue that opened on November 1, 2023 and closed on November 3, 2023. The audited row says ₹210 and a July 29, 2024 listing. A later relisting, adjustment or identity mismatch is possible; none is proven. The row is not repaired, not counted as a candidate and remains in the no-join population. This is exactly the kind of collision the plan requires quarantining rather than fuzzy-matching.

## All 25 dispositions

`Candidate` means an official document supplies a candidate issue window and at least one term; the exact event join and historical publication time remain unapproved. `No doc` means no official prospectus was retrieved in this bounded pass, not that none exists. `Reused` is an 11A candidate.

| Stratum | Company | Status | Candidate window / band | Principal remaining class |
|---|---|---|---|---|
| 2012–2016 | Pyxis Finvest Ltd | No doc | — | Source discovery |
| 2012–2016 | Chemtech Industrial Valves Limited | No doc | — | Source discovery; only a current listing/annual report surfaced |
| 2012–2016 | Supreme (India) Impex Limited | Candidate | 2015-03-16 to 2015-03-18; ₹60 | Publication time, exact join, fundamentals, context |
| 2012–2016 | CHD Chemicals Ltd | No doc | — | Source discovery |
| 2012–2016 | Majestic Research Services and Solutions Limited | No doc | — | Source discovery |
| 2017–2020 | Viram Suvarn Ltd | No doc | — | Source discovery |
| 2017–2020 | Aayush Art and Bullion Limited | No doc | — | Source discovery |
| 2017–2020 | Tasty Dairy Specialities Limited | No doc | — | Source discovery |
| 2017–2020 | Sky Gold and Diamonds Limited | No doc | — | Source discovery; only current filings surfaced |
| 2017–2020 | Net Pix Shorts Digital Media Limited | No doc | — | Source discovery |
| 2021–2023 | Focus Business Solution Limited | Candidate | 2021-06-30 to 2021-07-05; ₹19 | Publication time, exact join, fundamentals, context |
| 2021–2023 | Cool Caps Industries Limited | Candidate | 2022-03-10 to 2022-03-15; ₹36–38 | Publication time, exact join, fundamentals, context |
| 2021–2023 | Pritika Engineering Components Limited | Candidate | 2022-11-25 to 2022-11-30; ₹29 | Publication time, exact join, fundamentals, context |
| 2021–2023 | Global Pet Industries Limited | Candidate | 2023-06-29 to 2023-07-03; ₹49 | Publication time, exact join, fundamentals, context |
| 2021–2023 | Supreme Power Equipment Limited | Candidate | 2023-12-21 to 2023-12-26; ₹61–65 | Publication time, exact join, fundamentals, context |
| 2024 | AIK Pipes and Polymers Limited | Candidate | 2023-12-26 to 2023-12-28; ₹89 | Publication time, exact join, fundamentals, context |
| 2024 | Kay Cee Energy & Infra Limited | Reused | 2023-12-28 to 2024-01-02; ₹51–54 | Publication time, exact join, fundamentals, context |
| 2024 | Varyaa Creations Limited | No doc | — | Source discovery |
| 2024 | SAR Televenture Limited | Quarantined | 2023-11-01 to 2023-11-03; ₹55 | Identity conflict with audited ₹210 / 2024-07-29 |
| 2024 | Identical Brains Studios Limited | Reused | 2024-12-18 to 2024-12-20; band unknown | Publication time, exact join, band, fundamentals, context |
| 2025–2026 | Anya Polytech & Fertilizers Limited | Candidate | 2024-12-26 to 2024-12-30; ₹13–14 | Publication time, exact join, fundamentals, context |
| 2025–2026 | Supertech EV Limited | Candidate | 2025-06-25 to 2025-06-27; ₹87–92 | Publication time, exact join, fundamentals, context |
| 2025–2026 | Vashishtha Luxury Fashion Limited | Candidate | 2025-09-05 to 2025-09-10; ₹109–111 | Publication time, exact join, fundamentals, context |
| 2025–2026 | SPEB Adhesives Limited | Candidate | 2025-12-01 to 2025-12-03; ₹52–56 | Publication time, exact join, fundamentals, context |
| 2025–2026 | Simca Advertising Limited | Reused | 2026-05-08 to 2026-05-12; official band unresolved | Publication time, exact join, band, fundamentals, context |

## Eligibility replay

The replay uses only the existing 11A terms and the reviewed document manifest. It does not import, backfill or promote any value. Hypothical rows stay in the private report.

| Scenario | pre_open | day1 | day2 | close | pre_listing | Core-ready at any stage |
|---|---:|---:|---:|---:|---:|---:|
| Audited baseline | 0 | 0 | 0 | 1 | 25 | 0 |
| 11A candidate terms | 3 | 3 | 3 | 4 | 25 | 0 |
| 11B document candidates | 14 | 14 | 14 | 14 | 25 | 0 |
| Hypothetical full date/band repair | 25 | 25 | 16 | 25 | 25 | 0 |

The 11B candidate cutoffs improve because 14 rows now have a candidate issue window. They still do not produce a single core-ready row: every row is missing `fresh_issue_pct`, market context (`idx_ret_5d`, `idx_ret_20d`, `idx_vol_20d`, `vix_level`) and the day-1, day-2 and close subscription readings. The hypothetical row shows the ceiling of term-only repair: 25 rows can have cutoffs, but still **zero** are core-ready. Eight Monday listings leave only one hypothetical trading session, so `day2` remains 16 even in that counterfactual; that is a calendar artefact, not additional evidence.

**Actual net new eligible IPOs: 0.** **Actual exact joins: 0.** **Actual historically verified pre-cutoff recoveries: 0.** All 25 rows are already in the audited baseline, so even a fully approved term repair would correct existing events rather than add unique IDs.

## Remaining blockers

| Blocker | Rows |
|---|---:|
| Missing fresh-issue percentage | 25 |
| Missing market context | 25 |
| Missing day-1 subscription | 25 |
| Missing day-2 subscription | 25 |
| Missing close subscription | 25 |
| Publication time unverified | 14 |
| Price band missing | 13 |
| Open date missing | 11 |
| Close date missing | 11 |
| No official document retrieved | 10 |
| Document terms pending exact join | 11 |
| Provisional 11A event join | 3 |
| Quarantined identity conflict | 1 |

Counts overlap. The dominant blocker is no longer document discovery for half the pilot: it is the combination of (a) historical publication-time proof, (b) a stable identity join, and (c) missing subscription and market-context features that no prospectus can supply.

## Decision

**Pause bulk acquisition and do not scale to the 848-issue queue.** The pilot produced zero net new eligible IPOs and zero historically verified recoveries. Scaling now would multiply document retrieval without changing eligibility, because the missing fields are subscription trajectories and market context, not issue terms.

The next work should address the largest remaining blocker:

1. Obtain exchange listing notices or archival receipts that prove when each candidate document and issue window was publicly available. A prospectus downloaded in 2026 cannot verify a 2015–2024 prediction cutoff.
2. Add stable identifiers (ISIN, CIN, exchange notice number) to the audited rows and approve joins before any term is merged. SAR Televenture shows why name/price matching alone is insufficient.
3. Capture subscription trajectories and market context prospectively or from dated historical snapshots. Without them, even perfect issue-term recovery leaves core-ready rows at zero.
4. Treat the ten no-document rows as explicit failures, not as evidence that no document exists. A later SEBI/BSE archive pass or paid source may find them, but it should not be extrapolated to the 848 population.

## Review effort and limitations

One reviewer completed a single bounded session of roughly 1.5–2 hours. The time was not instrumented to the minute. Eligible IPOs per review hour: **0**. The sample is purposive and must not be extrapolated to the 848-issue queue.

This was not an exhaustive web search. It used official-hosted documents only, did not use paid archives, did not retrieve listing notices, did not independently re-review the three 11A documents, and did not obtain a second reviewer. Two new documents are issuer-hosted copies rather than exchange-hosted copies. The quarantine decision for SAR Televenture is conservative and may be revisited only with a stable identifier and an exchange notice.

## Verification

```bash
.venv/bin/python -m py_compile scripts/analyze_11b_blockers.py
.venv/bin/python scripts/analyze_11b_blockers.py
```

Expected summary: 25 sample rows, 25 existing audited rows, 0 unique new IDs, 15 documents found, 14 viable, 1 quarantined, 10 no document, 14 candidate rows, candidate cutoffs 14/14/14/14/25, candidate core-ready 0/0/0/0/0, audited unchanged. Any change to the frozen pilot, the audited hash or a private PDF hash aborts the replay.
