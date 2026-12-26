import React from "react";
import { ChartFrame, SourceAttribution } from "./ChartFrame";
import { THEME } from "../theme";

export interface ClusteredGroup {
  label: string;
  sublabel?: string;
  values: number[]; // progressive cumulative values (e.g. [Q1, Q1-Q2, Q1-Q3])
  isBenchmark?: boolean;
}

export interface ClusteredBarProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  seriesLabels: string[];
  groups: ClusteredGroup[];
  yMin: number;
  yMax: number;
  yTicks: number[];
  benchmarkLine?: {
    value: number;
    label: string;
  };
}

const W = 928;
const H = 690;
const PLOT = { left: 70, right: 904, top: 82, bottom: 584 };
const PLOT_W = PLOT.right - PLOT.left;
const PLOT_H = PLOT.bottom - PLOT.top;

export const ClusteredBar: React.FC<ClusteredBarProps> = ({
  title,
  subtitle,
  source,
  seriesLabels,
  groups,
  yMin,
  yMax,
  yTicks,
  benchmarkLine,
}) => {
  if (groups.length === 0 || seriesLabels.length === 0) return null;

  const toY = (v: number) =>
    PLOT.bottom - ((v - yMin) / (yMax - yMin || 1)) * PLOT_H;
  const zeroY = toY(0);

  const hasBenchmark = Boolean(groups[0]?.isBenchmark);
  const dividerGap = hasBenchmark ? 34 : 0;
  const usableW = PLOT_W - dividerGap;
  const slotW = usableW / groups.length;

  const barCount = seriesLabels.length;
  const intraGap = 5;
  const clusterW = Math.min(98, slotW * 0.68);
  const barW = (clusterW - intraGap * (barCount - 1)) / barCount;

  // Progressive visual weight: Q1 light muted -> Q1-Q2 medium muted -> Q1-Q3 accent (or ink for benchmark)
  const seriesColor = (si: number, isBenchmark: boolean) => {
    if (si === 0) return THEME.colors.barMuted;
    if (si === 1) return "#8E939E";
    return isBenchmark ? THEME.colors.ink : THEME.colors.accent;
  };

  const groupCenterX = (gi: number) => {
    const extra = hasBenchmark && gi > 0 ? dividerGap : 0;
    return PLOT.left + extra + gi * slotW + slotW / 2;
  };

  const dividerX = PLOT.left + slotW + dividerGap / 2;

  return (
    <ChartFrame title={title} subtitle={subtitle} source={source}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {/* Compact inline legend */}
        <g transform={`translate(${PLOT.left}, 16)`}>
          {seriesLabels.map((lbl, idx) => {
            const xOff = idx * 170;
            const fill =
              idx === 0
                ? THEME.colors.barMuted
                : idx === 1
                  ? "#8E939E"
                  : THEME.colors.accent;
            return (
              <g key={lbl} transform={`translate(${xOff}, 0)`}>
                <rect x={0} y={0} width={15} height={15} rx={3} fill={fill} />
                <text
                  x={23}
                  y={13}
                  fill={THEME.colors.ink}
                  fontSize={18}
                  fontWeight={600}
                  fontFamily={THEME.fonts.sans}
                >
                  {lbl}
                </text>
              </g>
            );
          })}
        </g>

        {/* Horizontal gridlines */}
        {yTicks.map((tick) => {
          const y = toY(tick);
          const isZero = tick === 0;
          const tickStr = tick === 0 ? "0%" : `+${tick}%`;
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
                {tickStr}
              </text>
            </g>
          );
        })}

        {/* Benchmark vertical separator */}
        {hasBenchmark ? (
          <line
            x1={dividerX}
            x2={dividerX}
            y1={PLOT.top + 8}
            y2={PLOT.bottom}
            stroke={THEME.colors.grid}
            strokeWidth={1.5}
          />
        ) : null}

        {/* Optional S&P 500 horizontal benchmark line */}
        {benchmarkLine ? (
          <g>
            <line
              x1={PLOT.left}
              x2={PLOT.right}
              y1={toY(benchmarkLine.value)}
              y2={toY(benchmarkLine.value)}
              stroke={THEME.colors.axis}
              strokeWidth={1.5}
              strokeDasharray="6 5"
            />
            <text
              x={PLOT.right}
              y={toY(benchmarkLine.value) - 10}
              textAnchor="end"
              fill={THEME.colors.muted}
              fontSize={17}
              fontWeight={600}
              fontFamily={THEME.fonts.sans}
              style={{ fontVariantNumeric: "tabular-nums" }}
            >
              {benchmarkLine.label}
            </text>
          </g>
        ) : null}

        {/* Side-by-side cumulative bars per group */}
        {groups.map((group, gi) => {
          const cx = groupCenterX(gi);
          const startX = cx - clusterW / 2;
          const lastIdx = group.values.length - 1;
          const lastVal = group.values[lastIdx];
          const lastX = startX + lastIdx * (barW + intraGap);
          const peakVal = Math.max(...group.values);
          const labelY = toY(peakVal) - 14;
          const isBench = Boolean(group.isBenchmark);

          return (
            <g key={group.label}>
              {group.values.map((val, si) => {
                const bx = startX + si * (barW + intraGap);
                const yTop = Math.min(zeroY, toY(val));
                const h = Math.max(2, Math.abs(toY(val) - zeroY));
                const fill =
                  val < 0
                    ? THEME.colors.negative
                    : seriesColor(si, isBench);
                return (
                  <rect
                    key={si}
                    x={bx}
                    y={yTop}
                    width={barW}
                    height={h}
                    rx={2.5}
                    fill={fill}
                  />
                );
              })}

              {/* Label only the final Q1-Q3 YTD value, positioned cleanly above the cluster peak */}
              <text
                x={cx}
                y={labelY}
                textAnchor="middle"
                fill={isBench ? THEME.colors.ink : THEME.colors.accent}
                stroke={THEME.colors.bg}
                strokeWidth={5}
                paintOrder="stroke"
                fontSize={21}
                fontWeight={700}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {`${lastVal >= 0 ? "+" : "−"}${Math.abs(lastVal).toFixed(1)}%`}
              </text>

              {/* Group X-axis label */}
              <text
                x={cx}
                y={PLOT.bottom + 34}
                textAnchor="middle"
                fill={THEME.colors.ink}
                fontSize={18}
                fontWeight={isBench ? 700 : 600}
                fontFamily={THEME.fonts.sans}
              >
                {group.label}
              </text>
              {group.sublabel ? (
                <text
                  x={cx}
                  y={PLOT.bottom + 56}
                  textAnchor="middle"
                  fill={THEME.colors.muted}
                  fontSize={15}
                  fontWeight={500}
                  fontFamily={THEME.fonts.sans}
                >
                  {group.sublabel}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
    </ChartFrame>
  );
};
