import json

import pytest

from pipeline import sebi_rules as r

URL = "https://www.sebi.gov.in/legal/regulations/mar-2026/icdr_100581.html"
OTHER = ('<tr><td>2026</td><td><a href="https://www.sebi.gov.in/legal/regulations/oct-2026/mf_1.html" target="_blank">Securities and '
         'Exchange Board of India (Mutual Funds) Regulations, 2026 [Last amended on October 10, 2026]</a></td></tr>')
ICDR = (f'<tr><td>2018</td><td><a href="{URL}" target="_blank">Securities and Exchange Board of India (Issue of Capital and '
        'Disclosure Requirements) Regulations 2018 [[Last amended on March 21, 2026]</a></td></tr>')


def test_finds_the_right_regulations_and_their_date():
    assert r.last_amended(OTHER + ICDR) == ("2026-03-21", URL)
    assert r.last_amended(OTHER) is None
    assert r.last_amended(ICDR.replace("[[Last amended on March 21, 2026]", "")) is None


def test_says_whether_the_rules_changed():
    known = {"checked": "2026-12-24", "amended": "2026-03-21"}
    assert r.news(("2026-03-21", URL), known).startswith("Rules unchanged:")
    changed = r.news(("2027-01-15", URL), known)
    assert changed.startswith("Rules changed: amended 2027-01-15") and URL in changed


def test_stops_when_sebi_refuses_or_the_page_looks_different(monkeypatch, capsys):
    def refuse(url):
        raise r.Refused("403 for " + url)
    monkeypatch.setattr(r, "_get", refuse)
    with pytest.raises(SystemExit, match="SEBI refused"):
        r.check()
    monkeypatch.setattr(r, "_get", lambda url: OTHER.encode())
    with pytest.raises(SystemExit, match="layout"):
        r.check()
    assert capsys.readouterr().out == ""


def test_the_guides_date_and_address_agree():
    known = json.loads(r.KNOWN.read_text())
    assert known["amended"] <= known["checked"]
    assert known["url"].startswith("https://www.sebi.gov.in/legal/regulations/")
