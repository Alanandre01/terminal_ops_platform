"""Rechargement explicite : ordre des instructions, ROLLBACK, trace, et dépôts qui ne se rechargent pas."""

import re
from datetime import UTC, date, datetime

import pytest
from loader_fixtures import alpha_deposit

from ingestion import load_raw
from ingestion.loader import reload as reload_module
from ingestion.loader import sql, warehouse
from ingestion.loader.journal import FAILED, LOADED, REFUSED, RELOAD_FAILED, RELOADED, LoadMismatch
from ingestion.loader.run import RunStopped, run_date
from ingestion.verify_reload import falsify

LOAD_ID = "8f14e45f-ceea-467f-a0f1-6c1b2f4b3a11"
NOW = datetime(2026, 12, 24, 18, 0, tzinfo=UTC)
DAY = date(2026, 10, 5)
STATUS_POSITION = sql.LOAD_LOG_COLUMNS.index("STATUS")
REASON_POSITION = sql.LOAD_LOG_COLUMNS.index("REASON")


class FakeConnection:
    """Enregistre les instructions dans l'ordre. Chaque fichier compte 2 lignes, comme les dépôts de test."""

    def __init__(self, fail_on: str | None = None, miscounted: str | None = None):
        self.miscounted = miscounted
        self.statements, self.fail_on, self.rowcount, self.result = [], fail_on, None, []

    def cursor(self):
        return self

    def execute(self, text, params=None):
        self.statements.append(text)
        if self.fail_on and text.startswith(self.fail_on):
            raise RuntimeError("erreur Snowflake simulée")
        if text.startswith("DELETE"):
            self.rowcount = 2
        if text.startswith("SELECT REGEXP_SUBSTR"):
            table = re.search(r"FROM \S+\.(\w+)", text)[1].lower()
            self.result = ([("T1_manifest_20261005_v01.json", 1)] if table == "manifests"
                           else [(f"T1_{table}_20261005_v01.csv", 1 if table == self.miscounted else 2)])

    def executemany(self, text, params):
        self.statements.append(("LOG", params))

    def fetchall(self):
        return self.result

    def kinds(self) -> list[str]:
        return ["LOG" if isinstance(s, tuple) else s.split()[0] for s in self.statements]

    def logged(self) -> list[tuple]:
        return [row for s in self.statements if isinstance(s, tuple) for row in s[1]]


