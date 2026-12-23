# Website

A static site built with Astro: who gets the money in Indian IPOs. One page per IPO, open and upcoming IPOs, one page per listing year, a filterable list, and the sources and gaps.

Everything on it comes from SEBI. It uses no NSE or BSE data, because publishing that needs a licence.

## Run it

Listed IPOs are in git (`sebi/`). Open and upcoming ones aren't, because they go out of date within days. Get them first, from the repository's top folder:

```bash
python -m pipeline.sebi_offers fetch
```

```bash
python -m pipeline.sebi_offers build
```

Then, from this folder:

```bash
npm install
```

```bash
npm run dev
```

`npm run build` writes the site to `dist/`, `npm run check` checks types and `npm test` runs the unit tests.

## Before it goes live

- **It's hidden from search engines until you set `SITE_URL`** (for example `SITE_URL=https://your-domain.in npm run build`). Without it, every page says `noindex` and `robots.txt` blocks everything.
- SEBI's website policy asks for permission by email before its material is reproduced. The Bulletin itself only asks for credit, which every page gives.
- Only the private preview updates by itself, once a day, and only its open and upcoming IPOs (`pipeline/update_preview.sh`). The live site will need its own daily job. Listed IPOs need `sebi_bulletin` run once a month.
- The name "IPO Tracker" is a placeholder in `src/config.ts`.

## Where things are

- `src/lib/stats.ts` works out every total, median and percentage. `claim()` stops the build if the data no longer supports a sentence written on a page, so headlines can't go stale unnoticed.
- Blue is money to the company, orange is money to selling shareholders, everywhere on the site. Orange is faint against white, so a number or a table always goes with it.
- `src/lib/offers.ts` works out from India's date which IPOs are open, coming up or closed. `src/scripts/offers.ts` does it again in the reader's browser, so a page built yesterday still groups them correctly.
- Dates are kept as `YYYY-MM-DD` text and compared as text. They are calendar dates, not moments in time.
- `scripts/preview.mjs` packages the built site as the private preview: one page that swaps its content, for a viewer where ordinary links don't work.
- The typeface is Anek Latin, served from `public/fonts` under the Open Font License.
