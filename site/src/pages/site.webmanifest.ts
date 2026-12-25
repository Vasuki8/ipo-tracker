import { SITE_NAME } from '../config';

/** The name and icon Android uses on the home screen. Opens in the browser like any other page. */
export const GET = () => new Response(JSON.stringify({
  name: SITE_NAME,
  short_name: SITE_NAME,
  start_url: '/',
  display: 'browser',
  icons: [192, 512].flatMap((n) => ['any', 'maskable'].map((purpose) => (
    { src: `/icon-${n}.png`, sizes: `${n}x${n}`, type: 'image/png', purpose }))),
}));
