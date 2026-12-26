import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { CHART_VIEWBOX, DataRole, THEME, roleColor } from "../theme";
import { TIMING, progress } from "../chart/motion";
import {
  ValueFormat,
  linearScale,
  niceYearTicks,
  resolveAxis,
} from "../chart/scale";
import {
  BaseChartProps,
  ChartFrame,
  ChartText,
  HorizontalGrid,
  XAxisTicks,
} from "../chart/primitives";

export interface DivergingBarDatum {
  x: number;
  value: number;
  role?: DataRole;
  valueLabel?: string;
}

export type DivergingBarProps = BaseChartProps & {
  bars: DivergingBarDatum[];
  format?: ValueFormat;
  yMin?: number;
  yMax?: number;
  yTicks?: number[];
  xTicks?: number[];
  band?: { lastN: number; label: string } | null;
};

const DEFAULT_FORMAT: ValueFormat = { prefix: "$", suffix: "B" };

export const DivergingBar: React.FC<DivergingBarProps> = ({
  bars,
  format = DEFAULT_FORMAT,
  yMin,
  yMax,
  yTicks,
  xTicks,
  band,
  ...frameProps
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  if (bars.length === 0) return null;

  const plot = {
    left: 96,
    right: CHART_VIEWBOX.width - 128,
    top: 52,
    bottom: CHART_VIEWBOX.height - 68,
  };
  const plotW = plot.right - plot.left;
  const plotH = plot.bottom - plot.top;

  const yAxis = resolveAxis(
    bars.map((b) => b.value),
    { min: yMin, max: yMax, ticks: yTicks, includeZero: true }
  );
  const toY = linearScale(yAxis.min, yAxis.max, plot.bottom, plot.top);
  const zeroY = toY(0);

  const slotW = plotW / bars.length;
  const barW = Math.max(3, slotW * 0.66);

  const sweepStart = Math.round(durationInFrames * TIMING.diverging_bar.sweepStart);
  const sweepEnd = Math.round(durationInFrames * TIMING.diverging_bar.sweepEnd);
  const bandStart = Math.round(durationInFrames * TIMING.diverging_bar.bandStart);
  const bandEnd = Math.round(durationInFrames * TIMING.diverging_bar.bandEnd);
  const bandAlpha = progress(frame, bandStart, bandEnd, durationInFrames);

  const bandStartIdx = band ? Math.max(0, bars.length - band.lastN) : 0;
  const bandX = plot.left + bandStartIdx * slotW - 4;
  const bandW = band ? band.lastN * slotW + 8 : 0;

  const resolvedYears =
    xTicks ?? niceYearTicks(bars[0].x, bars[bars.length - 1].x);
  const resolvedXTicks = resolvedYears.flatMap((yr) => {
    const idx = bars.findIndex((b) => Math.floor(b.x) === yr);
    if (idx === -1) return [];
    return [{ x: plot.left + idx * slotW + slotW / 2, label: yr }];
  });

  return (
    <ChartFrame {...frameProps}>
      <HorizontalGrid
        ticks={yAxis.ticks}
        toY={toY}
        plot={plot}
        format={format}
        emphasizeValue={0}
      />

      {band ? (
        <g opacity={bandAlpha}>
          <rect
            x={bandX}
            y={plot.top - 12}
            width={bandW}
            height={plotH + 12}
            rx={4}
            fill={THEME.colors.band}
          />
          <ChartText
            x={bandX + bandW}
            y={plot.top - 22}
            textAnchor="end"
            fill={THEME.colors.muted}
            fontSize={19}
            fontWeight={600}
          >
            {band.label}
          </ChartText>
        </g>
      ) : null}

      {bars.map((bar, i) => {
        const barStart =
          sweepStart + (i / Math.max(1, bars.length - 1)) * (sweepEnd - sweepStart);
        const t = progress(frame, barStart, barStart + 14, durationInFrames);
        const animatedVal = bar.value * t;
        const yTop = Math.min(zeroY, toY(animatedVal));
        const h = Math.abs(toY(animatedVal) - zeroY);
        const x = plot.left + i * slotW + (slotW - barW) / 2;
        const fill = roleColor(bar.role);
        const labelAlpha = progress(
          frame,
          barStart + 10,
          barStart + 22,
          durationInFrames
        );

        return (
          <g key={`${bar.x}-${i}`}>
            <rect x={x} y={yTop} width={barW} height={h} fill={fill} rx={1.5} />
            {bar.valueLabel ? (
              <ChartText
                x={x + barW / 2}
                y={bar.value >= 0 ? yTop - 12 : yTop + h + 24}
                textAnchor={i === bars.length - 1 ? "start" : "middle"}
                dx={i === bars.length - 1 ? 8 : 0}
                fill={fill}
                fontSize={20}
                fontWeight={700}
                opacity={labelAlpha}
              >
                {bar.valueLabel}
              </ChartText>
            ) : null}
          </g>
        );
      })}

      <XAxisTicks ticks={resolvedXTicks} bottom={plot.bottom} />
    </ChartFrame>
  );
};
