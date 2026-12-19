"""Probe used in the issue-details source test (see docs/data-test-findings.md).

Lists one day's BSE notices. Notices are numbered YYYYMMDD-1, -2, ... and
the page for a number past the last one comes back empty, so the scan stops
after five empty numbers in a row. Saves each notice page for inspection.

Usage:
  python research/issue_sources/bse_notices_probe.py 20241014 out_dir
"""
import html
import re
import sys
import time
from pathlib import Path

import requests

UA = "ipo-tracker-research/0.1 (data feasibility test)"
URL = "https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page={day}-{n}"
FIELDS = re.compile(r"Notice No\.\s*(\S+)\s*Notice Date\s*(.*?)\s*Category\s*(.*?)\s*Segment\s*(.*?)"
                    r"\s*Subject\s*(.*?)\s*Content(.*)")


def notice_fields(page: str) -> tuple[str, ...] | None:
    """(number, date, category, segment, subject, content) or None for an empty page."""
    body = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", page)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).replace("\xa0", " ")
    m = FIELDS.search(text)
    return m.groups() if m else None


def main(day: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = UA
    misses = 0
    for n in range(1, 200):
        r = session.get(URL.format(day=day, n=n), timeout=60)
        fields = notice_fields(r.text) if r.status_code == 200 else None
        if fields is None:
            misses += 1
            if misses >= 5:
                break
        else:
            misses = 0
            print(n, "|", fields[2], "|", fields[4][:120], flush=True)
            (out / f"{day}-{n}.html").write_text(r.text, encoding="utf-8")
        time.sleep(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
