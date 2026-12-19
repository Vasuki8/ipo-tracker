"""Probe used in the issue-details source test (see docs/data-test-findings.md).

Fetches every lead manager's page in AIBI's consolidated track record and
writes the rows to aibi_track_record.csv. Pass the saved index page
(https://www.aibi.org.in/trackrecord_new.aspx) and an output folder.

Usage:
  python research/issue_sources/aibi_probe.py out_dir trackrecord_new.html
"""
import csv, html, re, sys, time, urllib.parse
from pathlib import Path
import requests
UA = "ipo-tracker-research/0.1 (data feasibility test)"
out = Path(sys.argv[1]); out.mkdir(exist_ok=True)
s = requests.Session(); s.headers["User-Agent"] = UA
index = Path(sys.argv[2]).read_text(encoding="utf-8", errors="replace")
names = sorted(set(html.unescape(urllib.parse.unquote_plus(n)) for n in
                   re.findall(r'trackrecord_new_details\.aspx\?LM_Name=([^"\']+)', index)))
rows = []
for name in names:
    f = out / (re.sub(r"[^A-Za-z0-9]+", "_", name) + ".html")
    if not f.exists():
        r = s.get("https://www.aibi.org.in/trackrecord_new_details.aspx", params={"LM_Name": name}, timeout=60)
        r.raise_for_status(); f.write_text(r.text, encoding="utf-8"); time.sleep(1)
    t = f.read_text(encoding="utf-8")
    for tr in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", t):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", tr)]
        if len(cells) >= 7 and re.fullmatch(r"\d+", cells[0]):
            rows.append([name] + cells[:10])
with open(out / "aibi_track_record.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["lead_manager", "sr", "issuer", "offer_type", "issue_size_lacs", "issue_price", "listing_date",
                "open_on_listing", "d30", "d90", "d180"])
    w.writerows(rows)
print(len(names), "lead managers,", len(rows), "rows")
