from pipeline.names import parse_line


def test_name_and_symbol():
    line = "Gruh Finance Limited    GRUH       : Disclosure under SEBI Takeover Regulations Citibank N. A."
    assert parse_line(line) == ("GRUH", "Gruh Finance Limited")


def test_single_space_since_october_2025():
    line = "R. S. Software (India) Limited RSSOFTWARE : Board Meeting Intimation R. S. SOFTWARE (INDIA) LIMITED"
    assert parse_line(line) == ("RSSOFTWARE", "R. S. Software (India) Limited")


def test_other_lines_are_skipped():
    assert parse_line("COMPANY NAME    SYMBOL    : ANNOUNCEMENTS") is None
    assert parse_line("On basis of above the Company was required to clarify the following:") is None
    assert parse_line(" -1. The company has not submitted the Statement") is None
