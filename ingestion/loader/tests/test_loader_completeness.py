"""Complétude : ce qui est attendu, ce qui compte comme présent, et les paliers de l'accord."""

from datetime import date, timedelta

import pytest

from ingestion import check_completeness
from ingestion.loader import contract
from ingestion.loader.completeness import ALERT, ESCALATION, EXPIRED, RunNotFound, gaps
from ingestion.loader.journal import FAILED, LOADED, REFUSED, RELOAD_FAILED, RELOADED

FIRST = contract.INITIAL_STOCK_DATE


def day(number: int) -> date:
    return date(2026, 10, number)


def history(last: date, skip=()):
    """Tout est chargé par le run de sa propre journée, sauf les (terminal, journée) de `skip`."""
    rows = []
    for offset in range((last - FIRST).days + 1):
        current = FIRST + timedelta(days=offset)
        for terminal in contract.TOS_OF_TERMINAL:
            if (terminal, current) not in skip:
                rows += [(terminal, current, feed, LOADED, current) for feed in contract.expected_feeds(current)]
    return rows


def deposit(terminal, business_date, status, run, feeds=contract.DAILY_FEEDS):
    return [(terminal, business_date, feed, status, run) for feed in feeds]


def test_late_day_is_reported_until_the_run_that_loads_it():
    rows = history(day(20), skip={("T3", day(14))}) + deposit("T3", day(14), LOADED, day(19))
    for run in range(14, 19):
        [gap] = gaps(rows, day(run))
        assert (gap.terminal, gap.business_date, gap.missing) == ("T3", day(14), contract.DAILY_FEEDS)
        assert gap.level == (ALERT if run == 14 else ESCALATION) and gap.cause == "aucun dépôt reçu"
    assert gaps(rows, day(13)) == [] and gaps(rows, day(19)) == []


def test_day_after_the_run_is_not_expected_yet():
    rows = history(day(20), skip={("T3", day(14))})
    assert gaps(rows, day(13)) == []


def test_run_without_trace_is_not_called_incomplete():
    with pytest.raises(RunNotFound):
        gaps(history(day(5)), day(6))
    with pytest.raises(RunNotFound):
        gaps([], FIRST)


def test_level_changes_only_once_the_seventh_day_is_over():
    rows = history(day(20), skip={("T1", day(5))})
    # Run du 11 : le 12 à 4 h, J+7 n'est pas fini. Run du 12 : le 13 à 4 h, le délai est passé.
    assert gaps(rows, day(11))[0].level == ESCALATION
    assert gaps(rows, day(12))[0].level == EXPIRED


def test_partial_version_after_a_refusal_leaves_the_other_feeds_missing():
    rows = history(day(6), skip={("T4", day(6))})
    rows += deposit("T4", day(6), REFUSED, day(6)) + deposit("T4", day(6), LOADED, day(6), feeds=("moves",))
    [gap] = gaps(rows, day(6))
    assert gap.missing == ("vessel_calls", "equipment", "downtimes", "yard_check")
    assert gap.cause == "dépôt refusé, nouvelle version attendue"


def test_statuses_that_count_as_present():
    base = history(day(6), skip={("T4", day(6))})
    assert gaps(base + deposit("T4", day(6), RELOADED, day(6)), day(6)) == []
    loaded = deposit("T4", day(6), LOADED, day(6)) + deposit("T4", day(6), RELOAD_FAILED, day(6))
    assert gaps(base + loaded, day(6)) == []
    [gap] = gaps(base + deposit("T4", day(6), FAILED, day(6)), day(6))
    assert gap.cause == "échec technique du chargement"


def test_unreadable_manifest_has_no_feed_but_explains_the_gap():
    rows = history(day(6), skip={("T1", day(6))}) + [("T1", day(6), None, REFUSED, day(6))]
    [gap] = gaps(rows, day(6))
    assert gap.missing == contract.DAILY_FEEDS and gap.cause.startswith("dépôt refusé")


def test_initial_stock_is_expected_on_the_first_day_only():
    rows = [r for r in history(day(2)) if not (r[0] == "T2" and r[2] == contract.INITIAL_STOCK)]
    [gap] = gaps(rows, day(2))
    assert (gap.terminal, gap.business_date, gap.missing) == ("T2", FIRST, (contract.INITIAL_STOCK,))


@pytest.mark.parametrize("run, code, text", [
    ("2026-10-13", 0, "complet"), ("2026-10-14", 3, "T3 2026-10-14"), ("2026-10-21", 2, "Contrôle impossible"),
])
def test_exit_codes(monkeypatch, capsys, run, code, text):
    class Connection:
        def close(self):
            pass

    rows = history(day(20), skip={("T3", day(14))})
    monkeypatch.setattr(check_completeness.settings_module, "load", lambda: None)
    monkeypatch.setattr(check_completeness.warehouse, "connect", lambda *_: Connection())
    monkeypatch.setattr(check_completeness.warehouse, "feed_history", lambda _: rows)
    assert check_completeness.main(["--run-date", run]) == code
    output = capsys.readouterr()
    assert text in output.out + output.err
