/** Filtering for the list of all IPOs. No page access here, so it can be tested. */
import { matches } from './find';

type N = number | null;
export type Row = [
  slug: string, name: string, nameNow: string, symbol: string, board: 'main' | 'sme', exchange: string, listed: string,
  issue: number, gain: N, r1y: N, n1y: N, r3y: N, n3y: N, r5y: N, n5y: N, r10y: N, n10y: N, rNow: N, nNow: N, stopped: 0 | 1,
];
/** Column of each period's return; the Nifty 500 is the next one. */
export const PERIOD = { '1y': 9, '3y': 11, '5y': 13, '10y': 15, now: 17 } as const;
export type Period = keyof typeof PERIOD;

export interface Filters {
  q: string;
  board: '' | 'main' | 'sme';
  from: string;
  to: string;
  /** Did it beat the Nifty 500 … */
  result: '' | 'ahead' | 'behind' | 'doubled' | 'halved' | 'stopped';
  /** … over this period */
  over: Period;
}
export const NONE: Filters = { q: '', board: '', from: '', to: '', result: '', over: '1y' };

export function read(params: URLSearchParams): Filters {
  const pick = <T extends string>(key: string, allowed: readonly T[], other: T): T =>
    (allowed as readonly string[]).includes(params.get(key) ?? '') ? (params.get(key) as T) : other;
  const year = (key: string) => (/^20\d\d$/.test(params.get(key) ?? '') ? params.get(key)! : '');
  return {
    q: (params.get('q') ?? '').slice(0, 80),
    board: pick('board', ['main', 'sme'], ''),
    from: year('from'), to: year('to'),
    result: pick('result', ['ahead', 'behind', 'doubled', 'halved', 'stopped'], ''),
    over: pick('over', Object.keys(PERIOD) as Period[], '1y'),
  };
}

export function write(f: Filters): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v && v !== NONE[k as keyof Filters]) p.set(k, v);
  const s = p.toString();
  return s ? `?${s}` : '';
}

export function screen(rows: Row[], f: Filters): Row[] {
  const at = PERIOD[f.over];
  return rows.filter((r) => {
    if (f.board && r[4] !== f.board) return false;
    const year = r[6].slice(0, 4);
    if (f.from && year < f.from || f.to && year > f.to) return false;
    if (f.q.trim() && !matches(f.q, `${r[1]} ${r[2]}`, r[3])) return false;
    if (!f.result) return true;
    if (f.result === 'stopped') return r[19] === 1;
    const [ret, index] = [r[at] as N, r[at + 1] as N];
    if (ret === null || index === null) return false;
    return { ahead: ret > index, behind: ret <= index, doubled: ret >= 100, halved: ret <= -50 }[f.result];
  });
}
