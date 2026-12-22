import { readFileSync } from 'node:fs';
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

// Set SITE_URL when there is a domain. Until then every page asks search engines not to index it.
const site = process.env.SITE_URL ?? 'http://localhost:4321';

// IPOs we have no returns for yet have thin pages: reachable, but not offered to search engines.
const ipos = JSON.parse(readFileSync(new URL('./data/ipos.json', import.meta.url), 'utf8'));
const thin = new Set(ipos.filter((d) => d.rNow === undefined).map((d) => `/ipo/${d.slug}/`));

export default defineConfig({
  site,
  trailingSlash: 'always',
  integrations: [sitemap({ filter: (page) => !thin.has(new URL(page).pathname) })],
});
