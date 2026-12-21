"""Fichiers de test de `verify_copy` : les cas visés sont bien écrits octet pour octet."""

from ingestion.verify_copy import write_files


def test_case_files_hold_the_intended_fields(tmp_path):
    alpha, gamma, rollback = write_files(tmp_path)
    lines = alpha.read_bytes().decode("utf-8").split("\n")
    assert lines[0] == "case,value,extra,last"
    assert "empty_unquoted,,x,y" in lines and 'empty_quoted,"",x,y' in lines
    assert "null_text,NULL,x,y" in lines and "backslash_n,\\N,x,y" in lines and "backslash_text,a\\b,x,y" in lines
    assert lines[-2] == "short_row,v,x" and lines[-1] == ""
    raw = gamma.read_bytes()
    assert "accent;Défaut électrique;x;y".encode("cp1252") in raw and b"\r\n" not in raw
    assert rollback.read_bytes() == b"a,b\n1,2\n3,4\n5,6\n"
