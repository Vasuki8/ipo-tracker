import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { HANDBOOK, PROSPECTUSES } from '../config';
import type { History, Ipo, Meta, Offers } from './types';

const read = <T>(name: string, step: string): T => {
  const path = join(process.cwd(), 'sebi', `${name}.json`);
  if (!existsSync(path)) throw new Error(`${path} is missing. From the repository's top folder, run: python -m pipeline.${step} fetch, then build.`);
  return JSON.parse(readFileSync(path, 'utf8'));
};

// Written by `python -m pipeline.sebi_bulletin build`, from SEBI's Bulletin only.
export const ipos = read<Ipo[]>('ipos', 'sebi_bulletin');
export const meta = read<Meta>('meta', 'sebi_bulletin');
// Written by `python -m pipeline.sebi_offers build`, from the prospectuses on SEBI's site. Not in git.
export const { checked, offers }: Offers = PROSPECTUSES ? read<Offers>('offers', 'sebi_offers') : { checked: '', offers: [] };
// Written by `python -m pipeline.sebi_handbook build`, from SEBI's Handbook of Statistics. Not in git.
export const history: History = HANDBOOK ? read<History>('history', 'sebi_handbook') : { years: [], sources: {} };
/** Offers SEBI's Bulletin doesn't have yet */
export const pending = offers.filter((o) => !ipos.some((d) => d.slug === o.slug));

export const mainboard = ipos.filter((d) => d.board === 'Mainboard');
export const sme = ipos.filter((d) => d.board === 'SME');
export const months = meta.editions.map((e) => e.month);
export const yearOf = (d: Ipo): number => Number(d.listed.slice(0, 4));
export const years = [...new Set(ipos.map(yearOf))].sort((a, b) => a - b);

/** The months we have for a year, e.g. ['2024-11', '2024-12']. */
export const monthsOf = (year: number): string[] => months.filter((m) => m.startsWith(String(year)));
export const isWhole = (year: number): boolean => monthsOf(year).length === 12;
