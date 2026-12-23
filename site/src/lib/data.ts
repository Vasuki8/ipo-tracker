import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Ipo, Meta, Path } from './types';

// Written by `python -m pipeline.export_site`; not in the repo.
const read = <T>(name: string): T => JSON.parse(readFileSync(join(process.cwd(), 'data', `${name}.json`), 'utf8'));

export const ipos = read<Ipo[]>('ipos');
export const paths = read<Record<string, Path>>('paths');
export const meta = read<Meta>('meta');

/** The last listing year, if prices stop before it ended: more companies will still list in it. */
export const openYear = meta.dataEnd < `${meta.lastYear}-12-31` ? meta.lastYear : undefined;

export const years = [...new Set(ipos.map((d) => d.year))].sort((a, b) => a - b);
/** The IPOs behind every headline number: main board, listed on NSE, returns known. */
export const mainboard = ipos.filter((d) => d.board === 'Mainboard' && d.rNow !== undefined);
export const sme = ipos.filter((d) => d.board === 'SME' && d.rNow !== undefined);
