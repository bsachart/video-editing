import React from "react";
import { ChartFrame, SourceAttribution } from "./ChartFrame";
import { THEME } from "../theme";

export interface BarTableRow {
  label: string;
  sublabel?: string;
  qoq: number[]; // [Q1, Q2, Q3]
  role: "accent" | "benchmark" | "muted" | "callout";
}

export interface HorizontalBarTableProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  columnLabels: string[]; // e.g. ["Q1", "Q2", "Q3"]
  columnSublabels?: string[]; // e.g. ["S&P −4.6%", "S&P +14.9%", "S&P +2.0%"]
  rows: BarTableRow[];
  xMax: number;
  xTicks: number[];
  benchmarkLine?: {
    value: number;
    label: string;
  };
  footnote?: string;
}

const W = 928;
const H = 690;

const LABEL_X = 0;
const BAR_LEFT = 188;
const BAR_RIGHT = 524;
const BAR_W = BAR_RIGHT - BAR_LEFT;

const YTD_COL_X = 626;
const DIVIDER_X = 648;
const Q_COL_XS = [732, 826, 920];

const HEADER_Y = 56;
const ROWS_TOP = 92;
const ROW_H = 78;
const BAR_H = 34;

export const HorizontalBarTable: React.FC<HorizontalBarTableProps> = ({
  title,
  subtitle,
  source,
  columnLabels,
  columnSublabels = [],
  rows,
  xMax,
  xTicks,
  benchmarkLine,
  footnote,
}) => {
  if (rows.length === 0) return null;

  const toX = (v: number) => BAR_LEFT + (Math.max(0, v) / (xMax || 1)) * BAR_W;
  const rowsBottom = ROWS_TOP + rows.length * ROW_H;

  const fmtPct = (v: number) =>
    `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}%`;

  const barFill = (role: BarTableRow["role"]) => {
    if (role === "accent") return THEME.colors.accent;
    if (role === "benchmark") return "#7A808C";
    if (role === "callout") return THEME.colors.ink;
    return THEME.colors.barMuted;
  };

  return (
    <ChartFrame title={title} subtitle={subtitle} source={source}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {/* Vertical gridlines for horizontal bar plot */}
        {xTicks.map((tick) => {
          const x = toX(tick);
          const isZero = tick === 0;
          return (
            <g key={tick}>
              <line
                x1={x}
                x2={x}
                y1={ROWS_TOP - 8}
                y2={rowsBottom}
                stroke={isZero ? THEME.colors.ink : THEME.colors.grid}
                strokeWidth={isZero ? 1.75 : 1}
              />
              <text
                x={x}
                y={rowsBottom + 28}
                textAnchor="middle"
                fill={THEME.colors.muted}
                fontSize={17}
                fontWeight={500}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {tick === 0 ? "0%" : `+${tick}%`}
              </text>
            </g>
          );
        })}

        {/* Vertical S&P 500 YTD benchmark line */}
        {benchmarkLine ? (
          <g>
            <line
              x1={toX(benchmarkLine.value)}
              x2={toX(benchmarkLine.value)}
              y1={ROWS_TOP - 14}
              y2={rowsBottom}
              stroke={THEME.colors.axis}
              strokeWidth={1.75}
              strokeDasharray="6 5"
            />
            <text
              x={toX(benchmarkLine.value)}
              y={ROWS_TOP - 24}
              textAnchor="middle"
              fill={THEME.colors.muted}
              fontSize={16}
              fontWeight={600}
              fontFamily={THEME.fonts.sans}
              style={{ fontVariantNumeric: "tabular-nums" }}
            >
              {benchmarkLine.label}
            </text>
          </g>
        ) : null}

        {/* Table column headers */}
        <text
          x={YTD_COL_X}
          y={HEADER_Y - 6}
          textAnchor="end"
          fill={THEME.colors.ink}
          fontSize={17}
          fontWeight={700}
          fontFamily={THEME.fonts.sans}
        >
          YTD
        </text>
        <text
          x={YTD_COL_X}
          y={HEADER_Y + 13}
          textAnchor="end"
          fill={THEME.colors.muted}
          fontSize={13}
          fontWeight={500}
          fontFamily={THEME.fonts.sans}
          style={{ fontVariantNumeric: "tabular-nums" }}
        >
          Q1–Q3
        </text>
        {columnLabels.map((col, ci) => (
          <g key={col}>
            <text
              x={Q_COL_XS[ci]}
              y={HEADER_Y - 6}
              textAnchor="end"
              fill={THEME.colors.ink}
              fontSize={17}
              fontWeight={600}
              fontFamily={THEME.fonts.sans}
            >
              {col}
            </text>
            {columnSublabels[ci] ? (
              <text
                x={Q_COL_XS[ci]}
                y={HEADER_Y + 13}
                textAnchor="end"
                fill={THEME.colors.muted}
                fontSize={13}
                fontWeight={500}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {columnSublabels[ci]}
              </text>
            ) : null}
          </g>
        ))}

        {/* Header underline & vertical divider between YTD and quarterly columns */}
        <line
          x1={YTD_COL_X - 72}
          x2={W}
          y1={ROWS_TOP - 14}
          y2={ROWS_TOP - 14}
          stroke={THEME.colors.grid}
          strokeWidth={1.25}
        />
        <line
          x1={DIVIDER_X}
          x2={DIVIDER_X}
          y1={HEADER_Y - 16}
          y2={rowsBottom}
          stroke={THEME.colors.grid}
          strokeWidth={1.25}
        />

        {/* Rows */}
        {rows.map((row, ri) => {
          const rowY = ROWS_TOP + ri * ROW_H;
          const midY = rowY + ROW_H / 2;
          const ytd =
            (row.qoq.reduce((acc, q) => acc * (1 + q / 100), 1) - 1) * 100;
          const bw = Math.max(4, toX(ytd) - BAR_LEFT);
          const isHighlightRow = row.role === "callout" || row.role === "benchmark";

          return (
            <g key={row.label}>
              {/* Subtle highlight band for benchmark or callout row */}
              {isHighlightRow ? (
                <rect
                  x={-12}
                  y={rowY + 4}
                  width={W + 24}
                  height={ROW_H - 8}
                  rx={6}
                  fill={
                    row.role === "callout"
                      ? "rgba(200, 62, 43, 0.06)"
                      : "rgba(22, 24, 29, 0.04)"
                  }
                />
              ) : null}

              {/* Subtle row separator */}
              {ri > 0 ? (
                <line
                  x1={0}
                  x2={W}
                  y1={rowY}
                  y2={rowY}
                  stroke="#E7E4DC"
                  strokeWidth={1}
                />
              ) : null}

              {/* Group label */}
              <text
                x={LABEL_X}
                y={row.sublabel ? midY - 2 : midY + 7}
                fill={
                  row.role === "muted" ? THEME.colors.muted : THEME.colors.ink
                }
                fontSize={20}
                fontWeight={row.role === "muted" ? 600 : 700}
                fontFamily={THEME.fonts.sans}
              >
                {row.label}
              </text>
              {row.sublabel ? (
                <text
                  x={LABEL_X}
                  y={midY + 19}
                  fill={THEME.colors.muted}
                  fontSize={14}
                  fontWeight={500}
                  fontFamily={THEME.fonts.sans}
                >
                  {row.sublabel}
                </text>
              ) : null}

              {/* Horizontal YTD bar */}
              <rect
                x={BAR_LEFT}
                y={midY - BAR_H / 2}
                width={bw}
                height={BAR_H}
                rx={3}
                fill={barFill(row.role)}
              />

              {/* Aligned YTD value */}
              <text
                x={YTD_COL_X}
                y={midY + 7}
                textAnchor="end"
                fill={
                  row.role === "accent"
                    ? THEME.colors.accent
                    : row.role === "muted"
                      ? THEME.colors.muted
                      : THEME.colors.ink
                }
                fontSize={21}
                fontWeight={700}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {fmtPct(ytd)}
              </text>

              {/* Aligned Q1 / Q2 / Q3 cells */}
              {row.qoq.map((q, qi) => {
                const isStandoutDrop = row.role === "callout" && q < 0;
                return (
                  <g key={qi}>
                    {isStandoutDrop ? (
                      <rect
                        x={Q_COL_XS[qi] - 74}
                        y={midY - 17}
                        width={82}
                        height={34}
                        rx={5}
                        fill="rgba(200, 62, 43, 0.14)"
                      />
                    ) : null}
                    <text
                      x={Q_COL_XS[qi]}
                      y={midY + 7}
                      textAnchor="end"
                      fill={
                        q < 0
                          ? THEME.colors.negative
                          : row.role === "muted"
                            ? THEME.colors.muted
                            : THEME.colors.ink
                      }
                      fontSize={19}
                      fontWeight={q < 0 ? 700 : 500}
                      fontFamily={THEME.fonts.sans}
                      style={{ fontVariantNumeric: "tabular-nums" }}
                    >
                      {fmtPct(q)}
                    </text>
                  </g>
                );
              })}
            </g>
          );
        })}

        {/* Footnote clarifying compounding */}
        {footnote ? (
          <text
            x={0}
            y={H - 12}
            fill={THEME.colors.muted}
            fontSize={16}
            fontWeight={500}
            fontFamily={THEME.fonts.sans}
          >
            {footnote}
          </text>
        ) : null}
      </svg>
    </ChartFrame>
  );
};
