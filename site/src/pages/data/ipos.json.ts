import type { Row } from '../../scripts/screen';
import { ipos } from '../../lib/data';

const n = (x: number | undefined) => x ?? null;
export const GET = () => Response.json(ipos.map((d): Row => [
  d.slug, d.name, d.nameNow ?? '', d.symbolNow ?? d.symbol ?? '', d.board === 'Mainboard' ? 'main' : 'sme',
  d.exchange, d.listed, d.issue, n(d.gain),
  n(d.r1y), n(d.n1y), n(d.r3y), n(d.n3y), n(d.r5y), n(d.n5y), n(d.r10y), n(d.n10y), n(d.rNow), n(d.nNow), d.lastTrade ? 1 : 0,
]));
