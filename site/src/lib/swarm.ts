/** Positions for dot charts of returns. Used at build time, and in the browser when the period changes. */

/** Returns are placed by ratio, so a fall to a half is as far from the issue price as a doubling. */
export const MIN_RET = -95;
export const MAX_RET = 1500;
export const TICKS = [-90, -75, -50, 0, 100, 400, 900];
/** For narrow charts, where "Issue price" needs the room */
export const FEW_TICKS = [-90, -75, 0, 300, 900];

const log = (ret: number) => Math.log2(1 + Math.min(MAX_RET, Math.max(MIN_RET, ret)) / 100);

/** 0 at the bottom of the scale, 1 at the top. */
export function position(ret: number): number {
  return (log(ret) - log(MIN_RET)) / (log(MAX_RET) - log(MIN_RET));
}

/**
 * Sideways offsets that keep dots from covering each other. `along` holds each dot's place on the
 * value axis. Dots that find no free place within `limit` are put where they overlap least.
 */
export function offsets(along: number[], gap: number, limit: number): number[] {
  const order = along.map((_, i) => i).sort((a, b) => along[a]! - along[b]!);
  const out = new Array<number>(along.length).fill(0);
  const placed: number[] = [];
  for (const i of order) {
    const near = placed.filter((j) => Math.abs(along[j]! - along[i]!) < gap);
    let best = 0;
    let bestRoom = -1;
    for (let step = 0; step * (gap / 4) <= limit; step++) {
      const side = placed.length % 2 ? 1 : -1;
      const tries = step ? [side * step * (gap / 4), -side * step * (gap / 4)] : [0];
      for (const x of tries) {
        const room = Math.min(Infinity, ...near.map((j) => Math.hypot(out[j]! - x, along[j]! - along[i]!)));
        if (room > bestRoom) [best, bestRoom] = [x, room];
        if (room >= gap) break;
      }
      if (bestRoom >= gap) break;
    }
    out[i] = best;
    placed.push(i);
  }
  return out;
}
