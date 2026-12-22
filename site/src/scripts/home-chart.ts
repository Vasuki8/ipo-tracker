/** The home page chart: one mark per IPO, laid out in columns (wide) or rows (narrow). */
import { offsets, position } from '../lib/swarm';
import type { Horizon } from '../lib/types';

export const PERIODS = ['30d', '1y', '3y', '5y', '10y'] as const satisfies readonly Horizon[];
/** slug, name, listing year, then return and Nifty 500 return for each period (null: too recent) */
export type Dot = [slug: string, name: string, year: number, ...values: (number | null)[]];

export const WIDE = { w: 1080, h: 500, left: 84, top: 12, bottom: 56, size: 8 };
export const NARROW = { w: 380, left: 44, right: 40, top: 28, size: 6.5, row: 47 };

export interface Spot { x: number; y: number; ahead: boolean }

export const value = (d: Dot, p: number) => d[3 + p * 2] as number | null;
export const index = (d: Dot, p: number) => d[4 + p * 2] as number | null;

/** Where each mark goes for one period; null for IPOs too recent to have that return. */
export function place(dots: Dot[], years: number[], p: number, wide: boolean): (Spot | null)[] {
  const out: (Spot | null)[] = dots.map(() => null);
  years.forEach((year, k) => {
    const at = dots.map((_, i) => i).filter((i) => dots[i]![2] === year && value(dots[i]!, p) !== null);
    if (wide) {
      const colW = (WIDE.w - WIDE.left) / years.length;
      const plot = WIDE.h - WIDE.top - WIDE.bottom;
      const ys = at.map((i) => WIDE.top + plot * (1 - position(value(dots[i]!, p)!)));
      const dx = offsets(ys, WIDE.size + 0.6, colW / 2 - WIDE.size / 2 - 1);
      at.forEach((i, n) => { out[i] = { x: WIDE.left + colW * (k + 0.5) + dx[n]!, y: ys[n]!, ahead: value(dots[i]!, p)! > index(dots[i]!, p)! }; });
    } else {
      const plot = NARROW.w - NARROW.left - NARROW.right;
      const xs = at.map((i) => NARROW.left + plot * position(value(dots[i]!, p)!));
      const dy = offsets(xs, NARROW.size + 0.4, NARROW.row / 2 - NARROW.size / 2 - 0.5);
      at.forEach((i, n) => { out[i] = { x: xs[n]!, y: NARROW.top + NARROW.row * (k + 0.5) + dy[n]!, ahead: value(dots[i]!, p)! > index(dots[i]!, p)! }; });
    }
  });
  return out;
}

/** "34%", or "2 of 5" where a percentage would overstate a handful of IPOs. */
export function beatLabel(dots: Dot[], year: number, p: number): string {
  const known = dots.filter((d) => d[2] === year && value(d, p) !== null);
  if (!known.length) return '';
  const beat = known.filter((d) => value(d, p)! > index(d, p)!).length;
  return known.length < 10 ? `${beat} of ${known.length}` : `${Math.round((beat / known.length) * 100)}%`;
}
