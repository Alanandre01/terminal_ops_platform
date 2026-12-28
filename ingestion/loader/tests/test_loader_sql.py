"""Texte des requêtes, et tables de `ingestion/sql/` alignées sur le contrat."""

import json
import re
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from ingestion.loader import contract, sql

LOAD_ID = "8f14e45f-ceea-467f-a0f1-6c1b2f4b3a11"
LOADED_AT = datetime(2026, 12, 21, 15, 0, tzinfo=UTC)
SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def test_alpha_moves_copy_reads_fourteen_positions_and_metadata():
    text = sql.copy_file("alpha", "moves", "tos=alpha/terminal=T1/date=2026-10-05/T1_moves_20261005_v01.csv",
                         LOAD_ID, LOADED_AT)
    assert text.startswith("COPY INTO TOP_RAW.TOS_ALPHA.MOVES (MOVE_ID, ")
    assert "SEAL_NUMBER, SOURCE_FILE, SOURCE_ROW_NUMBER, LOADED_AT, LOAD_ID)" in text
    assert "$14, METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, '2026-12-21T15:00:00.000+00:00'::TIMESTAMP_TZ" in text
    assert "$15" not in text
    assert "FILES = ('tos=alpha/terminal=T1/date=2026-10-05/T1_moves_20261005_v01.csv')" in text
    assert "FORMAT_NAME = 'TOP_RAW.INGESTION.ALPHA_CSV'" in text
    assert text.endswith("ON_ERROR = ABORT_STATEMENT\nLOAD_UNCERTAIN_FILES = TRUE")


def test_gamma_and_beta_copies():
    gamma = sql.copy_file("gamma", "yard_check", "tos=gamma/terminal=T4/date=2026-10-05/T4_yard_check_20261005_v01.csv",
                          LOAD_ID, LOADED_AT)
    assert "TOP_RAW.TOS_GAMMA.YARD_CHECK (DATE_CONTROLE, NB_CONTENEURS, TEU, " in gamma
    assert "$3, METADATA$FILENAME" in gamma and "GAMMA_CSV" in gamma
    beta = sql.copy_file("beta", "moves", "tos=beta/terminal=T3/date=2026-10-05/T3_moves_20261005_v01.jsonl",
                         LOAD_ID, LOADED_AT)
    assert "TOP_RAW.TOS_BETA.MOVES (RECORD, SOURCE_FILE" in beta and "SELECT $1, METADATA$FILENAME" in beta


@pytest.mark.parametrize("path", [
    "tos=alpha/terminal=T1/date=2026-10-05/x.csv') FORCE = TRUE --",
    "../secret.csv",
    "tos=alpha/terminal=T1/date=2026-10-05/T1 moves.csv",
])
def test_unsafe_paths_never_reach_a_query(path):
    with pytest.raises(ValueError):
        sql.copy_file("alpha", "moves", path, LOAD_ID, LOADED_AT)


def test_load_id_must_be_a_uuid():
    with pytest.raises(ValueError):
        sql.count_loaded("TOP_RAW.TOS_ALPHA.MOVES", "x' OR '1'='1")


def test_count_filters_on_the_current_load_id():
    text = sql.count_loaded("TOP_RAW.TOS_ALPHA.MOVES", LOAD_ID)
    assert f"WHERE LOAD_ID = '{LOAD_ID}'" in text and "GROUP BY FILE_NAME" in text


def test_query_tag_holds_technical_identifiers_only():
    tag = json.loads(sql.query_tag(date(2026, 10, 5), LOAD_ID))
    assert tag == {"app": "terminal_ops_platform", "step": "load_raw", "run_date": "2026-10-05", "load_id": LOAD_ID}


def ddl_tables() -> dict[str, list[str]]:
    tables = {}
    for path in SQL_DIR.glob("*.sql"):
        for name, body in re.findall(r"CREATE TABLE IF NOT EXISTS (\S+) \((.*?)\n\)", path.read_text(encoding="utf-8"), re.S):
            tables[name] = [line.split()[0] for line in body.strip().splitlines()]
    return tables


def test_raw_tables_match_the_contract():
    tables = ddl_tables()
    for tos in ("alpha", "beta", "gamma"):
        for feed in contract.FEEDS:
            name = contract.table_of(tos, feed)
            assert tables[name] == list(contract.loaded_columns(tos, feed) + contract.METADATA_COLUMNS), name


def test_load_log_has_the_columns_the_loader_inserts():
    columns = ddl_tables()[sql.LOAD_LOG_TABLE]
    assert columns[: len(sql.LOAD_LOG_COLUMNS)] == list(sql.LOAD_LOG_COLUMNS)
