# Data test: can we build IPO history from open exchange files?

Run in December 2026, first on the IPO classes of 2010 and 2024, then on every year from 2010 to 2026 (2026 up to 21 December).

## Short answer
**Yes for prices and returns. Partly for issue details.**

The exchanges' daily price files (bhavcopy) give a complete, checkable list of NSE IPOs, each with its issue price, listing-day prices, and returns adjusted for splits and bonuses. Companies that later delisted are included. The mainboard lists match published counts once opening and listing dates are allowed for, except 2010, where published counts disagree with each other (59 to 63; ours is 67 by listing date). SME counts are within 4 of published ones. An independent rebuild from the raw notices found no missing or false IPO (see "Independent check").

These files don't include issue size, lot size, subscription, anchor investors, lead managers or financials. A second test (see "Issue details: free sources tested") found free sources that allow access for most of these: BSE's notices for anchors and BSE-only issue prices; lead managers' SEBI-format track records for issue size, subscription and post-IPO financials. Full scans of BSE's notices for 2010–2026 (see "Year by year") found a listing notice for every IPO BSE listed. Issue prices and listing dates match the price files for all but three, where the notice is right. Anchor notices exist for 89 of 90 mainboard IPOs in 2024 and 26 of 67 IPOs in 2010. Lead manager names, lot size history and subscription by investor category are still open, as are issue details for SME IPOs listed only on NSE.

## Year by year

IPOs by listing date. Follow-on offers, REITs, InvITs and depository receipts (Standard Chartered, 2010) are not counted.

| Year | Mainboard | of which on BSE only | SME on NSE | SME on BSE | Total |
|---|---|---|---|---|---|
| 2010 | 67 | 5 | – | – | 67 |
| 2011 | 39 | 6 | – | – | 39 |
| 2012 | 11 | 1 | 2 | 11 | 24 |
| 2013 | 3 | 0 | 2 | 32 | 37 |
| 2014 | 5 | 0 | 2 | 39 | 46 |
| 2015 | 20 | 0 | 5 | 37 | 62 |
| 2016 | 27 | 0 | 22 | 43 | 92 |
| 2017 | 36 | 0 | 78 | 54 | 168 |
| 2018 | 24 | 0 | 81 | 64 | 169 |
| 2019 | 16 | 0 | 14 | 35 | 65 |
| 2020 | 14 | 0 | 8 | 22 | 44 |
| 2021 | 64 | 0 | 22 | 33 | 119 |
| 2022 | 38 | 0 | 55 | 53 | 146 |
| 2023 | 59 | 1 | 118 | 61 | 238 |
| 2024 | 90 | 0 | 178 | 67 | 335 |
| 2025 | 104 | 1 | 117 | 151 | 372 |
| 2026, to 21 Dec | 128 | 1 | 75 | 133 | 336 |
| **Total** | **745** | **15** | **779** | **835** | **2,359** |

Mainboard IPOs on NSE, issue price to one year after listing (price only, no dividends; benchmark is the Nifty 500 price index):

| Year | IPOs | Median listing-day gain | Median return after 1 year | Below issue price after 1 year | Beat the Nifty 500 |
|---|---|---|---|---|---|
| 2010 | 62 | +9.2% | −37.0% | 69% | 34% |
| 2011 | 33 | +0.5% | −20.2% | 73% | 27% |
| 2012–2014 | 18 | too few in each year | | | |
| 2015 | 20 | +2.8% | +11.0% | 45% | 55% |
| 2016 | 27 | +14.9% | +55.9% | 15% | 63% |
| 2017 | 36 | +7.7% | +6.1% | 39% | 50% |
| 2018 | 24 | 0.0% | −2.5% | 50% | 46% |
| 2019 | 16 | +6.6% | +29.4% | 31% | 69% |
| 2020 | 14 | +19.9% | +135.3% | 0% | 86% |
| 2021 | 64 | +19.1% | +10.3% | 42% | 53% |
| 2022 | 38 | +5.2% | +34.9% | 21% | 68% |
| 2023 | 58 | +21.1% | +50.0% | 22% | 60% |
| 2024 | 90 | +21.0% | +15.4% | 42% | 57% |
| 2025 | 103 (101 listed for a year) | +5.0% | −5.9% | 52% | 48% |
| 2026, to 21 Dec | 127 | +7.6% | none listed for a year yet | | |

