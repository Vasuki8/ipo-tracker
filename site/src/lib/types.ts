export type Board = 'Mainboard' | 'SME';
export type Horizon = '30d' | '90d' | '180d' | '1y' | '3y' | '5y' | '10y' | 'Now';

/** One IPO, as pipeline/export_site.py writes it. Returns are % from the issue price; n… is the Nifty 500. */
export interface Ipo {
  slug: string;
  name: string;
  nameNow?: string;
  year: number;
  listed: string;
  exchange: 'NSE and BSE' | 'NSE' | 'BSE';
  board: Board;
  symbol?: string;
  symbolNow?: string;
  bseCode?: string;
  isin: string;
  issue: number;
  open?: number;
  close?: number;
  gain?: number;
  lot?: number;
  anchorShares?: number;
  anchorPrice?: number;
  anchorNotice?: string;
  notice?: string;
  lastTrade?: string;
  events?: [date: string, kind: 'adjust' | 'factor' | 'ends', what: string][];
  shareChanges?: [date: string, factor: number][];
  r30d?: number; n30d?: number;
  r90d?: number; n90d?: number;
  r180d?: number; n180d?: number;
  r1y?: number; n1y?: number;
  r3y?: number; n3y?: number;
  r5y?: number; n5y?: number;
  r10y?: number; n10y?: number;
  rNow?: number; nNow?: number;
  [buyLater: `buy${number}h${number}` | `idx${number}h${number}`]: number | undefined;
}

/** Days since listing, value of Rs 100 at the issue price, and the same in the Nifty 500. */
export interface Path { d: number[]; v: number[]; b: number[] }
export interface Meta { dataEnd: string; built: string; firstYear: number; lastYear: number }
