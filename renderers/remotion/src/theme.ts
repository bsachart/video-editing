import { loadFont as loadEBGaramond } from "@remotion/google-fonts/EBGaramond";
import { loadFont as loadManrope } from "@remotion/google-fonts/Manrope";
import timing from "./chart/timing.json";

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
    gridSoft: "#E7E4DC",
    axis: "#8D929C",
    barMuted: "#C5C2B9",
    benchmark: "#7A808C",
    accent: "#1B4DFF",
    accentSoft: "#7FA3E8",
    negative: "#C83E2B",
    calloutBg: "rgba(200, 62, 43, 0.06)",
    calloutHighlight: "rgba(200, 62, 43, 0.14)",
    benchmarkBg: "rgba(22, 24, 29, 0.04)",
  },
  canvas: {
    width: 1080,
    height: 1080,
    fps: timing.fps,
  },
  layout: {
    padX: 76,
    padTop: 62,
    padBottom: 46,
    headerHeight: 196,
    footerHeight: 54,
    slotGap: 32,
  },
} as const;

/** Inner SVG viewBox derived from THEME so charts never hardcode canvas math. */
export const CHART_VIEWBOX = {
  width: THEME.canvas.width - THEME.layout.padX * 2,
  height:
    THEME.canvas.height -
    THEME.layout.padTop -
    THEME.layout.padBottom -
    THEME.layout.headerHeight -
    THEME.layout.footerHeight -
    THEME.layout.slotGap,
} as const;

export type DataRole =
  | "ink"
  | "accent"
  | "accentSoft"
  | "muted"
  | "benchmark"
  | "callout"
  | "negative";

/** Resolve a semantic data role to its palette color. */
export function roleColor(role: DataRole = "muted"): string {
  switch (role) {
    case "ink":
    case "callout":
      return THEME.colors.ink;
    case "accent":
      return THEME.colors.accent;
    case "accentSoft":
      return THEME.colors.accentSoft;
    case "benchmark":
      return THEME.colors.benchmark;
    case "negative":
      return THEME.colors.negative;
    case "muted":
      return THEME.colors.barMuted;
  }
}