The year an IPO listed matters more than anything else here: 2010–2011 lists fell with the market and 2020 rose with it. Returns are calculated for IPOs on NSE only. The 15 mainboard and 835 SME IPOs that listed on BSE only have issue price and listing-day prices but no returns yet.

### What decides that a listing is an IPO
Where BSE published an IPO listing notice, the notice decides, and gives the issue price. The price files alone got these wrong:
- **Dropped real IPOs:** Vaswani (2011), Speciality Restaurants and Tara Jewels (2012), Ortel (2015), CL Educate and PSP Projects (2017), Xelpmoc and MSTC (2019), CAMS (2020) and Nureca (2021). Most are small issues that trade in the trade-for-trade segment for their first 10 days, so first-day volume is low.
- **Dropped a returning company:** Hexaware (2025), which had traded on NSE until it delisted in 2020 and came back through an IPO.
- **Counted demergers:** Lasa Supergenerics (2017), Kamdhenu Ventures (2023), and ITC Hotels and OneSource (2025).
- **Wrong issue price:** AU Small Finance Bank (2017), where NSE's first "previous close" was the pre-open price (525) and the issue price was 358; CAMS, which began trading on NSE one session after BSE (NSE's figure 1,401.6, issue price 1,230); and Vaswani, which gave IPO allottees a 1-for-4 bonus before trading began (44.3, issue price 49).

SME IPOs listed on NSE only have no notice. They are taken as every company's first-ever appearance on NSE's SME board. An earlier version made 20 false entries for 2017–2023: companies listed years before that trade rarely and looked new.

