import type { Entry } from '../../scripts/find';
import { ipos, pending } from '../../lib/data';
import { date, month } from '../../lib/format';

export const GET = () => Response.json([
  ...pending.map((o): Entry => [o.slug, o.name, `Bids ${date(o.opens)} to ${date(o.closes)}`]),
  ...ipos.map((d): Entry => [d.slug, d.name, `Listed ${month(d.listed)}`]),
]);
