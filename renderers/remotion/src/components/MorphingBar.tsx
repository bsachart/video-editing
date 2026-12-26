import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { ChartFrame, SourceAttribution } from "./ChartFrame";
import { THEME, clamp01, easeOutCubic, lerp } from "../theme";

export interface MorphingBeat {
  quarter: string;
  sp500: string;
  values: number[];
  highlightIndex?: number;
  callout?: string;
}

export interface MorphingBarProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  groups: string[];
  beats: MorphingBeat[];
  yMin: number;
  yMax: number;
  yTicks: number[];
}

const W = 928;
const H = 690;
const PLOT = { left: 78, right: 904, top: 82, bottom: 584 };
const PLOT_W = PLOT.right - PLOT.left;
const PLOT_H = PLOT.bottom - PLOT.top;

export const MorphingBar: React.FC<MorphingBarProps> = ({
  title,
  subtitle,
  source,
  groups,
  beats,
  yMin,
  yMax,
  yTicks,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();

  if (beats.length === 0 || groups.length === 0) return null;

  const beatDuration = durationInFrames / beats.length;
  const activeIdx = Math.min(
    beats.length - 1,
    Math.floor(frame / beatDuration)
  );
  const localFrame = frame - activeIdx * beatDuration;
  const morphFrames = Math.round(fps * 0.55);
  const morphT = easeOutCubic(clamp01(localFrame / Math.max(1, morphFrames)));

  const prevValues =
    activeIdx === 0
      ? groups.map(() => 0)
      : beats[activeIdx - 1].values;
  const currBeat = beats[activeIdx];
  const currentValues = currBeat.values.map((v, i) =>
    lerp(prevValues[i] ?? 0, v, morphT)
  );

  const toY = (v: number) =>
    PLOT.bottom - ((v - yMin) / (yMax - yMin || 1)) * PLOT_H;
  const zeroY = toY(0);

  const slotW = PLOT_W / groups.length;
  const barW = Math.min(82, slotW * 0.56);

  const maxPositive = Math.max(...currBeat.values);
  const calloutAlpha = currBeat.callout
    ? easeOutCubic(clamp01((localFrame - morphFrames * 0.6) / 14))
    : 0;

  return (
    <ChartFrame
      title={title}
      subtitle={subtitle}
      source={source}
      badge={`${currBeat.quarter} · S&P ${currBeat.sp500}`}
    >
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {/* Callout banner for active beat */}
        {currBeat.callout ? (
          <g opacity={calloutAlpha}>
            <rect
              x={PLOT.left}
              y={10}
              width={PLOT_W}
              height={46}
              rx={6}
              fill={THEME.colors.band}
            />
            <text
              x={PLOT.left + PLOT_W / 2}
              y={40}
              textAnchor="middle"
              fill={THEME.colors.ink}
              fontSize={21}
              fontWeight={700}
              fontFamily={THEME.fonts.sans}
              style={{ fontVariantNumeric: "tabular-nums" }}
            >
              {currBeat.callout}
            </text>
          </g>
        ) : null}

        {/* Gridlines */}
        {yTicks.map((tick) => {
          const y = toY(tick);
          const isZero = tick === 0;
          const label = `${tick > 0 ? "+" : tick < 0 ? "−" : ""}${Math.abs(
            tick
          )}%`;
          return (
            <g key={tick}>
              <line
                x1={PLOT.left}
                x2={PLOT.right}
                y1={y}
                y2={y}
                stroke={isZero ? THEME.colors.ink : THEME.colors.grid}
                strokeWidth={isZero ? 2 : 1}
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
                {label}
              </text>
            </g>
          );
        })}

        {/* Morphing bars */}
        {groups.map((group, i) => {
          const val = currentValues[i];
          const yTop = Math.min(zeroY, toY(val));
          const h = Math.max(2, Math.abs(toY(val) - zeroY));
          const x = PLOT.left + i * slotW + (slotW - barW) / 2;

          const isHighlighted = currBeat.highlightIndex === i;
          const isHeroPositive =
            currBeat.values[i] === maxPositive && maxPositive >= 5;

          const fill = isHighlighted
            ? THEME.colors.negative
            : isHeroPositive
            ? THEME.colors.accent
            : val < 0
            ? THEME.colors.muted
            : THEME.colors.ink;

          const formatted = `${val >= 0 ? "+" : "−"}${Math.abs(val).toFixed(
            1
          )}%`;

          return (
            <g key={group}>
              <rect x={x} y={yTop} width={barW} height={h} fill={fill} rx={3} />
              <text
                x={x + barW / 2}
                y={val >= 0 ? yTop - 12 : yTop + h + 26}
                textAnchor="middle"
                fill={fill}
                fontSize={22}
                fontWeight={700}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {formatted}
              </text>
              <text
                x={x + barW / 2}
                y={PLOT.bottom + 36}
                textAnchor="middle"
                fill={isHighlighted ? THEME.colors.negative : THEME.colors.ink}
                fontSize={18}
                fontWeight={isHighlighted ? 700 : 600}
                fontFamily={THEME.fonts.sans}
              >
                {group}
              </text>
            </g>
          );
        })}
      </svg>
    </ChartFrame>
  );
};
