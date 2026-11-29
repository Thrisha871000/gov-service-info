from datetime import date, datetime, time, timedelta

from app.services.status import (
    Closure,
    DayHours,
    Interruption,
    Status,
    StatusFacts,
    evaluate_status,
)

IST_OFFSET = timedelta(hours=5, minutes=30)
WORKDAY = DayHours(opens_at=time(10, 0), closes_at=time(17, 30))
WEEK = {day: WORKDAY for day in range(6)}
WEEK[6] = DayHours(opens_at=None, closes_at=None, is_closed=True)

# In December 2026: day 1 is a Tuesday, day 6 is a Sunday.


def ist(day, hour, minute=0):
    """Build a UTC datetime (no time zone attached) from an Indian-time clock reading."""
    return datetime(2026, 12, day, hour, minute) - IST_OFFSET


def facts(now, *, closures=(), interruptions=(), last_confirmed_at=None, weekly_hours=None):
    return StatusFacts(
        now=now,
        weekly_hours=WEEK if weekly_hours is None else weekly_hours,
        closures=closures,
        interruptions=interruptions,
        last_confirmed_at=last_confirmed_at,
    )


def test_closed_on_sunday():
    assert evaluate_status(facts(ist(6, 11))) == Status.CLOSED


def test_closed_before_opening_time():
    assert evaluate_status(facts(ist(1, 9, 59))) == Status.CLOSED


def test_open_exactly_at_opening_time():
    assert evaluate_status(facts(ist(1, 10, 0))) == Status.NOT_RECENTLY_CONFIRMED


def test_closed_exactly_at_closing_time():
    assert evaluate_status(facts(ist(1, 17, 30))) == Status.CLOSED


def test_closed_on_closure_day():
    closure = Closure(starts_on=date(2026, 12, 1), ends_on=date(2026, 12, 1))
    assert evaluate_status(facts(ist(1, 11), closures=[closure])) == Status.CLOSED


def test_missing_weekday_row_counts_as_closed():
    assert evaluate_status(facts(ist(1, 11), weekly_hours={})) == Status.CLOSED


def test_closed_overrides_an_open_interruption():
    problem = Interruption(started_at=ist(5, 11))
    assert evaluate_status(facts(ist(6, 11), interruptions=[problem])) == Status.CLOSED


def test_unavailable_while_interruption_has_no_end_time():
    problem = Interruption(started_at=ist(1, 10, 30))
    assert evaluate_status(facts(ist(1, 11), interruptions=[problem])) == Status.UNAVAILABLE


def test_unavailable_before_expected_end():
    problem = Interruption(started_at=ist(1, 10, 30), expected_end_at=ist(1, 14))
    assert evaluate_status(facts(ist(1, 11), interruptions=[problem])) == Status.UNAVAILABLE


def test_outage_ended_unconfirmed_after_expected_end():
    problem = Interruption(started_at=ist(1, 10, 30), expected_end_at=ist(1, 11))
    result = evaluate_status(facts(ist(1, 12), interruptions=[problem]))
    assert result == Status.OUTAGE_ENDED_UNCONFIRMED


def test_outage_ended_unconfirmed_after_resolved():
    problem = Interruption(started_at=ist(1, 10, 30), resolved_at=ist(1, 11, 30))
    result = evaluate_status(facts(ist(1, 12), interruptions=[problem]))
    assert result == Status.OUTAGE_ENDED_UNCONFIRMED


def test_confirmation_after_outage_clears_unconfirmed():
    problem = Interruption(started_at=ist(1, 10, 30), resolved_at=ist(1, 11, 30))
    result = evaluate_status(
        facts(ist(1, 12), interruptions=[problem], last_confirmed_at=ist(1, 11, 45))
    )
    assert result == Status.CONFIRMED_OPERATING


def test_confirmation_before_outage_does_not_clear_it():
    problem = Interruption(started_at=ist(1, 10, 30), resolved_at=ist(1, 11, 30))
    result = evaluate_status(
        facts(ist(1, 12), interruptions=[problem], last_confirmed_at=ist(1, 10, 15))
    )
    assert result == Status.OUTAGE_ENDED_UNCONFIRMED


def test_confirmed_operating_when_confirmed_recently():
    result = evaluate_status(facts(ist(1, 11), last_confirmed_at=ist(1, 10, 30)))
    assert result == Status.CONFIRMED_OPERATING


def test_confirmation_exactly_three_hours_old_is_recent():
    result = evaluate_status(facts(ist(1, 13, 30), last_confirmed_at=ist(1, 10, 30)))
    assert result == Status.CONFIRMED_OPERATING


def test_confirmation_older_than_three_hours_is_not_recent():
    result = evaluate_status(facts(ist(1, 13, 31), last_confirmed_at=ist(1, 10, 30)))
    assert result == Status.NOT_RECENTLY_CONFIRMED


def test_no_confirmation_means_not_recently_confirmed():
    assert evaluate_status(facts(ist(1, 11))) == Status.NOT_RECENTLY_CONFIRMED


def test_confirmation_from_yesterday_is_not_recent():
    yesterday = ist(1, 17, 20) - timedelta(days=1)
    result = evaluate_status(facts(ist(1, 10, 10), last_confirmed_at=yesterday))
    assert result == Status.NOT_RECENTLY_CONFIRMED


def test_outage_resolved_yesterday_does_not_block_today():
    problem = Interruption(
        started_at=ist(1, 10, 30) - timedelta(days=1),
        resolved_at=ist(1, 11, 30) - timedelta(days=1),
    )
    result = evaluate_status(facts(ist(1, 11), interruptions=[problem]))
    assert result == Status.NOT_RECENTLY_CONFIRMED


def test_unresolved_outage_from_yesterday_is_still_unavailable():
    problem = Interruption(started_at=ist(1, 10, 30) - timedelta(days=1))
    result = evaluate_status(facts(ist(1, 11), interruptions=[problem]))
    assert result == Status.UNAVAILABLE
