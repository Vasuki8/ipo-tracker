# Data test: can we build IPO history from open exchange files?

Run in December 2026 on the IPO classes of 2010 and 2024.

## Short answer
**Yes for prices and returns. No for issue details.**

The exchanges' daily price files (bhavcopy) give a complete, checkable list of NSE IPOs, each with its issue price, listing-day prices, and returns adjusted for splits and bonuses. Companies that later delisted are included. Both years matched published counts and every spot check.

These files don't include issue size, lot size, subscription, anchor investors, lead managers or financials. The sites that publish those either refuse cloud servers (NSE and BSE web pages and APIs) or refuse automated access (SEBI's filing list, Chittorgarh).

## Results

| | 2010 | 2024 |
|---|---|---|
| IPOs found on NSE | 62 mainboard | 90 mainboard, 178 SME |
| Published count | 59 (Prime Database, by issue date) | 90 mainboard, 178 SME (NSE) |
| Confirmed new on BSE the same day | 62 of 62 (by price, since 2010 BSE files have no ISIN) | 90 of 90 mainboard (by ISIN). SME: not applicable, NSE Emerge IPOs list on NSE only |
| Issue price and listing date match known IPOs | 9 of 9 checked (Coal India 245, Godrej Properties 490, Persistent 310, SJVN 26, MOIL 375, ...) | 15 of 15 checked (Hyundai 1960, Swiggy 390, Bajaj Housing Finance 70, Ola Electric 76, Waaree 1503, ...) |
| Listing date matches NSE's own master list | 39 of 39 still listed | 267 of 271 still listed; the 4 that didn't were older SME listings, now excluded (see below) |
| No longer listed today | 23 of 62 (delisted, merged or insolvent), all still in the data | 1 of 268 |
| Returns at +30/90/180/365 days | 62 of 62 | 268 of 268 |
| Splits and bonuses found (to the end of the following year) | 3, each confirmed by the price drop on the ex-date | 7, each confirmed the same way |
| Flagged for review | 2 demergers (Kirloskar Industries, Samruddhi Cement) | 1 relisting (CCCL); 1 price gap with no recorded split or bonus (Sahaj Solar, 2 Apr 2025) |

The 3-IPO difference in 2010 is not reconciled one by one. Prime counts by issue date and we count by listing date, so issues that opened in late December 2009 and listed in January 2010 (Godrej Properties, for one) count in different years.

### First look at the numbers (1 year after listing)

| | 2010 mainboard | 2024 mainboard | 2024 SME |
|---|---|---|---|
| Median listing-day gain | +9.2% | +21.0% | +39.7% |
| Listed below issue price | 34% | 21% | 12% |
| Median return after 1 year | −37.0% | +15.3% | +14.4% |
| Below issue price after 1 year | 69% | 42% | 40% |
| Beat the Nifty 500 over the same year | 34% | 57% | 58% |

Caveats: returns are price-only (no dividends), and the benchmark is the Nifty 500 price index, not a size-matched total-return index. The final methodology needs both fixed (see `product-plan.md`).

## How it works
1. **New listings.** A share appearing in NSE's daily price file for the first time is a new listing. On that day NSE's "previous close" is the issue price.
2. **IPO or not.** Not an IPO if the previous close isn't a whole rupee (demergers, direct listings), first-day volume is very low, it's a rights entitlement or a fund, or it had already traded on BSE. For still-listed companies, NSE's master list confirms the listing date.
3. **Company identity.** A split changes the ISIN and a rename changes the symbol. Both are linked so one company keeps one history (e.g. VA Tech Wabag: VATECH > WABAG).
4. **Returns.** Close on the horizon date × split/bonus factors since listing ÷ issue price. Factors come from NSE's corporate-action file. NSE does not adjust the previous close on ex-dates, so each factor is checked against the actual price drop.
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
| Issue size, lot size, subscription, anchors, lead managers | Needed for IPO pages, "similar past IPOs" and scorecards | Licensed data feed; SEBI offer documents fetched one at a time (not tested); lead managers' SEBI-required past-issue disclosures (not tested) |
| `www.nseindia.com`, `api.bseindia.com` refuse cloud servers | No live subscription or IPO detail pages from the exchanges | Licensed feed, or ask NSE/BSE for data access. I wouldn't try to get past the block from another network: it's an explicit refusal |
| SEBI filing list refuses automated paging | No automatic list of offer documents | Individual document pages may still load: not tested |
| BSE-only IPOs have no issue price in BSE's files (BSE shows previous close 0) | ~5 mainboard IPOs in 2010; ~66 BSE SME listings in 2024 (about a quarter of SME IPOs, not checked one by one) | Issue price from offer documents or a feed, or cover NSE-listed SME only and say so |
| Corporate actions only from January 2010 | Before 2010, splits would have to be inferred from ISIN changes and price drops | Start the site at 2010, or accept inferred adjustments for 2007–2009 |
| Index closes are price-only | Returns vs. benchmark understate dividends | Check whether NSE's index files carry total-return series (not checked) |
| Delistings | 1-year returns are fine, but 10-year returns need a rule for buyback vs. insolvency | Decide the rule; needs delisting price and date per company |

## Cost of the full history
Estimated from this test: roughly 100 KB (NSE), 250 KB (BSE) and 380 KB (NSE corporate actions) per trading day. 2010–2026 comes to about 3.5 GB and about 4 hours of polite downloading. Processing took under a minute per year.

## Decisions for you
1. **Issue details:** pay for a licensed feed, or build them from documents that allow access (offer documents, lead manager disclosures) and accept slower, partial coverage.
2. **BSE-only SME IPOs:** cover them (needs issue prices from another source) or launch with NSE SME only.
3. **Start year:** 2010 is clean. 2007–2009 needs inferred split adjustments.

## Suggested next steps
1. Run every year from 2010 to 2026 and add 3-, 5- and 10-year horizons and returns to date.
2. Test lead managers' past-issue disclosures and individual SEBI document pages as sources for issue details.
3. Settle the benchmark (size-matched, total-return) and the delisting rule.