@pytest.fixture
def plan():
    store = {}
    path = alpha_deposit("T1", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    return reload_module.prepare(path, store.get)


def sink(conn, reason="motif"):
    return load_raw.SnowflakeSink(conn, LOAD_ID, NOW, DAY, reason)


def test_reload_deletes_then_copies_with_force_in_one_transaction(plan):
    conn = FakeConnection()
    outcome = reload_module.execute(plan, "motif", sink(conn))
    # 5 fichiers et le manifeste : 6 DELETE, 6 COPY, 6 comptages, la trace, puis un seul COMMIT.
    assert conn.kinds() == ["BEGIN"] + ["DELETE"] * 6 + ["COPY"] * 6 + ["SELECT"] * 6 + ["LOG", "COMMIT"]
    copies = [s for s in conn.statements if isinstance(s, str) and s.startswith("COPY")]
    assert all(c.endswith("FORCE = TRUE") for c in copies)
    assert not any("LOAD_UNCERTAIN_FILES" in c for c in copies)
    assert outcome.status == RELOADED and {r[STATUS_POSITION] for r in conn.logged()} == {RELOADED}
    assert conn.logged()[0][REASON_POSITION] == "motif ; lignes remplacées : 2"


def test_ordinary_load_never_deletes_nor_forces(plan):
    conn = FakeConnection()
    rows = warehouse.load_deposit(conn, plan.deposit, plan.checks, LOAD_ID, NOW, DAY)
    assert "DELETE" not in conn.kinds() and not any("FORCE" in s for s in conn.statements if isinstance(s, str))
    copies = [s for s in conn.statements if isinstance(s, str) and s.startswith("COPY")]
    assert len(copies) == 6 and all(c.endswith("LOAD_UNCERTAIN_FILES = TRUE") for c in copies)
    assert {r.status for r in rows} == {LOADED}


def test_mismatch_rolls_back_then_logs_every_file_as_reload_failed(plan):
    conn = FakeConnection()
    with pytest.raises(RunStopped) as stop:
        reload_module.execute(falsify(plan), "motif", sink(conn))
    assert isinstance(stop.value.cause, LoadMismatch)
    # La trace vient après le ROLLBACK : écrite avant, elle disparaîtrait avec lui.
    assert conn.kinds()[-2:] == ["ROLLBACK", "LOG"] and "COMMIT" not in conn.kinds()
    assert [r[STATUS_POSITION] for r in conn.logged()] == [RELOAD_FAILED] * 5


def test_one_miscounted_file_marks_the_whole_ordinary_deposit_as_failed():
    """Un dépôt de cinq fichiers, un seul écart de comptage : cinq FAILED, aucun LOADED, donc retenté."""
    store = {}
    path = alpha_deposit("T1", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    conn = FakeConnection(miscounted="moves")
    processed = set()
    ordinary = load_raw.SnowflakeSink(conn, LOAD_ID, NOW, DAY)
    with pytest.raises(RunStopped):
        run_date(DAY, sorted(store), processed, store.get, ordinary)
    assert conn.kinds()[-2:] == ["ROLLBACK", "LOG"] and "COMMIT" not in conn.kinds()
    assert [r[STATUS_POSITION] for r in conn.logged()] == [FAILED] * 5
    assert path not in processed
    reasons = {r[sql.LOAD_LOG_COLUMNS.index("FEED")]: r[REASON_POSITION] for r in conn.logged()}
    assert reasons["moves"] == "lignes chargées dans Snowflake différentes du manifeste"
    assert reasons["equipment"] == "dépôt annulé à cause d'un autre fichier"


@pytest.mark.parametrize("statement", ["DELETE", "COPY"])
def test_snowflake_error_rolls_back_then_logs(plan, statement):
    conn = FakeConnection(fail_on=statement)
    with pytest.raises(RunStopped):
        reload_module.execute(plan, "motif", sink(conn))
    assert conn.kinds()[-2:] == ["ROLLBACK", "LOG"] and "COMMIT" not in conn.kinds()
    assert {r[STATUS_POSITION] for r in conn.logged()} == {RELOAD_FAILED}


def test_delete_targets_one_exact_file():
    path = "tos=gamma/terminal=T4/date=2026-10-16/T4_moves_20261016_v01.csv"
    assert sql.delete_file("TOP_RAW.TOS_GAMMA.MOVES", path) == (
        f"DELETE FROM TOP_RAW.TOS_GAMMA.MOVES WHERE SOURCE_FILE = 'landing/{path}'")
    with pytest.raises(ValueError):
        sql.delete_file("TOP_RAW.TOS_GAMMA.MOVES", "tos=gamma/%")


def test_file_that_no_longer_matches_its_manifest_stops_before_any_delete():
    store = {}
    path = alpha_deposit("T1", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    moves = next(p for p in store if "_moves_" in p)
    store[moves] += b"x"
    with pytest.raises(reload_module.ReloadDenied, match="rien n'est supprimé"):
        reload_module.prepare(path, store.get)


D1, D2, D3 = date(2026, 10, 5), date(2026, 10, 6), date(2026, 10, 9)


@pytest.mark.parametrize("history, expected", [
    ([(LOADED, D1, D1)], D1),
    ([(LOADED, D1, D1), (RELOADED, D1, D1), (RELOAD_FAILED, D1, D1)], D1),
    ([(FAILED, D1, D2)], D2),  # jamais chargé : dernier run en échec
    ([(FAILED, D1, D1), (LOADED, D2, D2)], D2),
    ([(FAILED, D1, D1), (RELOAD_FAILED, D1, D1)], D1),
])
def test_reload_keeps_the_original_run_date(history, expected):
    assert reload_module.original_run_date(history) == expected


@pytest.mark.parametrize("history, message", [([(REFUSED, D3, D3)], "nouvelle version"), ([], "jamais traité")])
def test_refused_or_unknown_deposit_is_denied(history, message):
    with pytest.raises(reload_module.ReloadDenied, match=message):
        reload_module.original_run_date(history)


def test_reloaded_counts_as_processed_and_reload_failed_does_not():
    text = sql.processed_manifests()
    assert "'LOADED', 'RELOADED', 'REFUSED'" in text and "RELOAD_FAILED" not in text


def test_reason_is_required():
    with pytest.raises(SystemExit):
        load_raw.parse_args(["--reload", "x"])
    with pytest.raises(SystemExit):
        load_raw.parse_args(["--run-date", "2026-10-05", "--reason", "x"])
    with pytest.raises(reload_module.ReloadDenied):
        reload_module.clean_reason("  \n ")
