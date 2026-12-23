import { crore, dayMonth, num } from './format';
import type { Offer } from './types';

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

const part = (amount: number | undefined, shares: number | undefined) =>
  (amount !== undefined ? crore(amount) : shares !== undefined ? `${num(shares)} shares` : undefined);

/** What is on sale: new shares, existing shares, or both, in money where the prospectus gives it. */
export function onSale(o: Offer): { fresh?: string; sale?: string } {
  const [fresh, sale] = [part(o.fresh, o.freshShares), part(o.sale, o.saleShares)];
  return {
    ...(o.kind !== 'sale' && o.kind && { fresh: fresh ?? 'amount not given' }),
    ...(o.kind !== 'fresh' && o.kind && { sale: sale ?? 'amount not given' }),
  };
}
