# Website

A static site built with Astro: one page per IPO, one per listing year, a filterable list, a page on buying after listing, and the methodology.

## Run it

The data isn't in git. Make it first, from the repository's top folder (see `pipeline/README.md`):

```bash
python -m pipeline.export_site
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
- Pages for IPOs listed only on BSE stay `noindex` and out of the sitemap, because they have no returns yet.
- The name "IPO Tracker" is a placeholder in `src/config.ts`.
- Whether a public site may show exchange data without a licence is still open.

## Where things are

- `src/lib/stats.ts` works out every median and percentage. `claim()` stops the build if the data no longer supports a sentence written on a page, so headlines can't go stale unnoticed.
- Blue circles beat the Nifty 500 and red squares fell behind it, everywhere on the site. The shape matters as much as the colour, for readers who can't tell the two apart.
- The typeface is Anek Latin, served from `public/fonts` under the Open Font License.
