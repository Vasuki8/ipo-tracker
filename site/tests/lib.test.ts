import { describe, expect, it } from 'vitest';
import { ticks } from '../src/lib/axis';
import { csv } from '../src/lib/csv';
import { band, crore, date, dayMonth, list, month, ordinal, rupees, share, times } from '../src/lib/format';
import { allYears, countYear, fyName, fyOf } from '../src/lib/history';
import { lotCost, onSale, priceBand, status, today, when, worth } from '../src/lib/offers';
import { bySize, claim, median, rank, sellers, setAside, similar, summarise } from '../src/lib/stats';
import type { Ipo, Offer } from '../src/lib/types';
import { type Entry, find } from '../src/scripts/find';
import { describe as sumUp, type Filters, NONE, read, type Row, screen, write } from '../src/scripts/screen';
import { compare } from '../src/scripts/sort-table';

const ipo = (over: Partial<Ipo> = {}): Ipo => {
  const d = { slug: 'a', name: 'A', listed: '2026-10-28', board: 'Mainboard', issue: 100, face: 10, fresh: 60, ofs: 40, total: 100, times: 5, source: 'https://example.test/', ...over } as Ipo;
  return { ...d, total: over.total ?? d.fresh + d.ofs };
};

describe('financial years', () => {
  it('starts in April', () => {
    expect([fyOf('2026-03-31'), fyOf('2026-04-01'), fyOf('2026-12')]).toEqual([2025, 2026, 2026]);
    expect([fyName(1995), fyName(1999), fyName(2008), fyName(2025)]).toEqual(['1995–96', '1999–2000', '2008–09', '2025–26']);
  });
  it('adds later years to the Handbook’s and says when one is not over', () => {
    const list = [ipo({ listed: '2026-03-31' }), ipo({ listed: '2026-04-01' }), ipo({ listed: '2026-05-02', board: 'SME', fresh: 5, ofs: 0 })];
    const old = { fy: 2025, all: { n: 9, raised: 900 }, source: '2025' };
    const all = allYears([old], list, ['2026-02', '2026-03', '2026-04', '2026-05']);
    expect(all).toEqual([old, { fy: 2026, all: { n: 2, raised: 105 }, mainboard: { n: 1, raised: 100 }, sme: { n: 1, raised: 5 }, only: ['2026-04', '2026-05'] }]);
    const months = Array.from({ length: 12 }, (_, i) => `${2026 + Number(i > 8)}-${String(((i + 3) % 12) + 1).padStart(2, '0')}`);
    expect(countYear(2026, list, months).only).toBeUndefined();
  });
});

describe('stats', () => {
  it('takes the middle value, or the mean of the middle two', () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([4, 1, 2, 3])).toBe(2.5);
    expect(median([])).toBeNaN();
  });
  it('adds up money, not percentages', () => {
    const s = summarise([ipo({ fresh: 0, ofs: 900 }), ipo({ fresh: 100, ofs: 0 }), ipo({ fresh: 100, ofs: 0, times: undefined })]);
    expect(s).toMatchObject({ n: 3, raised: 1100, fresh: 200, ofs: 900, size: 100, times: 5 });
    expect(s.sellers).toBeCloseTo(81.8, 1);
  });
  it('puts each IPO in one band of size, by its lower edge', () => {
    const bands = bySize([ipo({ fresh: 499, ofs: 0 }), ipo({ fresh: 500, ofs: 0, times: 2 }), ipo({ fresh: 999, ofs: 0, times: 4 }), ipo({ fresh: 1000, ofs: 0 })], [0, 500, 1000, Infinity]);
    expect(bands.map((b) => [b.from, b.to, b.n])).toEqual([[0, 500, 1], [500, 1000, 2], [1000, Infinity, 1]]);
    expect(bands[1]!.times).toBe(3);
    expect(bands.map((b) => band(b.from, b.to))).toEqual(['Under ₹500 crore', '₹500 to 1,000 crore', '₹1,000 crore or more']);
  });
  it('splits one IPO', () => {
    expect([sellers({ fresh: 0, ofs: 5 }), sellers({ fresh: 5, ofs: 0 }), sellers({ fresh: 60, ofs: 40 })]).toEqual([100, 0, 40]);
    expect(setAside(ipo({ qib: 50, nii: 15, rii: 35 }))).toEqual({ qib: 50, nii: 15, rii: 35 });
    expect(setAside(ipo())).toBeUndefined();
  });
  it('ranks from the highest, and equal values share a place', () => expect([9, 7, 7, 1].map((v) => rank(v, [9, 7, 7, 1]))).toEqual([1, 2, 2, 4]));
  it('finds IPOs near in size and in where the money went, on the same board', () => {
    const all = [ipo(), ipo({ slug: 'near', fresh: 55, ofs: 45 }), ipo({ slug: 'big', fresh: 6000, ofs: 4000 }), ipo({ slug: 'sale', fresh: 0, ofs: 100 }), ipo({ slug: 'sme', board: 'SME' })];
    expect(similar(all[0]!, all).map((d) => d.slug)).toEqual(['near', 'sale', 'big']);
  });
  it('stops the build when a claim fails', () => {
    expect(() => claim(false, 'IPOs always win')).toThrow('IPOs always win');
    expect(() => claim(true, '')).not.toThrow();
  });
});

