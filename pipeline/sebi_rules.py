"""Has SEBI changed its rules for public issues since the website's guides were checked against them?

    python -m pipeline.sebi_rules check

SEBI's list of regulations gives the date each one was last amended. This compares the date for the ICDR
Regulations with the one in site/src/lib/rules.json. It reads that one page and changes nothing.

It can't see everything: SEBI's circulars, such as those that will set the start of one-share trading for SME
shares, are published elsewhere, and SEBI may take some days to update the list after an amendment.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

from pipeline.sebi_bulletin import Refused, _get

LIST_URL = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=1&ssid=3&smid=0"
KNOWN = Path(__file__).resolve().parent.parent / "site/src/lib/rules.json"
NAME = "(Issue of Capital and Disclosure Requirements) Regulations"


def last_amended(page: str) -> tuple[str, str] | None:
    """The date on SEBI's list for the ICDR Regulations, and the address of their page."""
    for address, text in re.findall(r'<a href="(https://www\.sebi\.gov\.in/legal/regulations/[^"]+)"[^>]*>(.*?)</a>', page, re.S):
        title = " ".join(html.unescape(text).split())
        day = re.search(r"Last amended on ([A-Z][a-z]+ \d{1,2}, \d{4})", title, re.I)
        if NAME in title and day:
            return dt.datetime.strptime(day[1], "%B %d, %Y").date().isoformat(), address
    return None


def news(found: tuple[str, str], known: dict) -> str:
    day, address = found
    if day == known["amended"]:
        return f"Rules unchanged: last amended {day}. The guides were checked on {known['checked']}."
    return f"Rules changed: amended {day}, but the guides were checked against the version of {known['amended']}. {address}"


def check() -> None:
    try:
        found = last_amended(_get(LIST_URL).decode("utf-8", "replace"))
    except Refused as error:
        sys.exit(f"SEBI refused: {error}. Stopping.")
    if not found:
        sys.exit("The ICDR Regulations and their date aren't on SEBI's list: its layout has probably changed. Stopping.")
    print(news(found, json.loads(KNOWN.read_text())))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["check"])
    parser.parse_args(argv)
    check()


if __name__ == "__main__":
    main()
