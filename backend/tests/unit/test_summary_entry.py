from app.stats.summary_entry import parse_summary_columns


def test_sd_mode() -> None:
    rows = [["10"], ["2"], ["5"]]
    columns = parse_summary_columns(rows, [0], titles=["A"], sd_kind="sd")
    assert columns[0].mean == 10.0
    assert columns[0].sd == 2.0
    assert columns[0].sem == 2.0 / 5**0.5
    assert columns[0].n == 5
    assert columns[0].notes == []


def test_sem_mode() -> None:
    rows = [["10"], ["2"], ["4"]]
    columns = parse_summary_columns(rows, [0], titles=["A"], sd_kind="sem")
    assert columns[0].sd == 4.0
    assert columns[0].sem == 2.0


def test_missing_and_invalid() -> None:
    rows = [["", "10"], ["x", "2"], ["0", "3"]]
    columns = parse_summary_columns(rows, [0, 1])
    assert columns[0].notes
    assert columns[1].n == 3
