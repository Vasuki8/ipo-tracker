import type { Row } from '../../scripts/screen';
import { ipos } from '../../lib/data';

export const GET = () => Response.json(ipos.map((d): Row => [
  d.slug, d.name, d.board === 'Mainboard' ? 'main' : 'sme', d.listed, d.listedDoubt ? 1 : 0, d.issue, d.fresh, d.ofs, d.times ?? null,
]));
