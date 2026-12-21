"""Heure simulée du run et délai de dépôt, autour du passage à l'heure d'hiver du 25 octobre 2026."""

from datetime import UTC, date, datetime

import pytest

from ingestion.loader import schedule


@pytest.mark.parametrize(
    ("business_date", "expected_utc"),
    [
        # Run du 24 octobre à 4 h, heure d'été (UTC+2).
        (date(2026, 10, 23), datetime(2026, 10, 24, 2, 0, tzinfo=UTC)),
        # Run du 25 octobre à 4 h : le passage à l'heure d'hiver a eu lieu à 3 h, on est en UTC+1.
        (date(2026, 10, 24), datetime(2026, 10, 25, 3, 0, tzinfo=UTC)),
        # Run du 26 octobre à 4 h, heure d'hiver (UTC+1).
        (date(2026, 10, 25), datetime(2026, 10, 26, 3, 0, tzinfo=UTC)),
        (date(2026, 10, 26), datetime(2026, 10, 27, 3, 0, tzinfo=UTC)),
    ],
)
def test_run_cutoff_follows_paris_time(business_date, expected_utc):
    assert schedule.run_cutoff_utc(business_date) == expected_utc


def test_deposit_at_cutoff_is_visible_one_second_later_is_not():
    cutoff = schedule.run_cutoff_utc(date(2026, 10, 5))
    assert schedule.is_visible(cutoff, date(2026, 10, 5))
    assert not schedule.is_visible(cutoff.replace(second=1), date(2026, 10, 5))


def test_late_deposit_listed_in_spec_is_seen_by_the_next_run():
    # SPEC section 7 : journée du 6 octobre de T2, déposée le 7 octobre à 5 h 10 (heure de Paris).
    deposited = datetime(2026, 10, 7, 3, 10, tzinfo=UTC)
    assert not schedule.is_visible(deposited, date(2026, 10, 6))
    assert schedule.is_visible(deposited, date(2026, 10, 7))


def test_delivery_window_is_seven_calendar_days_in_paris_time():
    business = date(2026, 10, 14)
    # 21 octobre à 23 h 30, heure de Paris : encore J+7.
    assert schedule.within_delivery_window(business, datetime(2026, 10, 21, 21, 30, tzinfo=UTC))
    # 22 octobre à 0 h 30, heure de Paris (21 octobre 22 h 30 UTC) : J+8, hors délai.
    assert not schedule.within_delivery_window(business, datetime(2026, 10, 21, 22, 30, tzinfo=UTC))


def test_delivery_window_across_the_winter_time_change():
    business = date(2026, 10, 18)
    # 25 octobre à 23 h 30, heure d'hiver : 22 h 30 UTC, encore J+7.
    assert schedule.within_delivery_window(business, datetime(2026, 10, 25, 22, 30, tzinfo=UTC))
    # 26 octobre à 0 h 30, heure d'hiver : 23 h 30 UTC le 25, déjà J+8.
    assert not schedule.within_delivery_window(business, datetime(2026, 10, 25, 23, 30, tzinfo=UTC))


def test_parse_utc_refuses_a_naive_time():
    assert schedule.parse_utc("2026-10-06T00:42:10Z") == datetime(2026, 10, 6, 0, 42, 10, tzinfo=UTC)
    with pytest.raises(ValueError):
        schedule.parse_utc("2026-10-06T00:42:10")
