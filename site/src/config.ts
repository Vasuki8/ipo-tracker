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
/** Where readers can write. Until it is set, the About and privacy pages show a marked gap. */
export const CONTACT = process.env.CONTACT_EMAIL;
/** Named on the privacy page */
export const HOST = { name: 'Cloudflare', privacy: 'https://www.cloudflare.com/privacypolicy/' };
if (INDEXABLE && !CONTACT) throw new Error('A live site must say who to write to: set CONTACT_EMAIL as well as SITE_URL.');
