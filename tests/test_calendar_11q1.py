from datetime import date, datetime, timezone

from ipo_radar.model import cutoffs
from ipo_radar.model.scheduler import MarketCalendar, evaluate_market_day_context, resolve_ipo_schedule
from ipo_radar.schema import LiveIPO


def test_cross_year_calendar_uses_configured_holiday_and_special_session_without_guessing_future_dates():
    holidays = frozenset({date(2027, 1, 1)})
    special = frozenset({date(2027, 1, 2)})
    calendar = MarketCalendar(holidays=holidays, special_trading_days=special)

    sessions = cutoffs.trading_days_between(
        date(2026, 12, 31), date(2027, 1, 4), holidays=holidays, special_trading_days=special,
    )
    assert sessions == (date(2026, 12, 31), date(2027, 1, 2), date(2027, 1, 4))
    assert calendar.is_holiday(date(2027, 1, 1))
    assert calendar.is_special_trading_day(date(2027, 1, 2))
    assert calendar.is_trading_day(date(2027, 1, 2))
    assert calendar.year_verification_status(2027) == "future_calendar_unverified"

    ipo = LiveIPO(
        ipo_id="synthetic-cross-year", company="Synthetic Cross-Year", market="IN_MAIN", status="upcoming",
        open_date=date(2026, 12, 31), close_date=date(2027, 1, 4), listing_date=date(2027, 1, 8),
    )
    schedule = resolve_ipo_schedule(ipo, calendar, now_utc=datetime(2026, 12, 30, tzinfo=timezone.utc))
    serialized = schedule.to_dict()
    assert serialized["windows"]["day2"]["session_date_ist"] == "2027-01-02"
    assert serialized["windows"]["day2"]["calendar_year_verification_status"] == "future_calendar_unverified"
    assert serialized["windows"]["day1"]["calendar_year_verification_status"] == "official_calendar_verified"


def test_market_day_context_marks_future_year_unverified():
    context = evaluate_market_day_context(
        datetime(2027, 1, 4, 4, 0, tzinfo=timezone.utc), MarketCalendar(),
    )
    assert context["date_ist"] == "2027-01-04"
    assert context["calendar_year_verification_status"] == "future_calendar_unverified"
    assert context["calendar_year_review_required"] is True
