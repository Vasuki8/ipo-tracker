# IPO records from SEBI's Bulletin

Source: Securities and Exchange Board of India (SEBI), [SEBI Bulletin](https://www.sebi.gov.in/reports-and-statistics/publications/dec-2026/sebi-bulletin-december-2026_106440.html) (this link is to the newest edition used), table "Company-Wise Capital Raised through Public and Rights Issues (Equity)". Each edition says SEBI "has no objection to the material published herein being reproduced, provided an acknowledgement of the same is made". If you reuse these files, credit SEBI.

- `ipos.json`: one record per IPO. `source` is the edition it came from. Money is in ₹ crore.
- `meta.json`: the months covered and the edition for each.
- `offers.json` (not in git): open and upcoming IPOs, from the prospectuses on SEBI's site.
- `history.json` (not in git): IPOs in each financial year since 1993-94, from SEBI's Handbook of Statistics.

These files are written by `pipeline/sebi_bulletin.py`, `pipeline/sebi_offers.py` and `pipeline/sebi_handbook.py`. Don't edit them by hand: corrections go in `pipeline/sebi_known_issues.json`. Figures that contradict the rest of their row are left out, and shares for anchor investors are added back where an edition leaves them out (`anchorsAdded`). SEBI has not reviewed or endorsed any of this.