### Independent check
Five separate checks, each working without the others' results, covered 2010–2020 and 2024. Every problem they reported was then tested again by someone trying to disprove it. (All of these were AI agents, not people.)
- **IPO list:** a rebuild from the text of about 105,000 notices, without our parser, found the same 754 IPOs listed on BSE, with the same date, ISIN, scrip code and price. No IPO was missing and none was false.
- **Fields:** 72 listing notices and 36 anchor notices read in full: nothing wrong, 12 values missing. A scan of all the others found two wrong share counts and two allotment years BSE had mistyped. The wrong values are fixed.
- **Returns:** recalculated separately for all 732 IPOs. The formula was right; the inputs had gaps. 18 weekend trading sessions (Diwali, Budget days, system drills) had not been downloaded, two bonus issues were missed (Inventure 2012, Sahaj Solar 2025), and NSE's archive for 2 January 2018 holds 2 January 2019's files. Fixing these moved 17 stock returns, two of them a lot: Sahaj Solar's from +43% to +185% and Inventure's from −83% to −31%.
- **Outside facts:** 241 of 243 mainboard IPOs recalled from general knowledge matched on price and date; in the other two cases our data was right or the difference was a definition. Running totals published by BSE and NSE (for example, NSE Emerge's 200th listing in August 2019) match our lists at all 20 points checked.

**2021–2023** were not part of those five checks. They were checked afterwards, by the same author as the pipeline, so this is weaker evidence:
- **IPO list:** a search of the raw notice text by ISIN, without our parser, found all 308 IPOs that BSE listed in those years, each with the same issue price. Every other public-issue listing it found was a follow-on offer, trust, warrant, debt or commercial paper.
- **2023 mainboard:** our 59 issue prices match a list of 59 recalled from general knowledge. The published count is 57 (Prime Database). Radiant Cash and Sah Polymers opened in December 2022 and listed in January 2023, which accounts for the difference if Prime counts by issue date, as it does for 2010.
- **2023 SME:** we have 179; published counts are 181 and 182. Not reconciled one by one. NSE's own running total (397 SME companies in early December 2023) matches ours.
- **Returns, all years:** a search of all 1,087 IPOs on NSE for overnight falls of more than 21%, or ISIN changes, with no split or bonus behind them found two that mattered, both from 2023 and both missing from NSE's corporate-action files. Motisons' 10-for-1 split moves its 1-year return from −51% to +385%; Infinium Pharmachem's 1-for-1 bonus moves its from +68% to +236%.

**2025 and 2026** were checked the same way, by the same author:
- **Notices against price files:** all 230 mainboard IPOs on NSE (103 and 127) have a BSE IPO notice with the same issue price and listing date. All 286 BSE-only IPOs first traded on the date in their notice. All 387 anchor prices equal the issue price except DSM Fresh Foods', whose anchors paid ₹101 against ₹100.
- **2025 counts:** NSE's own report has 103 mainboard and 117 SME IPOs, the same as ours. NSE put its 700th SME listing on 24 December 2025; so does our list. A NISM article gives 268 SME IPOs across both exchanges, also ours (117 + 151), but it was seen only in search results and marks 2025 with an asterisk whose note I couldn't read.
- **2026 counts:** published mainboard figures run from 122 to 126, for slightly different periods, against our 128 to 21 December. Not reconciled.
- **One SME IPO confirmed by hand:** Arunaya Organics (2025) fell 46% on its first day, which our rules flag as a possible demerger. Business Standard reported it as an IPO at ₹58 on the day.
- **Returns:** the same search for missed splits, over all 422 IPOs on NSE up to 21 December 2026, found one fall with no recorded split or bonus: Manas Polymers' rights issue (August 2026), now adjusted for. Its 1-year return moves from −72% to −56%.
- **Scanned notices:** from 14 March 2026 some of BSE's listing notices are images read with text recognition. The issue price must equal face value plus premium, and the ISIN, scrip code and date are checked against BSE's price files. Two ISINs could not be read and came from the price file.

**Not verified by any second source:** the issue prices of SME IPOs listed on NSE only, beyond the few recognised from general knowledge (29 SME IPOs were compared, on either exchange). They come from NSE's first-day "previous close", which was right for 725 of the 728 mainboard IPOs that have a notice to compare with.

## Long-term returns (2010–2026 listings, to 21 December 2026)

What the website uses. Returns are from the issue price, count splits and bonuses, leave out dividends, and are compared with the Nifty 500 price index over the same days. Computed by `pipeline/long_returns.py`; its 1-year returns match the ones checked earlier for all 1,087 IPOs of 2010–2024 on NSE.

Mainboard on NSE

| Held | IPOs | Median return | Nifty 500 median | Below issue price | Beat the Nifty 500 |
|---|---|---|---|---|---|
| 30 days | 711 | +11% | +1% | 36% | 62% |
| 1 year | 601 | +13% | +5% | 43% | 52% |
| 3 years | 402 | +11% | +40% | 45% | 41% |
| 5 years | 308 | +14% | +69% | 44% | 38% |
| 10 years | 160 | -27% | +194% | 58% | 18% |
| Since listing | 730 | +13% | +42% | 44% | 41% |

SME on NSE

| Held | IPOs | Median return | Nifty 500 median | Below issue price | Beat the Nifty 500 |
|---|---|---|---|---|---|
| 30 days | 771 | +12% | +1% | 34% | 63% |
| 1 year | 699 | +11% | +5% | 42% | 52% |
| 3 years | 405 | +23% | +40% | 44% | 46% |
| 5 years | 232 | +97% | +73% | 26% | 54% |
| 10 years | 33 | +157% | +225% | 21% | 39% |
| Since listing | 779 | +21% | +34% | 44% | 44% |

- **The fall over time isn't only older IPOs being worse.** Of the 160 mainboard IPOs with ten years behind them, 43% were ahead after one year, 31% after five and 18% after ten.
- **A few winners carry the total.** Put equal amounts into all 730 mainboard IPOs and the best 73 make 86% of the gain.
- **Buying after listing did worse.** 53% beat the Nifty 500 over a year from the issue price, 41% from the first day's close, and 33–43% from one to twelve months later (the 491 mainboard IPOs listed at least two years ago).
- **Companies that stopped trading (86)** keep their last price. "Since listing" ends on their last trading day for the index too; ending the index on 21 December 2026 instead would change the result for 3 of them.
- **Events the split and bonus files don't cover:** demergers, rights issues, consolidations and insolvency relistings are listed by hand in `EVENTS`, from NSE's own announcements. One, AKG Exim's 2022 rights issue, is inferred from its price. Falls smaller than about a quarter with no recorded cause are not looked at one by one.

## The first two years in detail

| | 2010 | 2024 |
|---|---|---|
| IPOs found on NSE | 62 mainboard | 90 mainboard, 178 SME |
| Published count | 59 (Prime Database, by issue date) | 90 mainboard, 178 SME (NSE) |
| Confirmed new on BSE the same day | 62 of 62 (by price, since 2010 BSE files have no ISIN) | 90 of 90 mainboard (by ISIN). SME: not applicable, NSE Emerge IPOs list on NSE only |
| Issue price and listing date match known IPOs | 9 of 9 checked (Coal India 245, Godrej Properties 490, Persistent 310, SJVN 26, MOIL 375, ...) | 15 of 15 checked (Hyundai 1960, Swiggy 390, Bajaj Housing Finance 70, Ola Electric 76, Waaree 1503, ...) |
| Listing date matches NSE's own master list | 39 of 39 still listed | 267 of 271 still listed; the 4 that didn't were older SME listings, now excluded (see below) |
| No longer listed today | 23 of 62 (delisted, merged or insolvent), all still in the data | 1 of 268 |
| Returns at +30/90/180/365 days | 62 of 62 | 268 of 268 |
| Splits and bonuses found (to the end of the following year) | 3, each confirmed by the price drop on the ex-date | 8, each confirmed the same way |
| Not IPOs, but looked like one | 2 demergers (Kirloskar Industries, Samruddhi Cement) | 1 relisting (CCCL) |

The 3-IPO difference in 2010 is not reconciled one by one. Prime counts by issue date and we count by listing date, so issues that opened in late December 2009 and listed in January 2010 (Godrej Properties, for one) count in different years.

### 2010 and 2024 compared (1 year after listing)

| | 2010 mainboard | 2024 mainboard | 2024 SME |
|---|---|---|---|
| Median listing-day gain | +9.2% | +21.0% | +39.7% |
| Listed below issue price | 34% | 21% | 12% |
| Median return after 1 year | −37.0% | +15.4% | +14.4% |
| Below issue price after 1 year | 69% | 42% | 40% |
| Beat the Nifty 500 over the same year | 34% | 57% | 59% |

Caveats: returns are price-only (no dividends), and the benchmark is the Nifty 500 price index, not a size-matched total-return index. The final methodology needs both fixed (see `product-plan.md`).

## How it works
1. **New listings.** A share appearing in NSE's daily price file for the first time is a new listing. On that day NSE's "previous close" is the issue price.
2. **IPO or not.** BSE's listing notice decides where there is one; a mainboard share that started on BSE the same day without one is not an IPO. For listings NSE has alone: not an IPO if the previous close isn't a whole rupee (demergers, direct listings), first-day volume is very low, it's a rights entitlement or a fund, or it had already traded on BSE or appeared in any earlier NSE price file. For still-listed companies, NSE's master list confirms the listing date.
3. **Company identity.** A split changes the ISIN and a rename changes the symbol. Both are linked so one company keeps one history (e.g. VA Tech Wabag: VATECH > WABAG).
4. **Returns.** Close on the horizon date × split/bonus factors since listing ÷ issue price. Factors come from NSE's corporate-action file. NSE does not adjust the previous close on ex-dates, so each factor is checked against the actual price drop, and one the price does not show is not applied (NSE's files keep ex-dates that were later moved).
5. **Checks.** BSE's price files confirm listings were new there too. NSE's master lists confirm listing dates. Known IPOs are spot-checked by hand.

