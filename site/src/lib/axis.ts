/** Round numbers for an axis from 0 to at least `max`, about `want` of them. */
export function ticks(max: number, want = 4): number[] {
  const rough = max / want;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough)!;
  return Array.from({ length: Math.ceil(max / step) + 1 }, (_, i) => +(i * step).toPrecision(6));
}

/** At most `most` items, always with the first, the last and the highest and lowest of each stretch. */
export function thin(values: number[], most: number): number[] {
  if (values.length <= most) return values.map((_, i) => i);
  const size = values.length / (most / 2);
  const keep = new Set([0, values.length - 1]);
  for (let start = 0; start < values.length; start += size) {
    const part = values.slice(Math.floor(start), Math.floor(start + size));
    if (!part.length) continue;
    keep.add(Math.floor(start) + part.indexOf(Math.max(...part)));
    keep.add(Math.floor(start) + part.indexOf(Math.min(...part)));
  }
  return [...keep].sort((a, b) => a - b);
}
