/** The name is a placeholder until one is chosen. Change it here only. */
export const SITE_NAME = 'IPO Tracker';
export const INDEXABLE = Boolean(process.env.SITE_URL);
/**
 * Open and upcoming IPOs, and everything else read from prospectuses. SEBI hasn't given permission to publish
 * these yet, so a build leaves them out unless it is run with PROSPECTUSES=yes, as the private preview is.
 */
export const PROSPECTUSES = process.env.PROSPECTUSES === 'yes';
