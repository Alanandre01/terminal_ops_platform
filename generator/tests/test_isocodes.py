from isocodes import iso6346_check_digit, is_valid_container, is_valid_imo


def test_iso6346_example_from_the_standard():
    assert iso6346_check_digit("CSQU305438") == 3
    assert is_valid_container("CSQU3054383")
    assert not is_valid_container("CSQU3054384")


def test_imo_check_digit():
    assert is_valid_imo("9074729")
    assert not is_valid_imo("9074728")
