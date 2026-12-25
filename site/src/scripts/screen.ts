/** Filtering for the list of all IPOs. No page access here, so it can be tested. */
import { crore, num, share, times } from '../lib/format';
import { median } from '../lib/stats';
import { matches } from './find';

/** Money is in ₹ crore */
export type Row = [slug: string, name: string, board: 'main' | 'sme', listed: string, doubt: 0 | 1, issue: number, fresh: number, sale: number, times: number | null];
export const total = (r: Row): number => r[6] + r[7];
export const sold = (r: Row): number => (r[7] / total(r)) * 100;

export interface Filters {
  q: string;
  board: '' | 'main' | 'sme';
  year: string;
  size: '' | keyof typeof SIZES;
  /** Where the money went */
  money: '' | 'company' | 'mixed' | 'most' | 'sellers';
  /** Times subscribed */
  bids: '' | keyof typeof BIDS;
}
/** From, and up to but not including */
export const SIZES = { s: [0, 50], m: [50, 500], l: [500, 3000], xl: [3000, Infinity] } as const;
export const BIDS = { low: [0, 2], mid: [2, 10], high: [10, 100], top: [100, Infinity] } as const;
export const NONE: Filters = { q: '', board: '', year: '', size: '', money: '', bids: '' };

export function read(params: URLSearchParams): Filters {
  const pick = <T extends string>(key: string, allowed: readonly T[]): T | '' =>
    (allowed as readonly string[]).includes(params.get(key) ?? '') ? (params.get(key) as T) : '';
  return {
    q: (params.get('q') ?? '').slice(0, 80),
    board: pick('board', ['main', 'sme']),
    year: /^20\d\d$/.test(params.get('year') ?? '') ? params.get('year')! : '',
    size: pick('size', Object.keys(SIZES) as (keyof typeof SIZES)[]),
    money: pick('money', ['company', 'mixed', 'most', 'sellers']),
    bids: pick('bids', Object.keys(BIDS) as (keyof typeof BIDS)[]),
  };
}

export function write(f: Filters): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v) p.set(k, v);
  const s = p.toString();
  return s ? `?${s}` : '';
}

const within = (x: number, [from, to]: readonly [number, number]) => x >= from && x < to;

export function screen(rows: Row[], f: Filters): Row[] {
  return rows.filter((r) => {
    if (f.board && r[2] !== f.board) return false;
    if (f.year && !r[3].startsWith(f.year)) return false;
    if (f.q.trim() && !matches(f.q, r[1])) return false;
    if (f.size && !within(total(r), SIZES[f.size])) return false;
    if (f.bids && (r[8] === null || !within(r[8], BIDS[f.bids]))) return false;
    if (!f.money) return true;
    return { company: r[7] === 0, mixed: r[6] > 0 && r[7] > 0, most: sold(r) > 50, sellers: r[6] === 0 }[f.money];
  });
}

/** What the list adds up to: the count, shown in bold, and the rest of the sentence */
export function describe(rows: Row[]): [string, string] {
  if (rows.length === 0) return ['0 IPOs', '. Try a shorter name or fewer filters.'];
  const raised = rows.reduce((t, r) => t + total(r), 0);
  const sale = rows.reduce((t, r) => t + r[7], 0);
  const typical = rows.length > 2 ? ` The typical one was subscribed ${times(median(rows.flatMap((r) => r[8] ?? [])))}.` : '';
  return [rows.length === 1 ? '1 IPO' : `${num(rows.length)} IPOs`, ` raised ${crore(raised)}. ${share((sale / raised) * 100)} went to selling shareholders.${typical}`];
}
