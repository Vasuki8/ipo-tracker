import type { Entry } from '../../scripts/find';
import { ipos } from '../../lib/data';

export const GET = () => Response.json(
  ipos.map((d): Entry => [d.slug, d.name, d.nameNow ?? '', d.year, d.symbolNow ?? d.symbol ?? '']));
