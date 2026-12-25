import { crore, dayMonth, num, rupees } from './format';
import type { Band, Offer } from './types';

/** Today's date in India, wherever the page is read. */
export const today = (now = new Date()): string => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(now);

export type Status = 'open' | 'soon' | 'closed';
type Dates = Pick<Offer, 'opens' | 'closes'>;
export const status = (o: Dates, on: string): Status => (on < o.opens ? 'soon' : on <= o.closes ? 'open' : 'closed');

const next = (iso: string) => new Date(Date.parse(iso) + 864e5).toISOString().slice(0, 10);

/** "Open until 24 Dec", "Closes today", "Opens on 28 Dec", "Closed on 21 Dec" */
export function when(o: Dates, on: string): string {
  switch (status(o, on)) {
    case 'soon': return o.opens === next(on) ? 'Opens tomorrow' : `Opens on ${dayMonth(o.opens)}`;
    case 'open': return o.closes === on ? 'Closes today' : o.closes === next(on) ? 'Closes tomorrow' : `Open until ${dayMonth(o.closes)}`;
    case 'closed': return o.closes < on && next(o.closes) === on ? 'Closed yesterday' : `Closed on ${dayMonth(o.closes)}`;
  }
}

/** "₹100 to ₹106" */
export const priceBand = (b: Band): string => `${rupees(b.low)} to ${rupees(b.high)}`;
/** What the smallest bid costs at the top of the band */
export const lotCost = (b: Band): string | undefined => (b.lot === undefined ? undefined : `₹${num(b.lot * b.high)}`);

/** New and existing shares in ₹ crore. Where the prospectus only counts shares, that is at the top of the price band. */
export function worth(o: Offer): { fresh?: number; sale?: number } {
  const money = (amount?: number, shares?: number) => amount ?? (shares !== undefined && o.band ? (shares * o.band.high) / 1e7 : undefined);
  return { fresh: money(o.fresh, o.freshShares), sale: money(o.sale, o.saleShares) };
}

/** What is on sale: new shares, existing shares, or both, in money where we know it. */
export function onSale(o: Offer): { fresh?: string; sale?: string } {
  const at = worth(o);
  const part = (given?: number, money?: number, shares?: number) =>
    (given !== undefined ? crore(given) : money !== undefined ? `about ${crore(money)}` : shares !== undefined ? `${num(shares)} shares` : undefined);
  const [fresh, sale] = [part(o.fresh, at.fresh, o.freshShares), part(o.sale, at.sale, o.saleShares)];
  return {
    ...(o.kind !== 'sale' && o.kind && { fresh: fresh ?? 'amount not given' }),
    ...(o.kind !== 'fresh' && o.kind && { sale: sale ?? 'amount not given' }),
  };
}
