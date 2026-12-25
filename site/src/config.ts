/** Shown on every page. scripts/preview.mjs takes it from the built pages. */
export const SITE_NAME = 'IPO Facts';
export const INDEXABLE = Boolean(process.env.SITE_URL);
/**
 * Open and upcoming IPOs, and everything else read from prospectuses. SEBI hasn't given permission to publish
 * these yet, so a build leaves them out unless it is run with PROSPECTUSES=yes, as the private preview is.
 */
export const PROSPECTUSES = process.env.PROSPECTUSES === 'yes';
/**
 * The page with IPOs each year since 1993, from SEBI's Handbook of Statistics. Left out in the same way and for the
 * same reason: only SEBI's Bulletin says it may be reproduced. HANDBOOK=yes puts it in.
 */
export const HANDBOOK = process.env.HANDBOOK === 'yes';
/**
 * Named on the privacy and About pages: where readers can write, and the company whose computers the site runs on.
 * Until they are set, those pages show a marked gap.
 */
export const CONTACT = process.env.CONTACT_EMAIL;
export const HOST = process.env.HOST_NAME && process.env.HOST_PRIVACY_URL
  ? { name: process.env.HOST_NAME, privacy: process.env.HOST_PRIVACY_URL }
  : undefined;
if (INDEXABLE && !(CONTACT && HOST)) {
  throw new Error('A live site must say who to write to and who hosts it: set CONTACT_EMAIL, HOST_NAME and HOST_PRIVACY_URL as well as SITE_URL.');
}
