from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum


class Status(StrEnum):
    CLOSED = "closed"
    UNAVAILABLE = "unavailable"
    OUTAGE_ENDED_UNCONFIRMED = "outage_ended_unconfirmed"
    CONFIRMED_OPERATING = "confirmed_operating"
    NOT_RECENTLY_CONFIRMED = "not_recently_confirmed"


@dataclass(frozen=True)
class DayHours:
    opens_at: time | None
    closes_at: time | None
    is_closed: bool = False


@dataclass(frozen=True)
class Closure:
    starts_on: date
    ends_on: date


@dataclass(frozen=True)
class Interruption:
    started_at: datetime
    expected_end_at: datetime | None = None
    resolved_at: datetime | None = None


@dataclass(frozen=True)
class StatusFacts:
    now: datetime
    weekly_hours: Mapping[int, DayHours]
    closures: Sequence[Closure]
    interruptions: Sequence[Interruption]
    last_confirmed_at: datetime | None
    freshness_hours: int = 3


IST_OFFSET = timedelta(hours=5, minutes=30)


def _to_ist(moment: datetime) -> datetime:
    return moment + IST_OFFSET


def _is_open(facts: StatusFacts) -> bool:
    local = _to_ist(facts.now)
    for closure in facts.closures:
        if closure.starts_on <= local.date() <= closure.ends_on:
            return False
    hours = facts.weekly_hours.get(local.weekday())
    if hours is None or hours.is_closed or hours.opens_at is None or hours.closes_at is None:
        return False
    return hours.opens_at <= local.time() < hours.closes_at


def _ended_at(interruption: Interruption, now: datetime) -> datetime | None:
    """When the problem ended, or None if it is still going."""
    if interruption.resolved_at is not None and interruption.resolved_at <= now:
        return interruption.resolved_at
    if interruption.expected_end_at is not None and interruption.expected_end_at <= now:
        return interruption.expected_end_at
    return None


def _is_fresh(facts: StatusFacts) -> bool:
    confirmed = facts.last_confirmed_at
    if confirmed is None:
        return False
    if _to_ist(confirmed).date() != _to_ist(facts.now).date():
        return False
    age = facts.now - confirmed
    return timedelta(0) <= age <= timedelta(hours=facts.freshness_hours)


def evaluate_status(facts: StatusFacts) -> Status:
    if not _is_open(facts):
        return Status.CLOSED

    end_times = []
    for interruption in facts.interruptions:
        if interruption.started_at > facts.now:
            continue
        ended = _ended_at(interruption, facts.now)
        if ended is None:
            return Status.UNAVAILABLE
        if _to_ist(ended).date() == _to_ist(facts.now).date():
            end_times.append(ended)

    if end_times:
        confirmed = facts.last_confirmed_at
        if confirmed is None or confirmed < max(end_times):
            return Status.OUTAGE_ENDED_UNCONFIRMED

    if _is_fresh(facts):
        return Status.CONFIRMED_OPERATING
    return Status.NOT_RECENTLY_CONFIRMED
