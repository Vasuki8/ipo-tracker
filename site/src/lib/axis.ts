/** Round numbers for an axis from 0 to at least `max`, about `want` of them. */
export function ticks(max: number, want = 4): number[] {
  const rough = max / want;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough)!;
  return Array.from({ length: Math.ceil(max / step) + 1 }, (_, i) => +(i * step).toPrecision(6));
}