Code: `pipeline/`. To run it, see `pipeline/README.md`.

## Problems found and fixed during the test
- **Splits change the ISIN and weren't adjusted for** (HDFC Bank, July 2011). Fixed with NSE's corporate-action file and company linking.
- **NSE changed its corporate-action date format on 13 Oct 2025** (15/10/2025 became 2025-10-15). The first version quietly dropped every later record. It now reads both formats and stops with an error on anything else.
- **Thinly traded SME shares looked new.** Four SME companies listed between 2016 and 2022 hadn't traded in the month before our window. Removing them brought our 2024 SME count from 182 to NSE's 178. For companies delisted since, this check isn't available (see risks).
- **Unexplained price jumps.** Any overnight move over 50% with no recorded split or bonus is now noted next to the return. A move that size is very unlikely without a split, bonus or consolidation behind it.

## What's missing or blocked

| Gap | Effect | Options |
|---|---|---|
| Issue size, lot size, subscription, anchors, lead managers | Needed for IPO pages, "similar past IPOs" and scorecards | Partly solved: see "Issue details: free sources tested" below |
| `www.nseindia.com`, `api.bseindia.com` refuse cloud servers | No live subscription or IPO detail pages from the exchanges | Licensed feed, or ask NSE/BSE for data access. I wouldn't try to get past the block from another network: it's an explicit refusal |
| SEBI filing list refuses automated paging | Only the newest 25 offer documents can be listed | Individual pages and PDFs do load: fine for new IPOs, not for history |
| BSE-only IPOs have no issue price in BSE's price files (BSE shows previous close 0) | 5 mainboard IPOs in 2010; 67 BSE SME IPOs in 2024 (27% of SME IPOs) | **Solved for both years:** BSE's listing notices give the issue price for all 72, and each first traded on the notice's listing date |
| Corporate actions only from January 2010 | Before 2010, splits would have to be inferred from ISIN changes and price drops | Start the site at 2010, or accept inferred adjustments for 2007–2009 |
| Index closes are price-only | Returns vs. benchmark understate dividends | Check whether NSE's index files carry total-return series (not checked) |
| Delistings | 1-year returns are fine, but 10-year returns need a rule for buyback vs. insolvency | Decide the rule; needs delisting price and date per company |

