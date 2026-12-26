import React from "react";
import { CHART_VIEWBOX, THEME, roleColor } from "../theme";
import {
  ValueFormat,
  formatValue,
  linearScale,
  resolveAxis,
} from "../chart/scale";
import {
  BaseChartProps,
  ChartFrame,
  ChartText,
  ReferenceLine,
  VerticalGrid,
} from "../chart/primitives";

export interface BarTableRow {
  label: string;
  sublabel?: string;
  total: number;
  cells: number[];
  role: "accent" | "benchmark" | "muted" | "callout";
}

export type HorizontalBarTableProps = BaseChartProps & {
  summaryLabel?: string;
  summarySublabel?: string;
  columnLabels: string[];
  columnSublabels?: string[];
  rows: BarTableRow[];
  format?: ValueFormat;
  xMin?: number;
  xMax?: number;
  xTicks?: number[];
  benchmarkLine?: { value: number; label: string } | null;
  footnote?: string;
};

const DEFAULT_FORMAT: ValueFormat = { suffix: "%", decimals: 1, signed: true };
const HEADER_Y = 56;
const ROWS_TOP = 92;
const BAR_H = 34;

export const HorizontalBarTable: React.FC<HorizontalBarTableProps> = ({
  summaryLabel = "Total",
  summarySublabel,
  columnLabels,
  columnSublabels = [],
  rows,
  format = DEFAULT_FORMAT,
  xMin,
  xMax,
  xTicks,
  benchmarkLine,
  footnote,
  ...frameProps
}) => {
  if (rows.length === 0) return null;

  const { width: W, height: H } = CHART_VIEWBOX;
  const colCount = columnLabels.length;
  const colW = 94;
  const summaryColW = 98;
  const dividerGap = colCount > 0 ? 22 : 0;

  const barLeft = 188;
  const barRight = Math.max(
    barLeft + 140,
    W - colCount * colW - summaryColW - dividerGap
  );
  const summaryColX = barRight + summaryColW;
  const dividerX = summaryColX + dividerGap;
  const colX = (ci: number) => dividerX + (ci + 1) * colW - 6;

  const rowH = Math.min(78, Math.floor((H - ROWS_TOP - 70) / rows.length));
  const rowsBottom = ROWS_TOP + rows.length * rowH;

  const xValues = rows.map((r) => r.total);
  if (benchmarkLine) xValues.push(benchmarkLine.value);
  const xAxis = resolveAxis(xValues, {
    min: xMin,
    max: xMax,
    ticks: xTicks,
    includeZero: true,
    targetTicks: 4,
  });

  const toX = linearScale(xAxis.min, xAxis.max, barLeft, barRight);
  const zeroX = toX(0);
  const tickFormat: ValueFormat = { ...format, decimals: undefined };

  return (
    <ChartFrame {...frameProps}>
      <VerticalGrid
        ticks={xAxis.ticks}
        toX={toX}
        top={ROWS_TOP - 8}
        bottom={rowsBottom}
        format={tickFormat}
        emphasizeValue={0}
      />

      {benchmarkLine ? (
        <ReferenceLine
          orientation="vertical"
          pos={toX(benchmarkLine.value)}
          start={ROWS_TOP - 14}
          end={rowsBottom}
          label={benchmarkLine.label}
        />
      ) : null}

      <ChartText
        x={summaryColX}
        y={HEADER_Y - 6}
        textAnchor="end"
        fill={THEME.colors.ink}
        fontSize={17}
        fontWeight={700}
      >
        {summaryLabel}
      </ChartText>
      {summarySublabel ? (
        <ChartText
          x={summaryColX}
          y={HEADER_Y + 13}
          textAnchor="end"
          fill={THEME.colors.muted}
          fontSize={13}
          fontWeight={500}
        >
          {summarySublabel}
        </ChartText>
      ) : null}

      {columnLabels.map((col, ci) => (
        <g key={col}>
          <ChartText
            x={colX(ci)}
            y={HEADER_Y - 6}
            textAnchor="end"
            fill={THEME.colors.ink}
            fontSize={17}
            fontWeight={600}
          >
            {col}
          </ChartText>
          {columnSublabels[ci] ? (
            <ChartText
              x={colX(ci)}
              y={HEADER_Y + 13}
              textAnchor="end"
              fill={THEME.colors.muted}
              fontSize={13}
              fontWeight={500}
            >
              {columnSublabels[ci]}
            </ChartText>
          ) : null}
        </g>
      ))}

      <line
        x1={summaryColX - 72}
        x2={W}
        y1={ROWS_TOP - 14}
        y2={ROWS_TOP - 14}
        stroke={THEME.colors.grid}
        strokeWidth={1.25}
      />
      {colCount > 0 ? (
        <line
          x1={dividerX}
          x2={dividerX}
          y1={HEADER_Y - 16}
          y2={rowsBottom}
          stroke={THEME.colors.grid}
          strokeWidth={1.25}
        />
      ) : null}

      {rows.map((row, ri) => {
        const rowY = ROWS_TOP + ri * rowH;
        const midY = rowY + rowH / 2;
        const barX = Math.min(zeroX, toX(row.total));
        const barW = Math.max(4, Math.abs(toX(row.total) - zeroX));
        const isHighlight = row.role === "callout" || row.role === "benchmark";

        return (
          <g key={row.label}>
            {isHighlight ? (
              <rect
                x={-12}
                y={rowY + 4}
                width={W + 24}
                height={rowH - 8}
                rx={6}
                fill={
                  row.role === "callout"
                    ? THEME.colors.calloutBg
                    : THEME.colors.benchmarkBg
                }
              />
            ) : null}

            {ri > 0 ? (
              <line
                x1={0}
                x2={W}
                y1={rowY}
                y2={rowY}
                stroke={THEME.colors.gridSoft}
                strokeWidth={1}
              />
            ) : null}

            <ChartText
              x={0}
              y={row.sublabel ? midY - 2 : midY + 7}
              fill={row.role === "muted" ? THEME.colors.muted : THEME.colors.ink}
              fontSize={20}
              fontWeight={row.role === "muted" ? 600 : 700}
            >
              {row.label}
            </ChartText>
            {row.sublabel ? (
              <ChartText
                x={0}
                y={midY + 19}
                fill={THEME.colors.muted}
                fontSize={14}
                fontWeight={500}
              >
                {row.sublabel}
              </ChartText>
            ) : null}

            <rect
              x={barX}
              y={midY - BAR_H / 2}
              width={barW}
              height={BAR_H}
              rx={3}
              fill={row.total < 0 ? THEME.colors.negative : roleColor(row.role)}
            />

            <ChartText
              x={summaryColX}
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
            >
              {formatValue(row.total, format)}
            </ChartText>

            {row.cells.slice(0, colCount).map((val, ci) => {
              const cx = colX(ci);
              const isStandoutDrop = row.role === "callout" && val < 0;
              return (
                <g key={ci}>
                  {isStandoutDrop ? (
                    <rect
                      x={cx - 74}
                      y={midY - 17}
                      width={82}
                      height={34}
                      rx={5}
                      fill={THEME.colors.calloutHighlight}
                    />
                  ) : null}
                  <ChartText
                    x={cx}
                    y={midY + 7}
                    textAnchor="end"
                    fill={
                      val < 0
                        ? THEME.colors.negative
                        : row.role === "muted"
                          ? THEME.colors.muted
                          : THEME.colors.ink
                    }
                    fontSize={19}
                    fontWeight={val < 0 ? 700 : 500}
                  >
                    {formatValue(val, format)}
                  </ChartText>
                </g>
              );
            })}
          </g>
        );
      })}

      {footnote ? (
        <ChartText
          x={0}
          y={H - 12}
          fill={THEME.colors.muted}
          fontSize={16}
          fontWeight={500}
        >
          {footnote}
        </ChartText>
      ) : null}
    </ChartFrame>
  );
};
