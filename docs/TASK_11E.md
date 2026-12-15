# Task 11E — Historical subscription-recovery feasibility

**Status: source review complete; no archive has been admitted.** Public source pages and published provider documentation were reviewed on 15 December 2026. No API key, paid account, bulk download, or external data upload was used. The question is whether permitted historical evidence can recover *timestamped trajectories*, not simply final subscription totals.

## Findings

### Exchange and regulatory sources

- [NSE IPO issue list](https://www.nseindia.com/market-data/all-upcoming-issues-ipo) exposes Current/Past/Upcoming issues, issue dates and NSE/consolidated bid fields. [NSE Issue Information](https://www.nseindia.com/market-data/issue-information) exposes bid and demand views. The pages describe current/as-of demand and final-demand updates; the public page inspection did not establish a downloadable historical sequence of prior snapshots for each issue. NSE notes SME application counts are available only from 3 July 2024. This is not evidence of pre-2024 application counts or a guaranteed historical trajectory archive.
- [BSE Public Issues](https://www.bseindia.com/publicissue) provides historical issue/date/price records and linked issue detail. [BSE offer documents](https://www.bseindia.com/markets/publicissues/ipodrhp) and basis-of-allotment notices can support issuer/terms checks and post-close final response. The reviewed public history did not demonstrate timestamped intraday subscription snapshots.
- [SEBI Public Issues filings](https://www.sebi.gov.in/filings/public-issues.html) offers dated filing categories and can support document-publication chronology where a specific issuer filing page/receipt is found. A filing date may prove a document was filed/public by that date; it does not itself recover subscription observations.
- NSE's published issue displays distinguish NSE bids from consolidated bids and explain accepted UPI states and final-day updates. They remain exchange-specific evidence with explicit scope, not an automatic substitute for native BSE timestamps or the app's category schema.

**Finding:** Official public sources are promising for issue metadata, offer documents, notices and some final demand/allotment evidence. We did not verify an official, downloadable, historical per-snapshot subscription archive covering the pilot's opening/day-1/day-2/close windows. Final allotment/basis reports are after-close evidence and must not be backdated to intraday cutoffs.

### Permission and terms

NSE's [terms of use](https://www.nseindia.com/static/nse-terms-of-use) prohibit systematic/automated collection without permission. Its [Data for Research program](https://www.nseindia.com/static/research/initiatives-data-for-research) limits that route to approved academic/non-commercial research, and the [data-sharing policy](https://www.nseindia.com/market-data/nse-data-policy) governs use and sharing. Publicly visible does not mean unrestricted bulk scraping, redistribution, or commercial reuse. BSE public access likewise is not a blanket redistribution licence; any retained or redistributed market data requires written rights confirmation. No material is to be acquired at scale before those terms are resolved.

## Pilot disposition

- No permitted historical subscription trajectory has been independently identified for the frozen 25-row pilot.
- Do not reconstruct intraday demand from final totals, category allocations, newspaper summaries, or listing outcomes.
- Preserve current outcomes: zero verified recovery and no eligibility gain. Prospectively recorded observations remain the best current source for stage-level causality.
- A bounded source test may proceed only after the exact record type, timestamp semantics, category mapping, exchange scope and permitted research/retention rights are confirmed.

## Source links reviewed

- [NSE issue list](https://www.nseindia.com/market-data/all-upcoming-issues-ipo), [NSE issue information](https://www.nseindia.com/market-data/issue-information)
- [BSE public issues](https://www.bseindia.com/publicissue), [BSE offer documents](https://www.bseindia.com/markets/publicissues/ipodrhp)
- [SEBI public issue filings](https://www.sebi.gov.in/filings/public-issues.html)
- [NSE Data for Research](https://www.nseindia.com/static/research/initiatives-data-for-research), [NSE data policy](https://www.nseindia.com/market-data/nse-data-policy), [NSE terms](https://www.nseindia.com/static/nse-terms-of-use)

No provider is approved by this feasibility review. Keep 11E open for prospective coverage and only verified, permitted historical records.
