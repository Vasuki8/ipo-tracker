import { describe, expect, it } from 'vitest';
import { became, date, dayMonth, made, noticeUrl, ordinal, pct, rupees } from '../src/lib/format';
import { BUY_POINTS, buyingLater, claim, median, summarise } from '../src/lib/stats';
import { offsets, position } from '../src/lib/swarm';
import type { Ipo } from '../src/lib/types';
import { thin, ticks } from '../src/lib/axis';
import { type Entry, find } from '../src/scripts/find';
import { type Filters, NONE, read, type Row, screen, write } from '../src/scripts/screen';
import { compare } from '../src/scripts/sort-table';

describe('stats', () => {
  it('takes the middle value, or the mean of the middle two', () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([4, 1, 2, 3])).toBe(2.5);
    expect(median([])).toBeNaN();
  });
  it('counts only IPOs that have the return', () => {
    const s = summarise([[10, 5], [-10, 5], [undefined, undefined], [5, 5], [40, 50]]);
    expect(s).toMatchObject({ n: 4, below: 1, beat: 1, beatPct: 25, belowPct: 25, median: 7.5 });
  });
  it('compares buying points over the same IPOs', () => {
    const ipos = [
      { r1y: 50, n1y: 10, buy0h1: -5, idx0h1: 10, buy365h1: 1, idx365h1: 0 },
      { r1y: 900, n1y: 10, buy0h1: 800, idx0h1: 10 }, // too recent for the last buying point
    ] as Partial<Ipo>[] as Ipo[];
    const rows = buyingLater(ipos, 1);
    expect(rows.map((r) => r.n)).toEqual([1, 1, 0, 0, 0, 1]);
    expect(rows[0]!.median).toBe(50);
    // Asked for the first two points only, the recent IPO counts too.
    expect(buyingLater(ipos, 1, BUY_POINTS.slice(0, 2)).map((r) => [r.key, r.n, r.median])).toEqual([['issue', 2, 475], ['0', 2, 397.5]]);
  });
  it('stops the build when a claim fails', () => {
    expect(() => claim(false, 'IPOs always win')).toThrow('IPOs always win');
    expect(() => claim(true, '')).not.toThrow();
  });
});

