import type { Board, Count, Ipo, YearOfIpos } from './types';

/** 1995–96, 1999–2000 */
export const fyName = (fy: number): string => `${fy}–${(fy + 1) % 100 ? String((fy + 1) % 100).padStart(2, '0') : fy + 1}`;
/** The financial year a date or month falls in, by the year it starts: March 2026 is in 2025. */
export const fyOf = (iso: string): number => Number(iso.slice(0, 4)) - (Number(iso.slice(5, 7)) < 4 ? 1 : 0);

/** A financial year added up from our own list. `months` are the ones the list covers. */
export function countYear(fy: number, ipos: Ipo[], months: string[]): YearOfIpos {
  const inYear = ipos.filter((d) => fyOf(d.listed) === fy);
  const count = (board?: Board): Count => {
    const some = inYear.filter((d) => !board || d.board === board);
    return { n: some.length, raised: some.reduce((t, d) => t + d.total, 0) };
  };
  const covered = months.filter((m) => fyOf(m) === fy);
  return {
    fy, all: count(), mainboard: count('Mainboard'), sme: count('SME'),
    ...(covered.length < 12 && { only: [covered[0]!, covered.at(-1)!] as [string, string] }),
  };
}

/** The Handbook's years, then any later ones from our own list */
export function allYears(handbook: YearOfIpos[], ipos: Ipo[], months: string[]): YearOfIpos[] {
  const last = handbook.at(-1)!.fy;
  const later = [...new Set(months.map(fyOf))].filter((fy) => fy > last).sort((a, b) => a - b);
  return [...handbook, ...later.map((fy) => countYear(fy, ipos, months))];
}
