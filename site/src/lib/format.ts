const inr = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });
const whole = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 });
// Listing dates are calendar dates, so they are read and written in UTC and never shift with the reader's clock.
const in_ = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-IN', { ...o, timeZone: 'UTC' });
const day = in_({ day: 'numeric', month: 'short', year: 'numeric' });
const longDay = in_({ day: 'numeric', month: 'long', year: 'numeric' });
const longMonth = in_({ month: 'long', year: 'numeric' });
const shortMonth = in_({ month: 'short' });
const at = (iso: string) => new Date(`${iso.length === 7 ? `${iso}-01` : iso}T00:00:00Z`);

export const num = (x: number): string => whole.format(x);
export const rupees = (x: number): string => `₹${inr.format(x)}`;
export const date = (iso: string): string => day.format(at(iso));
export const longDate = (iso: string): string => longDay.format(at(iso));
/** November 2026 */
export const month = (iso: string): string => longMonth.format(at(iso));
/** Nov */
export const monthShort = (iso: string): string => shortMonth.format(at(iso));
/** 21 Dec */
export const dayMonth = (iso: string): string => date(iso).replace(/ \d{4}$/, '');

/** 1,900 crore; 54.8 crore; 1.9 lakh crore. The unit is always written out. */
export function crore(x: number): string {
  if (x >= 99_950) return `₹${(x / 100_000).toFixed(2).replace(/\.?0+$/, '')} lakh crore`;
  return `₹${x < 100 ? inr.format(Number(x.toFixed(1))) : whole.format(x)} crore`;
}
/** Under ₹500 crore; ₹500 to 1,000 crore; ₹3,000 crore or more */
export const band = (from: number, to: number): string =>
  from === 0 ? `Under ${crore(to)}` : to === Infinity ? `${crore(from)} or more` : `₹${num(from)} to ${num(to)} crore`;
/** For table cells under a "₹ crore" heading */
export const croreCell = (x: number): string => (x < 100 ? inr.format(Number(x.toFixed(1))) : whole.format(x));

/** 104, 5.7, 1.02: how many times over. */
const over = (x: number) => (x < 2 ? x.toFixed(2) : x < 9.95 ? x.toFixed(1) : whole.format(x));
/** 104×, 5.7×, 1.02×. A shortfall must never round up to fully subscribed. */
export function times(x: number | undefined): string {
  if (x === undefined) return '–';
  if (x < 1) return `${(Math.floor(x * 100) / 100).toFixed(2)}×`;
  return `${over(x)}×`;
}
/** Whole percent, but never 0% for something or 100% for not quite all. */
export function share(x: number): string {
  if (x > 0 && x < 1) return 'under 1%';
  if (x > 99 && x < 100) return 'over 99%';
  return `${Math.round(x)}%`;
}
export const plural = (n: number, one: string, many = `${one}s`): string => `${num(n)} ${n === 1 ? one : many}`;
export const ordinal = (n: number): string => {
  const tail = n % 100 >= 11 && n % 100 <= 13 ? 'th' : (['th', 'st', 'nd', 'rd'][n % 10] ?? 'th');
  return `${num(n)}${tail}`;
};
/** "A, B and C" */
export const list = (items: string[]): string =>
  items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} and ${items.at(-1)}`;
