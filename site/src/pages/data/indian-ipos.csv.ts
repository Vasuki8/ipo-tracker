import { ipos } from '../../lib/data';
import { csv } from '../../lib/csv';

export const GET = () => new Response(csv(ipos), { headers: { 'Content-Type': 'text/csv; charset=utf-8' } });
