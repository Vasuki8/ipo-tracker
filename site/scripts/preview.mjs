// Package the built site as a private preview: one page that swaps its content, for a viewer where links to
// other addresses don't work. Run after `npm run build`:  node scripts/preview.mjs dist preview
// It also carries data/filings.json and data/history.json, which the next daily update starts from.
import { cpSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { join, relative } from 'node:path';
const [dist, out] = process.argv.slice(2);
rmSync(out, { recursive: true, force: true });
for (const d of ['js', 'fonts', 'data', 'pages']) mkdirSync(join(out, d), { recursive: true });
const once = (s, a, b) => { if (s.split(a).length !== 2) throw new Error(`expected once: ${a}`); return s.replace(a, () => b); };

const files = readdirSync(dist, { recursive: true }).filter((f) => f.endsWith('index.html'));
const pathOf = (f) => ('/' + relative('.', f).replace(/index\.html$/, '')).replace('//', '/');
const nameOf = (path) => (path === '/' ? 'home' : path.slice(1, -1).replaceAll('/', '-'));
const known = new Set(files.map((f) => nameOf(pathOf(f))));
// A link to a place inside another page goes to the top of that page here
const link = (html) => html.replace(/href="(\/[^"#]*)(?:#[^"]*)?"/g, (_, p) => {
  if (!p.endsWith('/') || !known.has(nameOf(p))) throw new Error(`no page for ${p}`);
  return `href="#${nameOf(p)}"`;
});
const SCRIPT = /<script[^>]*type="module"([^>]*)>([\s\S]*?)<\/script>/g;
const styles = new Set(), scripts = new Map(), pages = [];
const entry = (attrs, body) => {
  const src = /src="\/_astro\/([^"]+)"/.exec(attrs)?.[1];
  let code = src ? readFileSync(join(dist, '_astro', src), 'utf8') : body;
  code = code.replace(/from\s*"\.\//g, 'from"./js/').replaceAll('fetch(`/data/', 'fetch(`data/').replaceAll('/ipo/${e[0]}/', '#ipo-${e[0]}');
  if (code.includes('history.replaceState')) {
    code = once(code, 'history.replaceState(null,``,location.pathname+v(e))', 'v(e)');
    code = once(code, 'location.search', '(window.previewQuery??``)');
    code = code.replace(/`\/ipo\/\$\{(\w+)\[0\]\}\/`/g, '`#ipo-${$1[0]}`');
  }
  if (/`\/(ipo|data)\//.test(code)) throw new Error(`absolute address left in ${src}`);
  const key = src ? src.split('.')[0].toLowerCase().replace(/^index$/, 'screener') : 'chart';
  scripts.set(key, code);
  return key;
};
for (const f of files) {
  const html = readFileSync(join(dist, f), 'utf8');
  for (const [, s] of html.matchAll(/<style>([\s\S]*?)<\/style>/g)) styles.add(s);
  const name = nameOf(pathOf(f));
  let main = /<main[^>]*>([\s\S]*)<\/main>/.exec(html)[1];
  const run = [...html.slice(html.indexOf('<main')).matchAll(SCRIPT)].map((m) => entry(m[1], m[2]));
  main = main.replace(SCRIPT, '');
  if (name === 'screener') main = main.replace(/<a href="\/data\/indian-ipos\.csv"[^>]*>[^<]*<\/a>/, () => 'The CSV download works on the real site, not in this preview');
  pages.push({ name, title: /<title>(.*?)<\/title>/.exec(html)[1], run: [...new Set(run)], html: link(main) });
}
const SHARDS = 12;
const shard = (name) => [...name].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 0) % SHARDS;
const groups = { site: pages.filter((p) => !p.name.startsWith('ipo-')) };
for (let i = 0; i < SHARDS; i++) groups[`ipos-${i}`] = pages.filter((p) => p.name.startsWith('ipo-') && shard(p.name) === i);
for (const [g, list] of Object.entries(groups)) writeFileSync(join(out, 'pages', `${g}.json`), '[\n' + list.map((p) => JSON.stringify(p)).join(',\n') + '\n]\n');

for (const f of ['ipos.json', 'search.json']) cpSync(join(dist, 'data', f), join(out, 'data', f));
for (const f of readdirSync(join(dist, 'fonts'))) cpSync(join(dist, 'fonts', f), join(out, 'fonts', f));
cpSync(new URL('../../data/raw/sebi_offers/filings.json', import.meta.url), join(out, 'data', 'filings.json'));
cpSync(new URL('../sebi/history.json', import.meta.url), join(out, 'data', 'history.json'));
cpSync(join(dist, 'favicon.svg'), join(out, 'favicon.svg'));
for (const f of readdirSync(join(dist, '_astro'))) if (/^(find|format|offers|sort-table)\./.test(f)) cpSync(join(dist, '_astro', f), join(out, 'js', f));
const base = readdirSync(join(dist, '_astro')).find((f) => f.endsWith('.css'));
writeFileSync(join(out, 'site.css'), readFileSync(join(dist, '_astro', base), 'utf8').replaceAll('url(/fonts/', 'url(fonts/') + '\n' + [...styles].join('\n')
  + '\n:root[data-theme=light]{color-scheme:light;--light:initial;--dark: }:root[data-theme=dark]{color-scheme:dark;--light: ;--dark:initial}\n.preview-note{background:var(--surface-2);color:var(--ink-2);font-size:.9375rem;padding-block:.375rem}\n');

const home = readFileSync(join(dist, 'index.html'), 'utf8');
const search = entry(...[...home.slice(0, home.indexOf('<main')).matchAll(SCRIPT)].map((m) => m.slice(1, 3))[0]);
const cid = /<html[^>]*?( data-astro-cid-\w+)/.exec(home)?.[1] ?? '';
const header = link(home.slice(home.indexOf('<body'), home.indexOf('<main')).replace(SCRIPT, '')).replace('action="/screener/"', '');
const footer = link(home.slice(home.indexOf('<footer'), home.indexOf('</footer>') + 9));
const mainTag = /<main[^>]*>/.exec(home)[0];
const built = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' }).format(new Date());
const js = (o) => JSON.stringify(o).replaceAll('<', '\\u003c');
writeFileSync(join(out, 'index.html'), `<!DOCTYPE html>
<html lang="en-IN"${cid}>
<head>
<meta charset="utf-8">
<title>${/property="og:site_name" content="([^"]+)"/.exec(home)[1]} preview</title>
<meta name="claude:search" content="Private preview of a website about Indian IPOs. It shows how much of each IPO's money went to the company and how much to shareholders who were selling, with open and upcoming IPOs, a page per IPO, a filterable list and a page per year. White page, blue and orange bars, tables and a monthly chart.">
<meta name="viewport" content="width=device-width">
<meta name="color-scheme" content="light dark">
<meta name="robots" content="noindex">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="site.css">
</head>
${header.replace(/(<body[^>]*>)/, `$1<div class="preview-note"><div class="wrap">Private preview, updated ${built}. Not the live site.</div></div>`)}
${mainTag}${pages.find((p) => p.name === 'home').html}</main>
${footer}
<script type="module">
const scripts = ${js(Object.fromEntries(scripts))};
const shards = ${SHARDS};
const main = document.querySelector('#main');
const loaded = {};
let turn = 0, current = '', query = '';

const fileFor = (name) => name.startsWith('ipo-') ? 'ipos-' + [...name].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 0) % shards : 'site';
const file = (f) => loaded[f] ??= fetch('pages/' + f + '.json').then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .catch((e) => { delete loaded[f]; throw e; });
// A module runs once per element, so each page view gets a new one
const run = (key) => { const s = document.createElement('script'); s.type = 'module'; s.textContent = scripts[key]; document.body.append(s); s.remove(); };

async function show(first) {
  const name = location.hash.slice(1) || 'home';
  if (name === 'main') return main.focus();
  if (name === current && !first) return;
  const spot = current && document.getElementById(name);
  if (spot && main.contains(spot)) return spot.scrollIntoView();
  const mine = ++turn;
  let page;
  try { page = (await file(fileFor(name))).find((p) => p.name === name); }
  catch { if (mine === turn) { main.innerHTML = '<div class="wrap"><h1>This page didn’t load</h1><p>Check your connection and try the link again.</p></div>'; current = ''; } return; }
  if (mine !== turn) return;
  if (!page) { location.replace('#home'); return; }
  current = name;
  main.innerHTML = page.html;
  const t = document.createElement('textarea'); t.innerHTML = page.title; document.title = t.value;
  for (const a of document.querySelectorAll('header nav a')) a.getAttribute('href') === '#' + name ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
  if (!first) { scrollTo(0, 0); main.focus({ preventScroll: true }); document.querySelector('#find').value = ''; }
  window.previewQuery = query;
  query = '';
  page.run.forEach(run);
}
addEventListener('hashchange', () => show(false));
document.querySelector('[data-find]').addEventListener('submit', (ev) => {
  ev.preventDefault();
  query = '?' + new URLSearchParams({ q: ev.target.q.value });
  if (current === 'screener') { current = ''; show(false); } else location.hash = 'screener';
});
run(${js(search)});
show(true);
</script>
</body>
</html>
`);
console.log(`${pages.length} pages packaged, every link leads to one`);