## Issue details: free sources tested
Second test, run on 19 Dec 2026 against the 2024 class. The question: which free sources that allow access give issue size, lot size, subscription, anchor investors and lead managers, and how far back?

### Results by source

| Source | Can we list it? | What it gives | 2024 coverage | How far back |
|---|---|---|---|---|
| **BSE notices** (`www.bseindia.com`, numbered by date, e.g. 20241014-51) | Yes: count up from -1 each day until the numbers run out (30–50 a day in 2010, 50–70 in 2024) | Listing notice: issue price, total shares listed (the whole company, not the issue size), ISIN, scrip code, allotment date, lock-ins, shareholding pattern; for SME also the lot size. Anchor notice: anchor shares and price, plus the company's allocation letter listing every anchor investor (lead managers named in only some letters) | **Measured:** listing notice for 90 of 90 mainboard and 67 of 67 BSE-only SME IPOs; anchor notice for 89 of 90 mainboard. None for the 178 SME IPOs listed only on NSE. See "BSE notice coverage, 2024" | **Complete for 2010** (62 of 62 NSE IPOs plus 5 BSE-only). An earlier sample seemed to miss SJVN; its notice is dated 17 May 2010, a day before the sampled window. Before 2010 not checked |
| **Lead managers' track records** (SEBI format, one PDF per issue; Kotak tested) | Per bank: Kotak has one page linking 231 PDFs | Issue size, subscription (times), institutional holding at allotment and each year-end, revenue and profit for 3 years after listing, use of proceeds and monitoring agency comments, prices at fixed points, peer valuation from the prospectus | Kotak: 14 of 90 mainboard. All 90 would take roughly 30–40 bank sites (my estimate, not counted), each with its own layout | Kotak still has Bajaj Corp (2010): issue size ₹297 cr, subscription 15.64×, price 660 (matches our data) |
| **AIBI consolidated track record** (`www.aibi.org.in`, 48 lead managers) | Yes, one page per lead manager | Issue size, price, listing date, returns at 30/90/180 days | 9 of 90 mainboard, 1 of 178 SME | March 2021 to December 2025 only. **Not usable** |
| **SEBI offer documents** (`www.sebi.gov.in`) | Only the newest 25 | Prospectus cover: issue size, lead managers, registrar, bid and anchor dates. Inside: price band, lot size, financials (not parsed) | Not measurable (can't list 2024) | Fine going forward if checked daily; not for history |
| **NSE basis-of-allotment PDFs** (`nsearchives.nseindia.com`) | No: file names are typed by hand (Hyundai's is `BOA_HUYNDAI.pdf`), and the index is on the blocked NSE site | Applications and subscription by investor category, anchors, allotment ratios | Not measurable | Unknown |

Not checked: SME lead managers' sites, and whether NSE's date-of-listing circulars carry the lot size.

### BSE notice coverage, 2024 (measured)
Run on 20 Dec 2026. Every BSE notice from 15 Dec 2023 to 31 Dec 2024 was downloaded (383 days, 15,633 notices), then matched to the 2024 IPO list by ISIN. `pipeline/notice_coverage.py` produces the table.

| 2024 IPOs | Count | Listing notice | Anchor notice | Lead managers named |
|---|---|---|---|---|
| Mainboard (NSE and BSE) | 90 | 90 | 89 | 24 |
| SME on BSE only | 67 | 67 | 26 | 1 |
| SME on NSE only | 178 | 0 | 0 | 0 |

Checks:
- **Mainboard:** issue price and listing date in the notice match the NSE price files for all 90. Anchor price equals the issue price for all 89 with an anchor notice. The one without is Saraswati Saree Depot; I haven't checked whether its IPO had an anchor book.
- **BSE-only SME:** every SME share that first traded on BSE in 2024 (67) has a listing notice, and each first traded on the date the notice gives. Listing-day open vs. issue price: median +34%, range −17% to +90%. 26 of 67 have an anchor notice; many SME IPOs have no anchor book, but I haven't checked which.
- **Listed on paper only:** Trafiksol ITS Technologies got a listing notice, then a "Postponement in Listing" notice, and never traded. It's reported separately, not counted.
- **NSE-only SME:** no BSE notices, as expected. Their issue price comes from the NSE price files; every other issue detail has no free source yet.

What the anchor letters give:

| Anchor letters (115) | Mainboard | SME |
|---|---|---|
| Lead managers named | 24 | 1 |
| Text, but lead managers not named ("in consultation with the Book Running Lead Managers") | 15 | 8 |
| Scanned image, no text (OCR needed) | 50 | 17 |

The 25 named sets all look right on a read-through, but names need normalising: one letter's text gives "lClCl Securities" for ICICI Securities, and IIFL appears under both its old and new names.

Parser problems found and fixed along the way, each now a unit test: words split by a space on BSE's pages ("Tues day", "202 4", "E quity"), a missing "Market Lot" label, subjects worded "IPO of", "Allocation to Anchor" without "Investors", and "Listing of X" without "Equity Shares". Further public offers (Vodafone Idea) and Social Stock Exchange instruments are now skipped. Before these fixes, coverage looked lower than it was. A notice worded in a way not yet seen would still be counted as missing, so new years need the same review.

### BSE notice coverage, 2010 (measured)
Run on 20 Dec 2026, the same way as 2024: all notices from 15 Dec 2009 to 31 Dec 2010 (382 days), matched to the 2010 IPO list.

| 2010 IPOs | Count | Listing notice | Anchor notice | Lead managers named |
|---|---|---|---|---|
| NSE and BSE (or NSE) | 62 | 62 | 24 | 0 |
| BSE only | 5 | 5 | 2 | 0 |

Checks:
- **NSE IPOs:** issue price and listing date in the notice match the NSE price files for all 62.
- **BSE-only IPOs:** DQ Entertainment, Midfield Industries, Tirupati Inks, Sea TV Network and Claris Lifesciences. Each first traded on the notice's listing date; listing-day open vs. issue price ranged from −2% to +69%.
- **Nothing else is an IPO:** BSE's price files show 122 new listings in 2010. 67 are these IPOs. I classified the other 55 by their notices and names: relistings after suspension, restructurings (schemes of arrangement), companies already listed elsewhere joining BSE, ETFs, rights entitlements and partly paid shares. None mentions a public issue or an issue price.
- **Anchor prices:** 21 of 26 equal the issue price. 4 are below it (Eros, Gujarat Pipavav, Ramky, Bajaj Corp): anchors were allocated before the final price and paid the difference. Claris Lifesciences cut its price band and extended its offer after the anchor book: anchors at ₹293 (Nov 2010), issue price ₹228. Adlabs did the same in 2015 (₹221 and ₹180). The report flags anchor prices more than a price band (20%) away from the issue price.
- **Anchor notices without a listing:** Tara Health Foods (April 2010) had an anchor allocation but never listed. I haven't checked why.
- **No anchor notice:** 38 of 62 NSE IPOs, including Coal India, SJVN and MOIL. Anchor books were optional, and some December 2009 allocations (JSW Energy, Godrej Properties, DB Corp) may have been announced before 15 Dec 2009, where the scan starts. I haven't checked which of the 38 had anchor investors.
- **Lead managers:** none. 23 of 26 letters are scans; the other 3 don't name them.

2010 notices use an older layout ("Issue price: Rs. 490", scrip code in a table, dates like "May 21 st 2010" or "25 th August, 2010", prices by investor category for SKS Microfinance). The parser reads both layouts; 2024's 173 listing notices parse identically before and after.

### What each field would come from

| Field | Source | Gap |
|---|---|---|
| Issue price | NSE price files; BSE listing notices for BSE-only issues | None expected |
| Anchor investors | BSE anchor notices (89 of 90 mainboard in 2024; 26 of 67 IPOs in 2010) | NSE-only SME IPOs; most letters are scans needing OCR to list the investors (58% in 2024, 23 of 26 in 2010) |
| Lead managers | Some anchor letters (25 of 115 in 2024); lead managers' track records | **Mostly open.** Most letters say only "in consultation with the Book Running Lead Managers" |
| Lot size | BSE listing notice (BSE SME only: it's the trading lot, which equals the IPO lot); SEBI prospectus (new mainboard IPOs) | Mainboard history (the notice's market lot is 1) and NSE-only SME history |
| Issue size, overall subscription | SEBI's monthly Bulletin (found later, see below) | The 25 newest editions cover October 2024 onwards; older ones have to be added by hand |
| Shares for each investor category | SEBI's monthly Bulletin (found later, see below) | Shares set aside for each group, not how many times each group subscribed. That is only in basis-of-allotment PDFs, with no listable source |
| Financials after listing | Lead managers' track records (3 years) | Same coverage limits as above |

### Found later: SEBI's monthly Bulletin
SEBI's Bulletin has a table of every public issue, mainboard and SME, with listing date, issue price, amounts to the company and to sellers, times subscribed, and shares for each kind of investor. It may be reproduced with credit to SEBI, so it's what the website uses.

- **Coverage:** 754 IPOs listed from October 2024 to November 2026. It has every IPO in our own list for those months and no others, with the same issue prices.
- **Listing dates:** 4 of 754 are a few days early. The site shows only the month for those.
- **Mistakes in the table:** 74 rows had something to look at. Figures that contradict the rest of the row are left blank.
- **Not checked:** times subscribed, because we have no second source.

### Problems seen
- **Hand-made documents:** Kotak's Hyundai record cites "minutes dated November 2, 2023" for an issue that closed in October 2024. Every field from these PDFs needs cross-checking against data we already hold (issue price, listing date).
- **Some banks refuse automated access:** HDFC Bank's site answered 403. I didn't retry.
- **Volume (measured for 2024):** 15,633 notices took about 18,700 requests and 4½ hours at one request at a time, and 300 MB with the pages kept. 2010–2026 would be roughly 3 days of downloading and 4–5 GB; dropping the stored pages after parsing would cut most of that. After the backfill, about 65 requests a day.
- **Terms of use:** I haven't read BSE's or the banks' terms. The documents are public by SEBI rule, but reusing them on a commercial site may still have conditions.

### Verdict
Free sources cover issue price, anchor allocations and BSE-only SME issues completely for 2024. Lead managers are only partly covered. Issue size, overall subscription and post-IPO financials are achievable for mainboard IPOs at the cost of one parser per bank. Lot size history and category-wise subscription stay open. Those are the two fields applicants care about most, so the live IPO pages would still need either a feed or our own daily collection from new prospectuses going forward.

## Cost of the full history
Estimated from this test: roughly 100 KB (NSE), 250 KB (BSE) and 380 KB (NSE corporate actions) per trading day. 2010–2026 comes to about 3.5 GB and about 4 hours of polite downloading. Processing took under a minute per year.

## Decisions for you
1. **Issue details:** free sources cover most fields for mainboard IPOs but leave category-wise subscription and lot size history open. Either accept those gaps (collect them ourselves from new IPOs going forward) or price a licensed feed for them.
2. **BSE-only SME IPOs:** fully covered for 2024 by BSE listing notices (67 of 67). Include them? I'd say yes: leaving them out drops 27% of SME IPOs.
3. **Start year:** 2010 is clean. 2007–2009 needs inferred split adjustments.
4. **Lead managers:** anchor letters name them for only 25 of 115 IPOs in 2024 and none of 26 in 2010. Options: parse lead managers' track records bank by bank, OCR the 67 scanned letters (they'd still often not name them), or a licensed feed.

## Suggested next steps
1. Keep the lists up to date after 21 December 2026: a daily run of the price files and BSE's notices.
   - **BSE's notices changed on 14 March 2026.** Earlier notices are at the old address; later ones are PDFs at `www.bseindia.com/downloads/UploadDocs/Notices/20260423-27/20260423-27.pdf`, numbered as before. Most PDFs have text, but it comes out in the wrong order; 6 of the first 120 IPO listing notices are images of a page and need text recognition (`pipeline/bse_notice_pdfs.py`).
   - **Refusals:** one test request sent without our usual client name was refused (403); the downloader itself has not been.
2. Work out returns for the 850 IPOs listed only on BSE.
3. Add the 10 busiest lead managers' sites and measure how much of mainboard issue size and subscription they cover.
4. Decide whether to add a size-matched or total-return benchmark next to the Nifty 500.
5. Record why each of the 86 companies stopped trading (failed, merged or bought out).
