# Data pipeline

Two separate pipelines:

- **SEBI's records**, which the website uses.
- **NSE and BSE files**, used for the data test and for private checks. Nothing from them is on the website or in git. The exchanges' terms ask for written consent before automated downloading, so don't run these downloaders until you have it.

See `docs/data-test-findings.md` for what was tested and what was found.

## SEBI's records

| Module | Source | What it gives |
|---|---|---|
| `sebi_bulletin.py` | The company-wise table in SEBI's monthly Bulletin (Excel) | Listed IPOs, mainboard and SME: listing date, issue price, money to the company and to selling shareholders, times subscribed, and shares for each kind of investor. Out about 3 to 8 weeks after listing. |
| `sebi_rules.py` | SEBI's list of regulations | Whether SEBI has amended its rules for public issues since the website's guides were checked. |
| `sebi_handbook.py` | Five editions of SEBI's Handbook of Statistics (PDF and Excel) | IPOs and money raised in each financial year since 1993-94. Run once: past years don't change. |
| `sebi_offers.py` | The newest prospectuses on SEBI's site (PDF) | Open and upcoming mainboard IPOs: dates, size, lead managers, registrar. No price band or lot size, which these documents leave blank. |

```bash
# Once a month. `check` says whether SEBI has published an edition the site doesn't have, or changed its rules
python -m pipeline.sebi_rules check
python -m pipeline.sebi_bulletin check
python -m pipeline.sebi_bulletin fetch
python -m pipeline.sebi_bulletin build
```

```bash
# Daily
python -m pipeline.sebi_offers fetch
python -m pipeline.sebi_offers build    # lists the open and upcoming IPOs that still need a price band
python -m pipeline.sebi_offers price ID --low 100 --high 106 --lot 141 \
    --report 'First site' https://… --report 'Second site' https://…
```

SEBI's copy of a prospectus leaves out the price band and lot size until bidding has closed. Companies announce them at least two working days before it opens, so someone, or a scheduled AI task, looks them up and records them with `price`. It refuses fewer than two sites, and figures that SEBI's rules don't allow. `fetch` later reads the final prospectus, which replaces the reports and says so if they were wrong.

`update_preview.sh` does the daily part from a clean checkout in two halves, `read` and `build`, so that price bands can be recorded in between. The second half builds the site and packages the private preview in `site/preview/`. The first needs `data/filings.json` and `data/history.json` from the current preview. The first records what every prospectus so far said, and the second holds the yearly totals, which aren't in git. SEBI's list only goes back about a month, so without the first file older open IPOs would be lost, and with it only new prospectuses are downloaded.

`build` writes to `site/sebi/`. It checks that the parts of each row agree, blanks the ones that don't, and prints every row that needs a look. It stops if a month is missing or if a month the site already has would be lost. Corrections and misspelt names go in `sebi_known_issues.json`.

Only the first page of each SEBI list is used, because the site refuses automated requests for the others. `sebi_editions.json` keeps the address of every Bulletin seen so far, so an edition can still be downloaded after it leaves the first page. To add an older year, put its Excel files in `data/raw/sebi_bulletin/` and add each one to `sebi_editions.json`.

## NSE and BSE files

| Module | Source | What it gives |
|---|---|---|
| `nse_bhavcopy.py` | `nsearchives.nseindia.com` daily price files | Every NSE-traded share, every day, back to at least 1995. On a company's first day, "previous close" = issue price. |
| `nse_pr.py` | `nsearchives.nseindia.com` daily "PR" archive | Corporate actions (splits, bonuses, with ex-dates) and index closes. Only from January 2010. |
| `bse_bhavcopy.py` | `www.bseindia.com/download/BhavCopy/Equity/` | Every BSE-traded share, every day. New listings show a previous close of 0 (no issue price). |
| `bse_notices.py` | `www.bseindia.com` notices up to 13 March 2026, one page per notice number (e.g. `20241014-51`) | Listing notices (issue price, ISIN, scrip code, lot size for SME, allotment date) and anchor allocation notices with the company's letter. Pages are saved per day, so a stopped run resumes. Stops at the first 403 or 429, and on a trading day with no notices (it tells trading days by the price files, so download those first). Dropped connections and server errors are retried, and each retry is logged. |
| `bse_notice_pdfs.py` | The same notices from 14 March 2026, when BSE moved to one PDF per notice | `fetch` saves the PDFs, one zip per day. `read` writes them in the form `bse_notices.py` uses. It puts listing details back beside their labels, which most PDFs give in the wrong order. A few listing notices are images of a page and are read with Tesseract. Issue price is checked against face value plus premium, and the ISIN, scrip code and listing date against BSE's price files. Needs `pdftotext` and `tesseract` (`apt-get install poppler-utils tesseract-ocr`). |
| `notice_coverage.py` | The above, matched to the year's IPO list | How many IPOs have a listing notice, an anchor notice and named lead managers, and whether the notices agree with the price files. Needs `pdftotext` (poppler-utils) for the letters. |
| `checks.py` | NSE's `EQUITY_L.csv` / `SME_EQUITY_L.csv` | Today's listed companies with listing dates. Used to exclude older listings that look new, and for cross-checking. |

