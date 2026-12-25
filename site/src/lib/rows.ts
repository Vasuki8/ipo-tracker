import type { Row } from '../scripts/screen';
import { ipos } from './data';

/** Every IPO, as short as it can be: the list of all IPOs downloads this */
export const rows = ipos.map((d): Row => [
  d.slug, d.name, d.board === 'Mainboard' ? 'main' : 'sme', d.listed, d.listedDoubt ? 1 : 0, d.issue, d.fresh, d.ofs, d.times ?? null,
]);
