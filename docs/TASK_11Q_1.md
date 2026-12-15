# Task 11Q.1 — exchange calendar readiness

## Official evidence status

The latest official NSE Capital Market trading-holiday circular located during this review is NSE/CMTR/71775, dated 12 December 2025, for calendar year 2026: [official NSE circular PDF](https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf). The NSE [official holidays page](https://www.nseindia.com/resources/exchange-communication-holidays) and a targeted official-domain search did not provide a 2027 Capital Market holiday circular at this checkpoint. This is a record of what was found, not proof that NSE will not publish one later. No tentative third-party 2027 dates were copied into configuration.

**2027 status: `future_calendar_unverified`; review required before treating a weekday as an official exchange session.** The read-only health report names the official source and flags the upcoming year. Market-day context and each serialized stage window now also expose year-verification status, so a future date is not silently presented as verified. Weekends and explicitly configured holidays/special sessions still follow the calendar engine; a future weekday remains a provisional weekday assumption pending official calendar input.

## Calendar behavior and tests

The existing scheduler supports explicit holiday and special-session collections and configurable dates. Added year-boundary tests for 31 Dec 2026–4 Jan 2027, including a configured 1 Jan holiday and synthetic special Saturday session, plus serialized schedule/context assertions that 2027 remains unverified. These tests validate date handling only; they are not evidence that the synthetic dates are real exchange closures.

When the official 2027 circular is available, record its URL/date/segment and checksum, verify any special sessions and later amendment circulars, update the versioned calendar data, then rerun year-boundary and schedule tests. Until that review is complete, do not claim official 2027 coverage.
