import type { Ipo } from './types';

export function median(values: number[]): number {
  if (!values.length) return NaN;
  const s = [...values].sort((a, b) => a - b);
  const mid = s.length >> 1;
  return s.length % 2 ? s[mid]! : (s[mid - 1]! + s[mid]!) / 2;
}

/** Percent of an IPO's money that goes to shareholders who are selling. */
export const sellers = (d: Pick<Ipo, 'fresh' | 'ofs'>): number => (d.ofs / (d.fresh + d.ofs)) * 100;

/** Percent of the public offer set aside for each kind of bidder. */
export function setAside(d: Ipo): { qib: number; nii: number; rii: number } | undefined {
  const sum = (d.qib ?? 0) + (d.nii ?? 0) + (d.rii ?? 0);
  if (!sum) return undefined;
  return { qib: (d.qib! / sum) * 100, nii: (d.nii! / sum) * 100, rii: (d.rii! / sum) * 100 };
}

export interface Summary { n: number; raised: number; fresh: number; ofs: number; sellers: number; size: number; times: number }
export function summarise(ipos: Ipo[]): Summary {
  const add = (f: (d: Ipo) => number) => ipos.reduce((t, d) => t + f(d), 0);
  const [fresh, ofs] = [add((d) => d.fresh), add((d) => d.ofs)];
  return {
    n: ipos.length, fresh, ofs, raised: fresh + ofs,
    sellers: (ofs / (fresh + ofs)) * 100,
    size: median(ipos.map((d) => d.total)),
    times: median(ipos.flatMap((d) => d.times ?? [])),
  };
}

/** The same totals for each band of size. Edges are in ₹ crore; a band starts at its lower edge. */
export const bySize = (ipos: Ipo[], edges: number[]): (Summary & { from: number; to: number })[] =>
  edges.slice(0, -1).map((from, i) => {
    const to = edges[i + 1]!;
    return { from, to, ...summarise(ipos.filter((d) => d.total >= from && d.total < to)) };
  });

/** Place among others, 1 = highest. Equal values share a place. */
export const rank = (value: number, all: number[]): number => all.filter((v) => v > value).length + 1;

/**
 * The most alike IPOs on the same board: near in size first, then in how much of the money went to sellers.
 * Doubling the size counts as much as half the money moving from the company to sellers.
 */
export function similar(d: Ipo, all: Ipo[], want = 5): Ipo[] {
  const apart = (o: Ipo) => Math.abs(Math.log2(o.total / d.total)) + Math.abs(sellers(o) - sellers(d)) / 50;
  return all.filter((o) => o.slug !== d.slug && o.board === d.board)
    .map((o) => ({ o, gap: apart(o) }))
    .sort((a, b) => a.gap - b.gap || a.o.slug.localeCompare(b.o.slug))
    .slice(0, want).map((x) => x.o);
}

/** Stops the build when new data makes a sentence on the page untrue. */
export function claim(holds: boolean, sentence: string): void {
  if (!holds) throw new Error(`The data no longer supports: "${sentence}". Rewrite that part of the page.`);
}
