from app.services.status_service import utc_now


def test_clock_works_in_whole_seconds():
    for _ in range(20):
        assert utc_now().microsecond == 0


def test_clock_has_no_time_zone_attached():
    assert utc_now().tzinfo is None