Not used:
- `www.nseindia.com` and `api.bseindia.com`: both refuse cloud servers (Akamai "Access Denied").
- SEBI's filings list beyond its first page: refuses automated paging.
- Chittorgarh: its robots.txt blocks AI agents.

All requests are sequential, with a 0.5 s pause and an identifying user agent.

## Run

Requires Python 3.11+ and the packages in `requirements.txt`. Unit tests for the parsing rules: `python -m pytest tests`.

```bash
python -m pipeline.nse_bhavcopy fetch --start 2009-12-01 --end 2011-12-31
```

```bash
python -m pipeline.nse_pr fetch --start 2009-12-01 --end 2011-12-31
```

```bash
python -m pipeline.bse_bhavcopy fetch --start 2009-12-01 --end 2010-12-31
```

BSE notices start mid-December of the year before, because anchor allocations for early-January listings are announced then. A year takes about 4½ hours. Download them before running `listings`, which takes IPO status and issue price from them; it says so if any day is missing.

```bash
python -m pipeline.bse_notices fetch --start 2009-12-15 --end 2010-12-31
```

```bash
python -m pipeline.listings --year 2010
```

```bash
python -m pipeline.checks --year 2010
```

```bash
python -m pipeline.notice_coverage --year 2010
# --no-letters skips downloading anchor letters, e.g. while a notice download is running
```

Downloads go to `data/raw/` (not committed). Results go to `data/work/`:

- `nse_ipos_<year>.csv`: IPOs with issue price, listing-day prices, what the IPO status rests on (`ipo_basis`: a BSE notice, or NSE's price files alone), what NSE's files say by themselves (`nse_base_price`, `nse_first_trade`), returns at +30/+90/+180/+365 days, and Nifty 50 / Nifty 500 returns over the same periods. A `note_` column marks a return that uses a stale last trade or spans a price gap no split or bonus explains
- `nse_all_new_companies_<year>.csv`: every new company, with the reason it was or wasn't counted as an IPO
- `nse_ipo_corporate_actions_<year>.csv`: splits and bonuses applied, with the observed price ratio as a check
- `bse_notice_coverage_<year>.csv`: one row per IPO (NSE IPOs plus BSE-only issues) with the notices' issue price, listing date, lot size, anchor shares and price, and lead managers where the letter names them
- `bse_other_new_listings_<year>.csv`: every share that first traded on BSE in the year without an IPO listing notice, labelled by the notice that explains it (demerger, rights, relisting and so on). Rows labelled "no notice", "other" or "mentions a public issue" need a look by hand

## Returns after listing (not published)

```bash
# Returns after 1, 3, 5 and 10 years and to the last price file, plus buying later than the issue
python -m pipeline.long_returns
```

```bash
# Writes site/data/*.json (not in git). The website stopped using these when it moved to SEBI's records
python -m pipeline.export_site
```

`long_returns` prints every large price jump that no split, bonus or entry in its `EVENTS` list explains. Look each one up in NSE's announcements before publishing. `names` reads full company names from those announcements, because NSE's price files only have short ones.

## Backup

Downloaded data is not in git. `records` holds what takes days to collect (BSE's notices) plus corporate actions, company names, results and the site's data. `nse-prices`, `bse-prices` and `nse-index` hold the exchanges' daily files, which take an hour or two to download again.

```bash
python -m pipeline.backup make records ~/ipo-tracker-records.tar
```

```bash
# Put a backup into a fresh clone, one file at a time in any order. Never replaces a file that is already there.
python -m pipeline.backup restore ~/ipo-tracker-records.tar
```

Left out, so a restore can't bring them back:
- the web page around each notice (its text and links are kept)
- the notice PDFs and the anchor letters. The names of lead managers come from those letters, so rebuilding a year from a backup needs them downloaded again; the finished names are in the results
- NSE's announcement files. Company names are kept for the years so far; `names` stops with a message if it has to read a restored archive

Tested on 23 Dec 2026: 2012, 2024 and 2026 rebuilt from the four backups alone matched a rebuild from the original downloads, apart from the lead managers.
