// Draws the image shown when a link is shared, and the phone icons, into public/. Needs Playwright, which isn't a
// dependency of the site. Run again if the name, logo, font or colours change:  node scripts/images.mjs
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright');

const read = (f) => readFileSync(new URL(f, import.meta.url));
const name = /SITE_NAME = '([^']+)'/.exec(read('../src/config.ts'))[1];
const logo = read('../public/favicon.svg').toString();
const font = `@font-face { font-family: Anek; src: url(data:font/woff2;base64,${read('../public/fonts/anek-latin.woff2').toString('base64')}); font-weight: 400 700; font-stretch: 80% 100%; }`;
const [blue, orange] = ['#257de0', '#f47230'];

// Phones cut icons to a circle or a rounded square, so the logo stays inside the middle 80%
const icon = (size) => ({ width: size, height: size, html: `<style>body { margin: 0; block-size: 100vh; display: grid; place-items: center; background: #fff }
  svg { inline-size: 62vw }</style>${logo}` });
// Some apps show only the middle square of this, so the words fit inside it. No figures: they would go out of date.
const share = { width: 1200, height: 630, html: `<style>${font}
  body { margin: 0; block-size: 630px; display: grid; grid-template-rows: 1fr 150px; background: #fff; color: #16181d; font: 600 40px/1 Anek; font-stretch: 85% }
  main { display: grid; justify-items: center; align-content: center; gap: 30px; text-align: center }
  .brand { display: flex; align-items: center; gap: 14px; font-size: 52px } .brand svg { inline-size: 58px }
  h1 { margin: 0; font-size: 146px; line-height: 0.94; font-weight: 700; font-stretch: 80%; letter-spacing: -0.01em }
  .bar { display: grid; grid-template-columns: 3fr 4fr; gap: 6px } .bar span { display: grid; align-items: center; padding-inline: 18px; font-size: 37px; background: ${orange} }
  .bar span:first-child { background: ${blue}; color: #fff; text-align: end }</style>
  <main><div class="brand">${logo}${name}</div><h1>Who gets<br>the money?</h1></main><div class="bar"><span>The company</span><span>Owners who sell</span></div>` };

const browser = await chromium.launch();
for (const [file, { width, height, html }] of Object.entries({
  'share.png': share, 'apple-touch-icon.png': icon(180), 'icon-192.png': icon(192), 'icon-512.png': icon(512),
})) {
  const page = await browser.newPage({ viewport: { width, height } });
  await page.setContent(html);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: new URL(`../public/${file}`, import.meta.url).pathname });
}
await browser.close();
