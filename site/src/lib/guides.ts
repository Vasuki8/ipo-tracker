/** The day the rules in the guides were last compared with SEBI's own documents. Change it only after checking them again. */
export const CHECKED = '2026-12-24';

export interface Guide { slug: string; name: string; blurb: string }
export const guides = [
  { slug: 'offer-for-sale', name: 'What is an offer for sale in an IPO?', blurb: 'Why some of the money never reaches the company, who is allowed to sell, and what to look up in the prospectus.' },
  { slug: 'ipo-subscription', name: 'How to read IPO subscription figures', blurb: 'What “10 times subscribed” means, why it isn’t a one-in-ten chance, and who gets shares when there aren’t enough.' },
  { slug: 'mainboard-and-sme', name: 'Mainboard and SME IPOs: what’s the difference?', blurb: 'The smallest bid, who checks the prospectus, how you can sell, and the new SME rules SEBI has approved.' },
] as const satisfies Guide[];
export type Slug = (typeof guides)[number]['slug'];
export const hrefOf = (slug: Slug): string => `/guides/${slug}/`;

export interface Source { name: string; url: string }
export const REGULATIONS: Source = {
  name: 'SEBI’s rules for public issues (ICDR Regulations, last amended on 21 March 2026)',
  url: 'https://www.sebi.gov.in/legal/regulations/mar-2026/securities-and-exchange-board-of-india-issue-of-capital-and-disclosure-requirements-regulations-2018-last-amended-on-march-21-2026-_100581.html',
};
export const BOARD: Source = {
  name: 'SEBI board decisions of 22 December 2026',
  url: 'https://www.sebi.gov.in/media-and-notifications/press-releases/dec-2026/key-decisions-taken-in-the-sebi-board-meeting-dated-22nd-december-2026_106422.html',
};
export const SME_REVIEW: Source = {
  name: 'SEBI’s consultation paper on SME IPOs, October 2026, which sets out the current trading lots',
  url: 'https://www.sebi.gov.in/sebi_data/attachdocs/oct-2026/1791972839578.pdf',
};
