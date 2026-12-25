# IPO Facts: product plan

Decisions from the first brainstorm (Dec 2026). Change this file when a decision changes.

## Now: a site without share prices (23 Dec 2026)
The site uses SEBI's records only, and no NSE or BSE data.

- **The angle:** who gets the money. How much of each IPO goes to the company, and how much to shareholders who are selling.
- **Pages:** open and upcoming IPOs, a page per IPO, who gets the money by size of IPO, a page per year, IPOs each year since 1993, records, guides, a filterable list, sources and gaps.
- **Waiting for SEBI's permission, so only in the private preview:** open and upcoming IPOs, and IPOs each year since 1993. They come from SEBI's prospectus pages and its Handbook of Statistics. Only its Bulletin says it may be reproduced.
- **On hold until prices are licensed:** class reports, the when-to-buy study, the report card, and any return after listing.
- **Not available from SEBI:** live subscription and upcoming SME IPOs. The price band and lot size are in its final prospectuses, but only after bidding closes, so for open IPOs they come from two news or broker sites that agree (25 Dec 2026).
- **Hosting:** Cloudflare's free plan, with Amazon CloudFront as the fallback if it's slow on Jio or Airtel (25 Dec 2026).
- **Next:** Bulletins before December 2024, a daily refresh, lead manager pages.

The rest of this file is the original plan, with prices.

## Who it's for
A public website for two audiences, built on one dataset:

- **IPO applicants** (the large audience): short-term questions such as "is this worth applying for?", "what are my chances?", "sell or hold on listing?"
- **Long-term investors** (the core of the product): "do IPOs make good long-term investments?", "when should I buy a new listing?", "did this company live up to its IPO?"

Each IPO page puts the short answer first and the historical detail underneath. Before listing it leads with subscription; after listing it leads with the IPO-time vs. now report card.

## What makes it different
Incumbents (Chittorgarh, IPO Central, Moneycontrol, broker apps) cover live IPOs well and history poorly. This site leads with history:

- **IPO class reports:** IPOs grouped by listing year; share that beat the benchmark after 1, 3, 5 and 10 years.
- **When-to-buy study:** returns from buying at listing, +30 days, after anchor unlock, +6 months, +1 year.
- **IPO report card** on each company page: at IPO vs. latest (price, valuation, revenue, margin, promoter holding).
- **"Past IPOs like this one"** panel on every live IPO page.
- **Lead manager and anchor investor scorecards.**

Every page must be about the IPO (vs. its IPO day, its class, or IPOs in general). If a page would make just as much sense on a general stock research site, don't build it.

## Methodology rules
- Benchmark by size: small-cap IPOs vs. a small-cap index, using total-return indices.
- Medians, not averages.
- Keep delisted and suspended companies in every statistic.
- Adjust for splits and bonuses.
- Publish the methodology and link each number to its source.

## Deliberately left out
- **Grey market premium (GMP):** SEBI's 23 Nov 2026 advisory asks intermediaries to stop publishing it, and it can't be verified.
- **Apply/avoid ratings or buy/sell calls:** SEBI Research Analyst rules. Show data, not verdicts.
- **Broker affiliate deals:** SEBI's finfluencer rules may apply to a site that publishes returns. Get legal advice first.

## Build order
1. **Shared core data:** IPO records and split/bonus-adjusted prices, 2007 to now, including delisted companies. *(Data test: see `docs/data-test-findings.md`.)*
2. **Launch:** class reports, IPO pages, screener, simple list of upcoming/open IPOs with subscription updated once or twice a day.
3. **Next:** subscription updates during the day, allotment odds, Telegram channel.
4. **Then:** headline yearly financials after listing (revenue, profit, margin, debt, net worth) for report cards.

Parked: Hindi pages, accounts and watchlists, full prospectus financials, FPOs/REITs/InvITs, name and domain.