describe('format', () => {
  it('writes money the Indian way, with its unit', () => {
    expect([crore(9.42), crore(54.84), crore(1900), crore(30187.65), crore(438731)]).toEqual(['₹9.4 crore', '₹54.8 crore', '₹1,900 crore', '₹30,188 crore', '₹4.39 lakh crore']);
    expect(rupees(1234567.5)).toBe('₹12,34,567.5');
  });
  it('never rounds a shortfall up to fully subscribed', () => {
    expect([times(0.999), times(1.0043), times(5.74), times(9.95), times(22.2), times(2186.3), times(undefined)]).toEqual(['0.99×', '1.00×', '5.7×', '10×', '22×', '2,186×', '–']);
  });
  it('never calls a little nothing, or nearly all everything', () => expect([share(0), share(0.4), share(59.6), share(99.7), share(100)]).toEqual(['0%', 'under 1%', '60%', 'over 99%', '100%']));
  it('writes dates, places and lists', () => {
    expect([date('2026-10-28'), dayMonth('2026-12-21'), month('2026-11')]).toEqual(['28 Oct 2026', '21 Dec', 'November 2026']);
    expect([1, 2, 3, 4, 11, 12, 13, 21, 112].map(ordinal)).toEqual(['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '112th']);
    expect([list(['A']), list(['A', 'B']), list(['A', 'B', 'C'])]).toEqual(['A', 'A and B', 'A, B and C']);
  });
});

describe('open and upcoming IPOs', () => {
  const o = { opens: '2026-12-28', closes: '2026-12-30' };
  it('uses the date in India, wherever the reader is', () => {
    expect(today(new Date('2026-12-27T18:29:00Z'))).toBe('2026-12-27');
    expect(today(new Date('2026-12-27T18:31:00Z'))).toBe('2026-12-28');
  });
  it('is open on its first and last day', () => {
    expect(['2026-12-27', '2026-12-28', '2026-12-30', '2026-12-31'].map((d) => status(o, d))).toEqual(['soon', 'open', 'open', 'closed']);
  });
  it('says so in words', () => {
    expect(['2026-12-24', '2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31', '2027-01-02'].map((d) => when(o, d)))
      .toEqual(['Opens on 28 Dec', 'Opens tomorrow', 'Open until 30 Dec', 'Closes tomorrow', 'Closes today', 'Closed yesterday', 'Closed on 30 Dec']);
  });
  it('gives money where the prospectus does, shares where it doesn’t', () => {
    const offer = (x: Partial<Offer>) => onSale({ slug: 'a', name: 'A', filed: '', page: '', leads: [], ...o, ...x });
    expect(offer({ kind: 'both', fresh: 300, saleShares: 12736000 })).toEqual({ fresh: '₹300 crore', sale: '1,27,36,000 shares' });
    expect(offer({ kind: 'fresh', fresh: 550 })).toEqual({ fresh: '₹550 crore' });
    expect(offer({ kind: 'sale' })).toEqual({ sale: 'amount not given' });
    expect(offer({})).toEqual({});
  });
  it('counts shares at the top of the price band once there is one', () => {
    const band = { low: 100, high: 106, lot: 141, from: [] };
    const oswal: Offer = { slug: 'a', name: 'A', filed: '', page: '', leads: [], ...o, kind: 'both', fresh: 300, saleShares: 12736000, band };
    expect(worth(oswal).sale).toBeCloseTo(135, 1);
    expect(worth({ ...oswal, band: undefined })).toEqual({ fresh: 300, sale: undefined });
    expect(onSale(oswal)).toEqual({ fresh: '₹300 crore', sale: 'about ₹135 crore' });
    expect([priceBand(band), lotCost(band), lotCost({ ...band, lot: undefined })]).toEqual(['₹100 to ₹106', '₹14,946', undefined]);
  });
});

describe('finding companies', () => {
  const entries: Entry[] = [['oravel-stays', 'Oravel Stays', ''], ['larsen-and-toubro-infotech', 'Larsen & Toubro Infotech', ''], ['tata-technologies', 'Tata Technologies', ''], ['v-r-films', 'V R Films & Studios', '']];
  const slugs = (q: string) => find(entries, q, 5).map((e) => e[0]);
  it('matches the start of any word', () => {
    expect(slugs('larsen and t')).toEqual(['larsen-and-toubro-infotech']);
    expect(slugs('techno')).toEqual(['tata-technologies']);
    expect(slugs('vr films')).toEqual(['v-r-films']);
    expect(slugs('ravel')).toEqual([]);
    expect(slugs('  ')).toEqual([]);
  });
});

describe('screener', () => {
  const row = (name: string, listed: string, board: 'main' | 'sme', fresh: number, sale: number, t: number | null): Row => [name, name, board, listed, 0, 100, fresh, sale, t];
  const rows = [row('A', '2024-10-22', 'main', 0, 27857, 2.4), row('B', '2025-05-01', 'sme', 40, 0, 150), row('C', '2025-06-01', 'main', 200, 300, 9.99), row('D', '2026-05-01', 'sme', 45, 5, null)];
  const names = (f: Partial<Filters>) => screen(rows, { ...NONE, ...f }).map((r) => r[1]).join('');
  it('filters', () => {
    expect(names({})).toBe('ABCD');
    expect([names({ board: 'sme' }), names({ year: '2025' }), names({ q: 'c' })]).toEqual(['BD', 'BC', 'C']);
    expect([names({ size: 's' }), names({ size: 'm' }), names({ size: 'l' }), names({ size: 'xl' })]).toEqual(['B', 'D', 'C', 'A']);
    expect([names({ money: 'company' }), names({ money: 'mixed' }), names({ money: 'most' }), names({ money: 'sellers' })]).toEqual(['B', 'CD', 'AC', 'A']);
    expect([names({ bids: 'low' }), names({ bids: 'mid' }), names({ bids: 'high' }), names({ bids: 'top' })]).toEqual(['', 'AC', '', 'B']);
  });
  it('keeps the filters in the address and ignores rubbish there', () => {
    const f: Filters = { q: 'a b', board: 'sme', year: '2025', size: 'xl', money: 'most', bids: 'top' };
    expect(read(new URLSearchParams(write(f)))).toEqual(f);
    expect(write(NONE)).toBe('');
    expect(read(new URLSearchParams('board=x&year=19&size=toString&money=<b>'))).toEqual(NONE);
  });
  it('sums up what is shown', () => {
    expect(sumUp(rows)).toEqual(['4 IPOs', ' raised ₹28,447 crore. 99% went to selling shareholders. The typical one was subscribed 10×.']);
    expect(sumUp(rows.slice(1, 2))).toEqual(['1 IPO', ' raised ₹40 crore. 0% went to selling shareholders.']);
    expect(sumUp([])).toEqual(['0 IPOs', '. Try a shorter name or fewer filters.']);
  });
  it('sorts blanks last both ways', () => {
    expect([compare(undefined, 1, 'ascending'), compare(undefined, 1, 'descending')]).toEqual([1, 1]);
    expect(compare('Item 9', 'item 10', 'ascending')).toBeLessThan(0);
  });
});

describe('the download', () => {
  it('quotes commas, leaves blanks blank, and never starts a formula', () => {
    const lines = csv([ipo({ name: 'B, "C" Foods', times: undefined }), ipo({ name: '=SUM(A1)', listed: '2025-01-01', listedDoubt: true })]).split('\r\n');
    expect(lines[0]).toMatch(/^company,listed,board/);
    expect(lines[1]).toBe('"B, ""C"" Foods",2026-10-28,Mainboard,,100,10,,100,60,40,,,,,,SEBI Bulletin,https://example.test/');
    expect(lines[2]).toMatch(/^'=SUM\(A1\),2025-01,/);
  });
});

describe('axis', () => {
  it('covers the largest value with round steps', () => {
    expect(ticks(45793)).toEqual([0, 20000, 40000, 60000]);
    expect(ticks(130)).toEqual([0, 50, 100, 150]);
  });
});
