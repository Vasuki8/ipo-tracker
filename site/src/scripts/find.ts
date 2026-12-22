/** slug, name at the IPO, name now (or ''), listing year, symbol */
export type Entry = [slug: string, name: string, nameNow: string, year: number, symbol: string];

const plain = (s: string) => s.toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, ' ').trim();

/** True when every typed word starts a word of the name, or the typing starts the symbol. */
export function matches(typed: string, names: string, symbol = ''): boolean {
  const words = plain(names).split(' ');
  const want = plain(typed);
  return symbol.toLowerCase().startsWith(typed.trim().toLowerCase())
    || want.split(' ').every((t) => words.some((w) => w.startsWith(t)))
    || words.join('').startsWith(want.replaceAll(' ', ''));
}

export function find(entries: Entry[], typed: string, limit: number): Entry[] {
  const want = plain(typed);
  if (!want) return [];
  const rank = (e: Entry) =>
    (e[4].toLowerCase() === want ? 0 : plain(e[1]).startsWith(want) || plain(e[2]).startsWith(want) ? 1 : 2);
  return entries.filter((e) => matches(typed, `${e[1]} ${e[2]}`, e[4]))
    .sort((a, b) => rank(a) - rank(b) || a[1].localeCompare(b[1])).slice(0, limit);
}
