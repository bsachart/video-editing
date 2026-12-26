import React from "react";
import { ChartFrame, SourceAttribution } from "./ChartFrame";
import { THEME } from "../theme";

export interface QuarterSeries {
  label: string; // e.g. "Q1 2026 (S&P −4.6%)"
  color: string;
  values: number[];
}

export interface StackedQuarterBarProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  groups: string[];
  quarters: QuarterSeries[];
  yMin: number;
  yMax: number;
  yTicks: number[];
}

const W = 928;
const H = 690;
const PLOT = { left: 78, right: 904, top: 82, bottom: 584 };
const PLOT_W = PLOT.right - PLOT.left;
const PLOT_H = PLOT.bottom - PLOT.top;

export const StackedQuarterBar: React.FC<StackedQuarterBarProps> = ({
  title,
  subtitle,
  source,
  groups,
  quarters,
  yMin,
  yMax,
  yTicks,
}) => {
  if (groups.length === 0 || quarters.length === 0) return null;

  const toY = (v: number) =>
    PLOT.bottom - ((v - yMin) / (yMax - yMin || 1)) * PLOT_H;
  const zeroY = toY(0);

  const slotW = PLOT_W / groups.length;
  const barW = Math.min(78, slotW * 0.54);

  return (
    <ChartFrame title={title} subtitle={subtitle} source={source}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {/* Clean inline legend at top */}
        <g transform={`translate(${PLOT.left}, 16)`}>
          {quarters.map((q, idx) => {
            const xOff = idx * 278;
            return (
              <g key={q.label} transform={`translate(${xOff}, 0)`}>
                <rect x={0} y={0} width={16} height={16} rx={3} fill={q.color} />
                <text
                  x={24}
                  y={14}
                  fill={THEME.colors.ink}
                  fontSize={18}
                  fontWeight={600}
                  fontFamily={THEME.fonts.sans}
                  style={{ fontVariantNumeric: "tabular-nums" }}
                >
                  {q.label}
                </text>
              </g>
            );
          })}
        </g>

        {/* Horizontal gridlines */}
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

        {/* Stacked quarterly bars + compounded cumulative net marker */}
        {groups.map((group, gi) => {
          const x = PLOT.left + gi * slotW + (slotW - barW) / 2;
          let posTop = 0;
          let negBot = 0;
          let compound = 1;

          const segments = quarters.map((q) => {
            const val = q.values[gi] ?? 0;
            compound *= 1 + val / 100;
            let y1: number;
            let y2: number;
            if (val >= 0) {
              y1 = toY(posTop + val);
              y2 = toY(posTop);
              posTop += val;
            } else {
              y1 = toY(negBot);
              y2 = toY(negBot + val);
              negBot += val;
            }
            return {
              color: q.color,
              val,
              yTop: Math.min(y1, y2),
              h: Math.abs(y2 - y1),
            };
          });

          const cumPct = (compound - 1) * 100;
          const cumLabel = `${cumPct >= 0 ? "+" : "−"}${Math.abs(
            cumPct
          ).toFixed(1)}%`;
          const isLowest = gi === 1; // Bottom 20%
          const totalY = toY(Math.max(posTop, cumPct)) - 14;
          const netLineY = toY(cumPct);

          return (
            <g key={group}>
              {segments.map((seg, si) => (
                <rect
                  key={si}
                  x={x}
                  y={seg.yTop}
                  width={barW}
                  height={seg.h}
                  fill={seg.color}
                />
              ))}

              {/* Subtle horizontal net-cumulative tick across bar if negative dragged it down */}
              {negBot < 0 ? (
                <line
                  x1={x - 5}
                  x2={x + barW + 5}
                  y1={netLineY}
                  y2={netLineY}
                  stroke={THEME.colors.ink}
                  strokeWidth={2.5}
                  strokeDasharray="4 3"
                />
              ) : null}

              {/* Cumulative Q1-Q3 total label above bar */}
              <text
                x={x + barW / 2}
                y={totalY}
                textAnchor="middle"
                fill={isLowest ? THEME.colors.negative : THEME.colors.ink}
                fontSize={22}
                fontWeight={700}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {cumLabel}
              </text>

              {/* Group label */}
              <text
                x={x + barW / 2}
                y={PLOT.bottom + 36}
                textAnchor="middle"
                fill={isLowest ? THEME.colors.negative : THEME.colors.ink}
                fontSize={18}
                fontWeight={isLowest ? 700 : 600}
                fontFamily={THEME.fonts.sans}
              >
                {group}
              </text>
            </g>
          );
        })}

        {/* Footnote on dashed net line */}
        <text
          x={PLOT.right}
          y={PLOT.bottom - 10}
          textAnchor="end"
          fill={THEME.colors.muted}
          fontSize={16}
          fontWeight={500}
          fontFamily={THEME.fonts.sans}
        >
          Labels & dashed line = compounded Q1–Q3 cumulative change
        </text>
      </svg>
    </ChartFrame>
  );
};
