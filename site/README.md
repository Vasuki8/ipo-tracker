# Website

A static site built with Astro: who gets the money in Indian IPOs. One page per IPO, one page per listing year, a filterable list, the largest and most subscribed IPOs, the sources and gaps, and three short guides. The private preview also has open and upcoming IPOs.

Everything on it comes from SEBI. It uses no NSE or BSE data, because publishing that needs a licence.

## Run it

Listed IPOs are in git (`sebi/`), so this is all it needs, from this folder:

```bash
npm install
```

```bash
npm run dev
```

Open and upcoming IPOs come from prospectuses on SEBI's site. SEBI hasn't given permission to publish those details yet, so they aren't in git and every build leaves them out unless you ask for them. To see them, run these from the repository's top folder:

```bash
python -m pipeline.sebi_offers fetch
```

```bash
python -m pipeline.sebi_offers build
```

Then, from this folder:

```bash
PROSPECTUSES=yes HANDBOOK=yes npm run dev
```

`npm run build` writes the site to `dist/`, `npm run check` checks types and `npm test` runs the unit tests.

## Before it goes live

- **It's hidden from search engines until you set `SITE_URL`** (for example `SITE_URL=https://your-domain.in npm run build`). Without it, every page says `noindex` and `robots.txt` blocks everything.
- **Leave `PROSPECTUSES` unset until SEBI agrees.** With it, the site also has the open and upcoming page and a page for each IPO that hasn't listed yet.
- **Leave `HANDBOOK` unset too.** With it, the site has a page of IPOs each year since 1993, from SEBI's Handbook of Statistics. It needs `sebi/history.json`, which `python -m pipeline.sebi_handbook fetch` and then `build` write.
- SEBI's website policy asks for permission by email before its material is reproduced. The Bulletin itself only asks for credit, which every page gives.
- Only the private preview updates by itself, once a day, and only its open and upcoming IPOs (`pipeline/update_preview.sh`). The live site will need its own daily job. Listed IPOs need `sebi_bulletin` run once a month.
- A live build stops unless `CONTACT_EMAIL` is set next to `SITE_URL`. The About and privacy pages show the address; other builds show a marked gap instead.
- The privacy page (`src/pages/privacy.astro`) says there are no cookies, adverts, visitor statistics or files from other companies. Change it, and its date, before adding any of those.
- **Hosting is Cloudflare's free plan** (Workers static assets), set up in `wrangler.jsonc` and `public/_headers`. In Cloudflare, connect the GitHub repo with root directory `site`, build command `npm run build`, deploy command `npx wrangler@4 deploy`, and `SITE_URL` and `CONTACT_EMAIL` as build variables. Then add the domain to the Worker. Until a domain is added, a deployed copy has no address.
- In Cloudflare, turn Web Analytics off for the domain (it starts switched on) and leave the bot protection settings off: they can set cookies. `_headers` also makes browsers refuse anything from another company, so adverts or statistics need a change there and on the privacy page.
- Before launch, open `/cdn-cgi/trace` on the domain with a Jio and an Airtel phone. `colo=BOM` is Mumbai. `SIN`, `LHR` or `CDG` mean Singapore, London or Paris. If it's slow, Amazon CloudFront is the fallback.
- The name, IPO Facts, is set in `src/config.ts`. Check that the domain and the trademark are free before launch.

## Where things are

- `src/lib/stats.ts` works out every total, median and percentage. `claim()` stops the build if the data no longer supports a sentence written on a page, so headlines can't go stale unnoticed.
- Blue is money to the company, orange is money to selling shareholders, everywhere on the site. Orange is faint against white, so a number or a table always goes with it. The mainboard and SME have their own two colours, used only on the page of IPOs each year since 1993.
- `src/pages/guides/` explains the terms. SEBI's rules in it were checked by hand on the date in `src/lib/rules.json`. **SEBI's board approved new SME rules on 22 December 2026 that weren't in force on that date.** `python -m pipeline.sebi_rules check` says when SEBI has amended them. Then compare all three guides with the new text and update `rules.json`.
- `src/lib/offers.ts` works out from India's date which IPOs are open, coming up or closed. `src/scripts/offers.ts` does it again in the reader's browser, so a page built yesterday still groups them correctly.
- `src/styles/global.css` writes each colour as light then dark. It doesn't use `light-dark()`, because older phones would show no colours. It also has stand-in fonts matched to Anek Latin's width: without them the page jumps when the real font arrives. Measure again if the font changes.
- Anything drawn only with a background colour vanishes in Windows high contrast mode. Give new chart parts the class `bar`, which keeps it.
- Dates are kept as `YYYY-MM-DD` text and compared as text. They are calendar dates, not moments in time.
- `scripts/preview.mjs` packages the built site as the private preview: one page that swaps its content, for a viewer where ordinary links don't work.
- `scripts/images.mjs` draws the image for shared links and the phone icons in `public/`. Run it again if the name, logo, font or colours change.
- The typeface is Anek Latin, served from `public/fonts` under the Open Font License.
