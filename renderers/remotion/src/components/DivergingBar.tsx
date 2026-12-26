import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { ChartFrame, SourceAttribution } from "./ChartFrame";
import { THEME, clamp01, easeOutCubic } from "../theme";

export interface DivergingBarDatum {
  label: string; // e.g. "2026-Q3"
  year: number;
  value: number;
  role?: "muted" | "ink" | "accent";
  valueLabel?: string;
}

export interface DivergingBarProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  bars: DivergingBarDatum[];
  unitPrefix?: string;
  unitSuffix?: string;
  yMin: number;
  yMax: number;
  yTicks: number[];
  xTicks: number[];
  band?: {
    lastN: number;
    label: string;
  };
}

const W = 928;
const H = 690;
const PLOT = { left: 96, right: 800, top: 52, bottom: 622 };
const PLOT_W = PLOT.right - PLOT.left;
const PLOT_H = PLOT.bottom - PLOT.top;

export const DivergingBar: React.FC<DivergingBarProps> = ({
  title,
  subtitle,
  source,
  bars,
  unitPrefix = "$",
  unitSuffix = "B",
  yMin,
  yMax,
  yTicks,
  xTicks,
  band,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  if (bars.length === 0) return null;

  const toY = (v: number) =>
    PLOT.bottom - ((v - yMin) / (yMax - yMin || 1)) * PLOT_H;
  const zeroY = toY(0);

  const slotW = PLOT_W / bars.length;
  const barW = Math.max(3, slotW * 0.66);

  const sweepStart = Math.round(durationInFrames * 0.06);
  const sweepEnd = Math.round(durationInFrames * 0.68);
  const bandStart = Math.round(durationInFrames * 0.66);
  const bandEnd = Math.round(durationInFrames * 0.78);
  const bandAlpha = easeOutCubic(
    clamp01((frame - bandStart) / Math.max(1, bandEnd - bandStart))
  );

  const formatTick = (v: number) => {
    if (v === 0) return `${unitPrefix}0`;
    const sign = v < 0 ? "−" : "";
    return `${sign}${unitPrefix}${Math.abs(v)}${unitSuffix}`;
  };

  const bandStartIdx = band ? Math.max(0, bars.length - band.lastN) : 0;
  const bandX = PLOT.left + bandStartIdx * slotW - 4;
  const bandW = band ? band.lastN * slotW + 8 : 0;

  return (
    <ChartFrame title={title} subtitle={subtitle} source={source}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {/* Horizontal gridlines */}
        {yTicks.map((tick) => {
          const y = toY(tick);
          const isZero = tick === 0;
          return (
            <g key={tick}>
              <line
                x1={PLOT.left}
                x2={PLOT.right}
                y1={y}
                y2={y}
                stroke={isZero ? THEME.colors.ink : THEME.colors.grid}
                strokeWidth={isZero ? 1.75 : 1}
              />
              <text
                x={PLOT.left - 14}
                y={y + 6}
                textAnchor="end"
                fill={THEME.colors.muted}
                fontSize={19}
                fontWeight={500}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {formatTick(tick)}
              </text>
            </g>
          );
        })}

        {/* Optional trailing-N highlight band */}
        {band ? (
          <g opacity={bandAlpha}>
            <rect
              x={bandX}
              y={PLOT.top - 12}
              width={bandW}
              height={PLOT_H + 12}
              rx={4}
              fill={THEME.colors.band}
            />
            <text
              x={bandX + bandW}
              y={PLOT.top - 22}
              textAnchor="end"
              fill={THEME.colors.muted}
              fontSize={19}
              fontWeight={600}
              fontFamily={THEME.fonts.sans}
              style={{ fontVariantNumeric: "tabular-nums" }}
            >
              {band.label}
            </text>
          </g>
        ) : null}

        {/* Bars */}
        {bars.map((bar, i) => {
          const barStartFrame =
            sweepStart + (i / Math.max(1, bars.length - 1)) * (sweepEnd - sweepStart);
          const t = easeOutCubic(clamp01((frame - barStartFrame) / 14));
          const animatedVal = bar.value * t;
          const yTop = Math.min(zeroY, toY(animatedVal));
          const h = Math.abs(toY(animatedVal) - zeroY);
          const x = PLOT.left + i * slotW + (slotW - barW) / 2;

          const fill =
            bar.role === "accent"
              ? THEME.colors.accent
              : bar.role === "ink"
              ? THEME.colors.ink
              : THEME.colors.barMuted;

          const labelAlpha = easeOutCubic(
            clamp01((frame - (barStartFrame + 10)) / 12)
          );

          return (
            <g key={bar.label}>
              <rect x={x} y={yTop} width={barW} height={h} fill={fill} rx={1.5} />
              {bar.valueLabel ? (
                <text
                  x={x + barW / 2}
                  y={bar.value >= 0 ? yTop - 12 : yTop + h + 24}
                  textAnchor={i === bars.length - 1 ? "start" : "middle"}
                  dx={i === bars.length - 1 ? 8 : 0}
                  fill={fill}
                  fontSize={20}
                  fontWeight={700}
                  fontFamily={THEME.fonts.sans}
                  opacity={labelAlpha}
                  style={{ fontVariantNumeric: "tabular-nums" }}
                >
                  {bar.valueLabel}
                </text>
              ) : null}
            </g>
          );
        })}

        {/* X axis year ticks */}
        {xTicks.map((yr) => {
          const idx = bars.findIndex((b) => Math.floor(b.year) === yr);
          if (idx === -1) return null;
          const x = PLOT.left + idx * slotW + slotW / 2;
          return (
            <text
              key={yr}
              x={x}
              y={PLOT.bottom + 34}
              textAnchor="middle"
              fill={THEME.colors.muted}
              fontSize={19}
              fontWeight={500}
              fontFamily={THEME.fonts.sans}
              style={{ fontVariantNumeric: "tabular-nums" }}
            >
              {yr}
            </text>
          );
        })}
      </svg>
    </ChartFrame>
  );
};
