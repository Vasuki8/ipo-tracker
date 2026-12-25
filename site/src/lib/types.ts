export type Board = 'Mainboard' | 'SME';

/** One IPO, as pipeline/sebi_bulletin.py writes it from SEBI's Bulletin. Money is in ₹ crore, the rest in shares. */
export interface Ipo {
  slug: string;
  name: string;
  /** Listing date. When `listedDoubt` is set only the month is right. */
  listed: string;
  listedDoubt?: true;
  board: Board;
  /** Which exchange's SME platform; SEBI's table doesn't say where a mainboard IPO listed */
  platform?: 'NSE' | 'BSE';
  issue: number;
  face: number;
  shares: number;
  /** New shares: this money goes to the company */
  fresh: number;
  /** Offer for sale: this money goes to the shareholders who sold */
  ofs: number;
  total: number;
  /** Times subscribed */
  times?: number;
  /** Shares for institutions, high-value bidders, retail, and market makers, employees or other reserved groups */
  qib?: number;
  nii?: number;
  rii?: number;
  other?: number;
  /** SEBI's table left the anchor investors' shares out of `qib`, and we added them back */
  anchorsAdded?: true;
  /** The Bulletin edition it comes from */
  source: string;
}

/** An IPO whose offer document SEBI has published, as pipeline/sebi_offers.py writes it. */
export interface Offer {
  /** Its page. The same address once SEBI's Bulletin has the IPO. */
  slug: string;
  name: string;
  filed: string;
  /** SEBI's page for the document */
  page: string;
  opens: string;
  closes: string;
  kind?: 'fresh' | 'sale' | 'both';
  /** ₹ crore, where the document gives an amount. Otherwise the number of shares, if it gives that. */
  fresh?: number;
  sale?: number;
  freshShares?: number;
  saleShares?: number;
  leads: string[];
  registrar?: string;
  /** Price a share, in rupees, and the shares in one lot. Missing until the company has announced them. */
  band?: Band;
}
export interface Band {
  low: number;
  high: number;
  lot?: number;
  /** Two or more reports that agree, or the final prospectus once bidding has closed */
  from: { name: string; url: string }[];
  final?: true;
}
export interface Offers { checked: string; offers: Offer[] }

/** First and last listing month, and where each month came from. */
export interface Meta { first: string; last: string; editions: { month: string; url: string }[] }

export interface Count { n: number; raised: number }
/** IPOs in one financial year, April to March. `fy` is the year it starts in. */
export interface YearOfIpos {
  fy: number;
  all: Count;
  /** From 2012-13, when the SME platforms opened */
  mainboard?: Count;
  sme?: Count;
  /** The Handbook edition. Missing for years added up from our own list of IPOs. */
  source?: string;
  /** Set when some months aren't out yet: the ones we have, e.g. ['2026-04', '2026-11'] */
  only?: [string, string];
}
/** As pipeline/sebi_handbook.py writes it */
export interface History { years: YearOfIpos[]; sources: Record<string, { name: string; url: string }> }
