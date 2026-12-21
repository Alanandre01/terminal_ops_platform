"""Contrôle d'un fichier contre son manifeste et contre l'accord d'interface."""

import hashlib
import json

from loader_fixtures import ALPHA_MOVES, csv_bytes

from ingestion.loader import contract
from ingestion.loader.checks import ALERT, REFUSE, check_file, header_findings
from ingestion.loader.deposit import ListedFile

MOVE = "1,LD,CMP,OSTU1234563,22G1,12000,YRD,VSL,STS-1,C1,2026-10-05 08:00:00,2026-10-05 08:02:00,"


def listed(raw: bytes, feed="moves", rows=None, name="T1_moves_20261005_v01.csv", **override) -> ListedFile:
    values = dict(name=name, feed=feed, row_count=rows if rows is not None else 0,
                  size_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                  path=f"tos=alpha/terminal=T1/date=2026-10-05/{name}")
    values.update(override)
    return ListedFile(**values)


def reasons(check):
    return [(f.level, f.reason) for f in check.findings]


def test_conforming_alpha_file_passes():
    raw = csv_bytes(ALPHA_MOVES, MOVE, MOVE)
    check = check_file("alpha", listed(raw, rows=2), raw)
    assert check.findings == () and check.rows_read == 2


def test_header_only_file_has_zero_rows():
    raw = csv_bytes(ALPHA_MOVES)
    assert check_file("alpha", listed(raw, rows=0), raw).findings == ()


def test_wrong_sha256_refuses_with_expected_and_observed():
    raw = csv_bytes(ALPHA_MOVES, MOVE)
    check = check_file("alpha", listed(raw, rows=1, sha256="0" * 64), raw)
    [finding] = check.findings
    assert finding.level == REFUSE and finding.reason == "SHA-256 différent du manifeste"
    assert finding.expected == "0" * 64 and finding.observed == hashlib.sha256(raw).hexdigest()


def test_wrong_size_and_row_count_are_refused():
    raw = csv_bytes(ALPHA_MOVES, MOVE)
    check = check_file("alpha", listed(raw, rows=3, size_bytes=1), raw)
    assert ("REFUSE", "taille différente du manifeste") in reasons(check)
    assert ("REFUSE", "nombre de lignes différent du manifeste") in reasons(check)


def test_missing_file_is_refused():
    raw = csv_bytes(ALPHA_MOVES)
    assert reasons(check_file("alpha", listed(raw), None)) == [("REFUSE", "fichier listé absent de landing/")]


def test_quoted_newline_counts_as_one_row():
    move = MOVE.replace("C1", '"C\n1"')
    raw = csv_bytes(ALPHA_MOVES, move)
    assert check_file("alpha", listed(raw, rows=1), raw).findings == ()


def test_short_line_is_refused_because_copy_into_would_not_see_it():
    raw = csv_bytes(ALPHA_MOVES, MOVE.rsplit(",", 1)[0])
    [finding] = check_file("alpha", listed(raw, rows=1), raw).findings
    assert finding.level == REFUSE and (finding.expected, finding.observed) == ("13", "12")


def test_known_added_column_alerts_and_is_loaded():
    raw = csv_bytes(ALPHA_MOVES + ",seal_number", MOVE + ",SL123")
    [finding] = check_file("alpha", listed(raw, rows=1), raw).findings
    assert finding.level == ALERT and "chargée : seal_number" in finding.reason


def test_unknown_column_in_place_of_a_known_one_is_refused():
    findings = header_findings("alpha", "moves", "f.csv", ALPHA_MOVES.split(",") + ["foo"])
    assert [(f.level, f.expected, f.observed) for f in findings] == [(REFUSE, "seal_number", "foo")]


def test_unknown_column_after_the_known_ones_alerts_and_is_ignored():
    findings = header_findings("alpha", "moves", "f.csv", ALPHA_MOVES.split(",") + ["seal_number", "foo"])
    assert findings[0].level == ALERT and "ignorée au chargement : foo" in findings[0].reason


def test_added_column_on_another_feed_alerts_and_is_ignored():
    header = list(contract.CSV_COLUMNS[("alpha", "equipment")]) + ["owner"]
    [finding] = header_findings("alpha", "equipment", "f.csv", header)
    assert finding.level == ALERT and "ignorée au chargement : owner" in finding.reason


def test_moved_or_renamed_column_is_refused():
    columns = ALPHA_MOVES.split(",")
    columns[0], columns[1] = columns[1], columns[0]
    assert header_findings("alpha", "moves", "f.csv", columns)[0].level == REFUSE
    assert header_findings("alpha", "moves", "f.csv", ["id"] + ALPHA_MOVES.split(",")[1:])[0].level == REFUSE


def test_gamma_windows_1252_accent_is_read():
    header = ";".join(contract.CSV_COLUMNS[("gamma", "downtimes")])
    raw = csv_bytes(header, "A1;CAV-01;PANNE;1;2;Défaut hydraulique", encoding="cp1252")
    assert check_file("gamma", listed(raw, feed="downtimes", rows=1, name="T4_downtimes_20261005_v01.csv"), raw).findings == ()


def test_alpha_in_windows_1252_is_refused():
    header = ",".join(contract.CSV_COLUMNS[("alpha", "downtimes")])
    raw = csv_bytes(header, "D1,STS-1,FAILURE,a,b,Défaut", encoding="cp1252")
    check = check_file("alpha", listed(raw, feed="downtimes", rows=1, name="T1_downtimes_20261005_v01.csv"), raw)
    assert ("REFUSE", "encodage différent de l'accord") in reasons(check)


def test_bom_and_crlf_are_refused():
    raw = b"\xef\xbb\xbf" + csv_bytes(ALPHA_MOVES, MOVE).replace(b"\n", b"\r\n")
    found = reasons(check_file("alpha", listed(raw, rows=1), raw))
    assert ("REFUSE", "BOM présent") in found and ("REFUSE", "fins de ligne CRLF") in found


def beta_line(**override):
    record = {"as_of": "2026-10-05T22:00:00Z", "boxes": 6012, "teu": 9711.25}
    record.update(override)
    return json.dumps(record)


def beta_listed(raw, rows):
    return listed(raw, feed="yard_check", rows=rows, name="T3_yard_check_20261005_v01.jsonl")


def test_beta_conforming_and_empty_files_pass():
    raw = (beta_line() + "\n").encode()
    assert check_file("beta", beta_listed(raw, 1), raw).findings == ()
    assert check_file("beta", beta_listed(b"", 0), b"").findings == ()


def test_beta_nested_keys_are_checked():
    record = {"container": {"number": "OSTU 123456-3", "iso": "22G1"}, "in_yard_since": "2026-09-27T14:02:00Z"}
    raw = (json.dumps(record) + "\n").encode()
    check = check_file("beta", listed(raw, feed="initial_stock", rows=1, name="T3_initial_stock_20261001_v01.jsonl"), raw)
    assert check.findings[0].level == REFUSE and "clé supprimée" in check.findings[0].reason


def test_beta_added_key_alerts():
    raw = (beta_line(reefers=12) + "\n").encode()
    [finding] = check_file("beta", beta_listed(raw, 1), raw).findings
    assert finding.level == ALERT and finding.observed == "reefers"


def test_beta_missing_key_is_refused():
    record = json.loads(beta_line())
    del record["teu"]
    raw = (json.dumps(record) + "\n").encode()
    assert check_file("beta", beta_listed(raw, 1), raw).findings[0].level == REFUSE
