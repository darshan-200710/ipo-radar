import type { Dashboard } from "../lib/api";
import { ageShort, dateShort, istTime, shortName, subTotal, times } from "../lib/format";

export function Ticker({ dashboard, now }: { dashboard: Dashboard | null; now: number }) {
  const ipos = dashboard?.ipos ?? [];
  const open = ipos.filter((ipo) => ipo.status === "open");
  const main = open.filter((ipo) => ipo.market === "IN_MAIN").length;
  const sme = open.filter((ipo) => ipo.market === "IN_SME").length;

  const highest = open.reduce<{ value: number; company: string } | null>((best, ipo) => {
    const value = subTotal(ipo);
    if (value === null) return best;
    if (!best || value > best.value) return { value, company: ipo.company };
    return best;
  }, null);

  const today = ipos[0]?.timeline.today ?? null;
  const closes = open
    .map((ipo) => ipo.timeline.closes)
    .filter((value): value is string => value !== null && value !== undefined && (!today || value >= today))
    .sort();
  const nextClose = closes[0] ?? null;
  const closeCount = nextClose ? closes.filter((value) => value === nextClose).length : 0;

  const listingToday = ipos.filter((ipo) => ipo.status === "listing_today").length;
  const freshness = dashboard?.freshness;
  const observationAge = freshness?.age_seconds;
  const observationAgeLabel = observationAge === null || observationAge === undefined
    ? "Unknown"
    : observationAge < 60 ? `${Math.max(0, Math.round(observationAge))}s`
      : observationAge < 3600 ? `${Math.round(observationAge / 60)}m`
        : `${Math.round(observationAge / 3600)}h`;
  const sourceCoverage = freshness?.source_coverage;

  return (
    <section className="ticker" aria-label="Market summary" aria-describedby="ticker-coverage-note">
      <div className="tick">
        <span className="tick-label">Open now</span>
        <strong className="tick-value">{String(open.length).padStart(2, "0")}</strong>
        <span className="tick-detail">
          {main} main / {sme} SME
        </span>
      </div>

      <div className="tick">
        <span className="tick-label">Highest subscription</span>
        <strong className="tick-value">{highest ? times(highest.value) : "—"}</strong>
        <span className="tick-detail">{highest ? shortName(highest.company, 26) : "No open issue"}</span>
      </div>

      <div className="tick">
        <span className="tick-label">Next close</span>
        <strong className="tick-value">{nextClose ? (nextClose === today ? "TODAY" : dateShort(nextClose)) : "—"}</strong>
        <span className="tick-detail">
          {nextClose ? `${closeCount} issue${closeCount === 1 ? "" : "s"}` : "Nothing open"}
        </span>
      </div>

      <div className="tick" role="group" aria-label="Source observation freshness">
        <span className="tick-label">Source observation age</span>
        <strong className="tick-value">{dashboard ? observationAgeLabel : "Unknown"}</strong>
        <span className="tick-detail">
          {freshness?.newest_observation_at
            ? `Newest ${istTime(freshness.newest_observation_at)}`
            : "Newest observation time unknown"}
        </span>
      </div>

      <div className="tick" role="group" aria-label="Reported source health">
        <span className="tick-label">Sources healthy</span>
        <strong className="tick-value">
          {sourceCoverage ? `${sourceCoverage.available}/${sourceCoverage.reported}` : "Unknown"}
        </strong>
        <span className="tick-detail">Reported source health only</span>
      </div>

      <div className="tick">
        <span className="tick-label">{listingToday ? "Listing today" : "Feed age"}</span>
        <strong className="tick-value">
          {listingToday ? String(listingToday).padStart(2, "0") : dashboard ? ageShort(dashboard.fetched_at, now) : "—"}
        </strong>
        <span className="tick-detail">
          {dashboard
            ? `${istTime(dashboard.fetched_at)} · ${
                dashboard.cache?.stale || dashboard.mode === "stale_fallback"
                  ? "stale fallback"
                  : dashboard.mode === "refresh"
                    ? "just fetched"
                    : dashboard.mode === "snapshot"
                      ? "saved snapshot"
                      : "cache"
              }`
            : "No feed"}
        </span>
      </div>
      <p className="ticker-caption" id="ticker-coverage-note">
        Source health is not complete IPO or category coverage. Feed/cache age above is separate from observation age.
      </p>
    </section>
  );
}