describe('format', () => {
  it('links each BSE notice to the address its date needs', () => {
    expect(noticeUrl('20260313-5')).toContain('DispNewNoticesCirculars.aspx?page=20260313-5');
    expect(noticeUrl('20260423-27')).toBe('https://www.bseindia.com/downloads/UploadDocs/Notices/20260423-27/20260423-27.pdf');
  });
  it('drops the year from a date', () => expect(dayMonth('2026-12-21')).toBe('21 Dec'));
  it('writes returns with a sign and a true minus', () => {
    expect([pct(16.4), pct(-3.42), pct(1204), pct(0.01), pct(-9.96), pct(undefined)])
      .toEqual(['+16%', '\u22123.4%', '+1,204%', '0%', '\u221210%', '–']);
  });
  it('never rounds a fall up to 100%', () => {
    expect([pct(-99.4), pct(-99.99), pct(-98.6)]).toEqual(['\u221299.4%', '\u221299.9%', '\u221299%']);
  });
  it('puts returns into sentences', () => {
    expect([made(16.4), made(-1.6), made(0)]).toEqual(['made 16%', 'lost 1.6%', 'broke even']);
  });
  it('groups rupees the Indian way', () => {
    expect(rupees(1234567.5)).toBe('₹12,34,567.5');
    expect(became(-98.6)).toBe('₹1.4');
    expect(became(266)).toBe('₹366');
  });
  it('writes dates and ranks', () => {
    expect(date('2021-07-23')).toBe('23 Jul 2021');
    expect([1, 2, 3, 4, 11, 12, 13, 21, 112].map(ordinal))
      .toEqual(['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '112th']);
  });
});

describe('swarm', () => {
  it('puts a halving as far from the issue price as a doubling', () => {
    expect(position(0) - position(-50)).toBeCloseTo(position(100) - position(0));
    expect(position(-99.9)).toBe(0);
    expect(position(99999)).toBe(1);
  });
  it('keeps dots apart when there is room, and inside the limit when there is not', () => {
    const along = Array.from({ length: 30 }, (_, i) => (i % 5) * 3);
    const x = offsets(along, 8, 200);
    for (let i = 0; i < 30; i++)
      for (let j = 0; j < i; j++) expect(Math.hypot(x[i]! - x[j]!, along[i]! - along[j]!)).toBeGreaterThanOrEqual(8 - 1e-9);
    expect(Math.max(...offsets(along, 8, 12).map(Math.abs))).toBeLessThanOrEqual(12);
  });
});

describe('finding companies', () => {
  const list: Entry[] = [
    ['zomato', 'Zomato', 'Eternal', 2021, 'ETERNAL'],
    ['larsen-and-toubro-infotech', 'Larsen & Toubro Infotech', 'LTM', 2016, 'LTM'],
    ['tata-technologies', 'Tata Technologies', '', 2023, 'TATATECH'],
    ['v-r-films-and-studios', 'V R Films & Studios', '', 2019, ''],
  ];
  const slugs = (q: string) => find(list, q, 5).map((e) => e[0]);
  it('matches old names, new names, symbols and word starts', () => {
    expect(slugs('eternal')).toEqual(['zomato']);
    expect(slugs('zom')).toEqual(['zomato']);
    expect(slugs('larsen and t')).toEqual(['larsen-and-toubro-infotech']);
    expect(slugs('tatatech')).toEqual(['tata-technologies']);
    expect(slugs('techno')).toEqual(['tata-technologies']);
    expect(slugs('vr films')).toEqual(['v-r-films-and-studios']);
    expect(slugs('omato')).toEqual([]);
    expect(slugs('  ')).toEqual([]);
  });
});

describe('screener', () => {
  const row = (name: string, listed: string, board: 'main' | 'sme', r1y: number | null, n1y: number | null, stopped: 0 | 1 = 0): Row =>
    [name, name, '', '', board, 'NSE', listed, 100, 0, r1y, n1y, null, null, null, null, null, null, r1y, n1y, stopped];
  const rows = [row('A', '2012-05-01', 'main', 120, 10), row('B', '2015-05-01', 'sme', -60, 5, 1), row('C', '2020-05-01', 'main', 5, 5), row('D', '2024-05-01', 'sme', null, null)];
  const names = (f: Partial<Filters>) => screen(rows, { ...NONE, ...f }).map((r) => r[1]);
  it('filters', () => {
    expect(names({})).toEqual(['A', 'B', 'C', 'D']);
    expect(names({ board: 'sme' })).toEqual(['B', 'D']);
    expect(names({ from: '2015', to: '2020' })).toEqual(['B', 'C']);
    expect(names({ result: 'ahead' })).toEqual(['A']);
    expect(names({ result: 'behind' })).toEqual(['B', 'C']);
    expect(names({ result: 'halved' })).toEqual(['B']);
    expect(names({ result: 'stopped' })).toEqual(['B']);
    expect(names({ result: 'doubled', over: '3y' })).toEqual([]);
  });
  it('keeps the filters in the address and ignores rubbish there', () => {
    const f: Filters = { q: 'a b', board: 'sme', from: '2012', to: '', result: 'ahead', over: '5y' };
    expect(read(new URLSearchParams(write(f)))).toEqual(f);
    expect(write(NONE)).toBe('');
    expect(read(new URLSearchParams('board=x&from=19&over=toString&result=<b>'))).toEqual(NONE);
  });
  it('sorts blanks last both ways', () => {
    const by = (d: 'ascending' | 'descending') => [3, undefined, 1, 2].sort((a, b) => compare(a, b, d));
    // Array.sort puts undefined last by itself, so check the comparison too
    expect(by('ascending').slice(0, 3)).toEqual([1, 2, 3]);
    expect([compare(undefined, 1, 'ascending'), compare(undefined, 1, 'descending')]).toEqual([1, 1]);
    expect(compare('Item 9', 'item 10', 'ascending')).toBeLessThan(0);
  });
});

describe('axis', () => {
  it('covers the largest value with round steps', () => {
    expect(ticks(366)).toEqual([0, 100, 200, 300, 400]);
    expect(ticks(130)).toEqual([0, 50, 100, 150]);
  });
  it('keeps the peaks when it drops points', () => {
    const v = Array.from({ length: 1000 }, (_, i) => (i === 511 ? 99 : i === 700 ? -5 : i % 3));
    const keep = thin(v, 100);
    expect(keep.length).toBeLessThanOrEqual(104);
    expect(keep).toEqual(expect.arrayContaining([0, 511, 700, 999]));
  });
});
