import type { Horizon, Ipo } from './types';

export const HORIZONS: { key: Horizon; label: string }[] = [
  { key: '30d', label: '1 month' },
  { key: '1y', label: '1 year' },
  { key: '3y', label: '3 years' },
  { key: '5y', label: '5 years' },
  { key: '10y', label: '10 years' },
];

export const BUY_POINTS = [
  { key: 'issue', label: 'Issue price' },
  { key: '0', label: 'First day’s close' },
  { key: '30', label: '1 month later' },
  { key: '90', label: '3 months later' },
  { key: '180', label: '6 months later' },
  { key: '365', label: '1 year later' },
] as const;
export type BuyPoint = (typeof BUY_POINTS)[number]['key'];

export function median(values: number[]): number {
  if (!values.length) return NaN;
  const s = [...values].sort((a, b) => a - b);
  const mid = s.length >> 1;
  return s.length % 2 ? s[mid]! : (s[mid - 1]! + s[mid]!) / 2;
}

export interface Summary {
  /** IPOs old enough to have this return */
  n: number;
  median: number;
  medianIndex: number;
  /** How many ended below the price paid */
  below: number;
  /** How many did better than the Nifty 500 over the same days */
  beat: number;
  belowPct: number;
  beatPct: number;
}

export function summarise(pairs: [ret: number | undefined, index: number | undefined][]): Summary {
  const known = pairs.filter((p): p is [number, number] => p[0] !== undefined && p[1] !== undefined);
  const n = known.length;
  const below = known.filter(([r]) => r < 0).length;
  const beat = known.filter(([r, i]) => r > i).length;
  return {
    n, below, beat,
    median: median(known.map(([r]) => r)),
    medianIndex: median(known.map(([, i]) => i)),
    belowPct: (below / n) * 100,
    beatPct: (beat / n) * 100,
  };
}

export const horizon = (ipos: Ipo[], h: Horizon): Summary => summarise(ipos.map((d) => [d[`r${h}`], d[`n${h}`]]));

/** Buying points over the same IPOs: those with a result for the latest point asked for. */
export function buyingLater(ipos: Ipo[], hold: 1 | 3, points: readonly (typeof BUY_POINTS)[number][] = BUY_POINTS) {
  const last = points.at(-1)!.key;
  const same = ipos.filter((d) => d[`buy${Number(last)}h${hold}`] !== undefined);
  return points.map(({ key, label }) => ({
    key, label,
    ...summarise(same.map((d) => (key === 'issue'
      ? [d[`r${hold}y`], d[`n${hold}y`]]
      : [d[`buy${Number(key)}h${hold}`], d[`idx${Number(key)}h${hold}`]]))),
  }));
}

/** Stops the build when new data makes a sentence on the page untrue. */
export function claim(holds: boolean, sentence: string): void {
  if (!holds) throw new Error(`The data no longer supports: "${sentence}". Rewrite that part of the page.`);
}
