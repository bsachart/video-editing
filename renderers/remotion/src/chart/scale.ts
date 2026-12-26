export interface ValueFormat {
  prefix?: string;
  suffix?: string;
  decimals?: number;
  signed?: boolean;
  /** Format values in $ Trillions cleanly as "$0", "$400B", "$20T". */
  compactDollars?: boolean;
}

const MINUS = "\u2212";

function roundTick(v: number): number {
  const rounded = Number(v.toFixed(6));
  return Object.is(rounded, -0) ? 0 : rounded;
}

function niceStep(rawStep: number): number {
  if (rawStep <= 0 || !Number.isFinite(rawStep)) return 1;
  const exp = Math.floor(Math.log10(rawStep));
  const frac = rawStep / Math.pow(10, exp);
  const niceFrac = frac <= 1.2 ? 1 : frac <= 2.4 ? 2 : frac <= 5.5 ? 5 : 10;
  return niceFrac * Math.pow(10, exp);
}

/** Format a numeric tick or data value consistently across all chart types. */
export function formatValue(value: number, fmt: ValueFormat = {}): string {
  const sign = value < 0 ? MINUS : fmt.signed && value > 0 ? "+" : "";
  const abs = Math.abs(value);

  if (fmt.compactDollars) {
    if (abs < 1e-9) return "$0";
    if (abs < 1) return `${sign}$${Math.round(abs * 1000)}B`;
    const body = abs % 1 === 0 ? abs.toFixed(0) : abs.toFixed(1);
    return `${sign}$${body}T`;
  }

  const prefix = fmt.prefix ?? "";
  const suffix = fmt.suffix ?? "";
  if (abs < 1e-9 && fmt.decimals === undefined) {
    // "$0" is cleaner than "$0B", while "0%" keeps its suffix.
    return prefix ? `${prefix}0` : `0${suffix}`;
  }

  const body =
    fmt.decimals !== undefined ? abs.toFixed(fmt.decimals) : String(roundTick(abs));
  return `${sign}${prefix}${body}${suffix}`;
}

/** Generate 1-2-5 ticks inside [min, max]. */
export function niceTicks(min: number, max: number, targetCount = 5): number[] {
  const span = max - min;
  if (span <= 0 || !Number.isFinite(span)) return [roundTick(min)];
  const step = niceStep(span / Math.max(1, targetCount));
  const start = Math.ceil((min - 1e-9) / step) * step;
  const ticks: number[] = [];
  for (let v = start; v <= max + 1e-9; v += step) {
    ticks.push(roundTick(v));
  }
  return ticks;
}

/** Compute nice axis bounds and ticks automatically when props omit them. */
export function resolveAxis(
  values: number[],
  opts: {
    min?: number;
    max?: number;
    ticks?: number[];
    includeZero?: boolean;
    targetTicks?: number;
  } = {}
): { min: number; max: number; ticks: number[] } {
  const finite = values.filter(Number.isFinite);
  const rawMin = finite.length ? Math.min(...finite) : 0;
  const rawMax = finite.length ? Math.max(...finite) : 1;
  const lo = opts.includeZero ? Math.min(0, rawMin) : rawMin;
  const hi = opts.includeZero ? Math.max(0, rawMax) : rawMax;
  const span = hi - lo || Math.abs(hi) || 1;
  const step = niceStep(span / Math.max(1, opts.targetTicks ?? 5));

  const min = opts.min ?? roundTick(Math.floor(lo / step) * step);
  const max = opts.max ?? roundTick(Math.ceil(hi / step) * step);
  const ticks = opts.ticks ?? niceTicks(min, max, opts.targetTicks ?? 5);
  return { min, max, ticks };
}

/** Compute a clean upper bound strictly above `peak` for log-zoom stages. */
export function niceCeiling(peak: number): number {
  const safe = Math.max(1e-6, peak);
  const step = niceStep((safe * 1.15) / 4);
  return roundTick(Math.ceil((safe * 1.05) / step) * step);
}

/** Pick evenly spaced integer year ticks within [xMin, xMax]. */
export function niceYearTicks(xMin: number, xMax: number, maxTicks = 7): number[] {
  const span = Math.max(1, xMax - xMin);
  const candidates = [1, 2, 5, 10, 20, 25];
  const step = candidates.find((s) => span / s <= maxTicks) ?? 25;
  const start = Math.ceil(xMin / step) * step;
  const ticks: number[] = [];
  for (let yr = start; yr <= xMax + 1e-6; yr += step) {
    ticks.push(Math.round(yr));
  }
  return ticks;
}

/** Linear domain-to-range projection safe against zero-span domains. */
export function linearScale(
  domainMin: number,
  domainMax: number,
  rangeMin: number,
  rangeMax: number
): (value: number) => number {
  const span = domainMax - domainMin || 1;
  return (value: number) => rangeMin + ((value - domainMin) / span) * (rangeMax - rangeMin);
}
