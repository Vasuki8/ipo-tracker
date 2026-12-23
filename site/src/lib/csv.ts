import type { Ipo } from './types';

const columns: [head: string, value: (d: Ipo) => string | number | undefined][] = [
  ['company', (d) => d.name],
  ['listed', (d) => (d.listedDoubt ? d.listed.slice(0, 7) : d.listed)],
  ['board', (d) => d.board],
  ['sme_platform', (d) => d.platform],
  ['issue_price_inr', (d) => d.issue],
  ['face_value_inr', (d) => d.face],
  ['shares', (d) => d.shares],
  ['raised_inr_crore', (d) => d.total],
  ['to_company_inr_crore', (d) => d.fresh],
  ['to_sellers_inr_crore', (d) => d.ofs],
  ['times_subscribed', (d) => d.times],
  ['shares_institutions', (d) => d.qib],
  ['shares_high_value', (d) => d.nii],
  ['shares_retail', (d) => d.rii],
  ['shares_reserved', (d) => d.other],
  ['source', () => 'SEBI Bulletin'],
  ['source_url', (d) => d.source],
];
// Quoted when needed. A name that starts like a formula would run as one in a spreadsheet.
const cell = (v: string | number | undefined): string => {
  if (v === undefined) return '';
  if (typeof v === 'number') return String(v);
  const s = /^[=+\-@\t\r]/.test(v) ? `'${v}` : v;
  return /[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
};
export const csv = (ipos: Ipo[]): string =>
  `${[columns.map(([h]) => h), ...ipos.map((d) => columns.map(([, f]) => cell(f(d))))].map((r) => r.join(',')).join('\r\n')}\r\n`;
