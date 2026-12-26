import timingData from "./timing.json";

/** Single source of truth for chart animation durations and sync landmarks. */
export const TIMING = timingData;

export const clamp01 = (v: number): number => Math.max(0, Math.min(1, v));

export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;

/** Damped ease-out: crisp Think-Cell feel, zero cartoon bounce. */
export const easeOutCubic = (t: number): number => {
  const c = clamp01(t);
  return 1 - Math.pow(1 - c, 3);
};

export const easeInOutCubic = (t: number): number => {
  const c = clamp01(t);
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
};

/**
 * Normalized animation progress in [0, 1] over [startFrame, endFrame].
 * Single-frame renders (ChartStill, durationInFrames <= 1) immediately return 1
 * so static exports never need magic --frame numbers.
 */
export function progress(
  frame: number,
  startFrame: number,
  endFrame: number,
  durationInFrames: number,
  easing: (t: number) => number = easeOutCubic
): number {
  if (durationInFrames <= 1) return 1;
  return easing(clamp01((frame - startFrame) / Math.max(1, endFrame - startFrame)));
}
