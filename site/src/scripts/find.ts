/** slug, name, and when it listed or takes bids ("Listed Nov 2026") */
export type Entry = [slug: string, name: string, when: string];

const plain = (s: string) => s.toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, ' ').trim();

/** True when every typed word starts a word of the name. */
export function matches(typed: string, name: string): boolean {
  const words = plain(name).split(' ');
  const want = plain(typed);
  return want.split(' ').every((t) => words.some((w) => w.startsWith(t)))
    || words.join('').startsWith(want.replaceAll(' ', ''));
}

export function find(entries: Entry[], typed: string, limit: number): Entry[] {
  const want = plain(typed);
  if (!want) return [];
  const rank = (e: Entry) => (plain(e[1]).startsWith(want) ? 0 : 1);
  return entries.filter((e) => matches(typed, e[1]))
    .sort((a, b) => rank(a) - rank(b) || a[1].localeCompare(b[1])).slice(0, limit);
}
