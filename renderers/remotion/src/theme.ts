import { loadFont as loadEBGaramond } from "@remotion/google-fonts/EBGaramond";
import { loadFont as loadManrope } from "@remotion/google-fonts/Manrope";

const ebGaramond = loadEBGaramond("normal", {
  weights: ["500", "600", "700"],
  subsets: ["latin"],
});

const manrope = loadManrope("normal", {
  weights: ["400", "500", "600", "700"],
  subsets: ["latin"],
});

export const THEME = {
  fonts: {
    display: ebGaramond.fontFamily,
    sans: manrope.fontFamily,
  },
  colors: {
    bg: "#F7F6F2",
    band: "rgba(27, 77, 255, 0.08)",
    ink: "#16181D",
    muted: "#5E6470",
    grid: "#DDDAD2",
    axis: "#8D929C",
    barMuted: "#C5C2B9",
    accent: "#1B4DFF",
    negative: "#C83E2B",
  },
  canvas: {
    width: 1080,
    height: 1080,
    fps: 60,
  },
  layout: {
    padX: 76,
    padTop: 62,
    padBottom: 46,
    headerHeight: 196,
    footerHeight: 54,
  },
} as const;

export const clamp01 = (v: number): number => Math.max(0, Math.min(1, v));

/** Damped ease-out: crisp Think-Cell feel, zero cartoon bounce. */
export const easeOutCubic = (t: number): number => {
  const c = clamp01(t);
  return 1 - Math.pow(1 - c, 3);
};

export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;
