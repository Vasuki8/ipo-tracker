import type { APIRoute } from 'astro';
import { INDEXABLE } from '../config';

export const GET: APIRoute = ({ site }) => new Response(INDEXABLE
  ? `User-agent: *\nAllow: /\nDisallow: /data/\n\nSitemap: ${new URL('sitemap-index.xml', site)}\n`
  : 'User-agent: *\nDisallow: /\n');
