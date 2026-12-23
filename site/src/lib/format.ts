const MINUS = '\u2212';
const inr = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });
const whole = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 });
const day = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const longDay = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

export const num = (x: number): string => whole.format(x);
export const rupees = (x: number): string => `₹${inr.format(x)}`;
export const date = (iso: string): string => day.format(new Date(`${iso}T00:00:00Z`));
export const longDate = (iso: string): string => longDay.format(new Date(`${iso}T00:00:00Z`));

/** 21 Dec */
export const dayMonth = (iso: string): string => date(iso).replace(/ \d{4}$/, '');

/** +16%, −3.4%, +1,204%. One decimal below 10. */
export function pct(x: number | undefined): string {
  if (x === undefined || Number.isNaN(x)) return '–';
  const size = Math.abs(x);
  // Nothing traded is worth exactly nothing, so don't round a fall up to 100%.
  const text = size < 9.95 || (x < 0 && size > 99) ? Math.min(size, x < 0 ? 99.9 : size).toFixed(1) : whole.format(size);
  if (Number(text) === 0) return '0%';
  return `${x < 0 ? MINUS : '+'}${text}%`;
}
/** For sentences: "made 16%", "lost 1.6%". */
export const made = (x: number): string => {
  const text = pct(x);
  return text === '0%' ? 'broke even' : `${x < 0 ? 'lost' : 'made'} ${text.slice(1)}`;
};
/** What ₹100 became. */
export const became = (ret: number): string => {
  const x = 100 + ret;
  return x < 10 ? `₹${x.toFixed(1).replace(/\.0$/, '')}` : `₹${whole.format(x)}`;
};
export const share = (x: number): string => `${Math.round(x)}%`;
export const plural = (n: number, one: string, many = `${one}s`): string => `${num(n)} ${n === 1 ? one : many}`;
export const ordinal = (n: number): string => {
  const tail = n % 100 >= 11 && n % 100 <= 13 ? 'th' : (['th', 'st', 'nd', 'rd'][n % 10] ?? 'th');
  return `${num(n)}${tail}`;
};
/** BSE's notices are PDFs at a new address since 14 March 2026; the old address has nothing after that. */
export const noticeUrl = (id: string): string =>
  id >= '20260314'
    ? `https://www.bseindia.com/downloads/UploadDocs/Notices/${id}/${id}.pdf`
    : `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=${id}`;
