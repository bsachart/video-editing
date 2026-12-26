import React from "react";
import { ChartFrame, SourceAttribution } from "./ChartFrame";
import { THEME } from "../theme";

export interface WaterfallGroup {
  label: string;
  sublabel?: string;
  qoq: number[]; // quarterly % changes: [Q1, Q2, Q3]
  isBenchmark?: boolean;
}

export interface WaterfallClusterProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  stepLabels: string[]; // e.g. ["Q1", "Q2", "Q3"]
  groups: WaterfallGroup[];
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
const PLOT = { left: 70, right: 904, top: 82, bottom: 562 };
const PLOT_W = PLOT.right - PLOT.left;
const PLOT_H = PLOT.bottom - PLOT.top;

/**
 * Think-Cell style mini waterfall (bridge) per group.
 * Each quarter floats from the prior quarter's cumulative level so both
 * QoQ direction (blue up / red down) and cumulative YTD total read at once.
 */
export const WaterfallCluster: React.FC<WaterfallClusterProps> = ({
  title,
  subtitle,
  source,
  stepLabels,
  groups,
  yMin,
  yMax,
  yTicks,
  benchmarkLine,
}) => {
  if (groups.length === 0 || stepLabels.length === 0) return null;

  const toY = (v: number) =>
    PLOT.bottom - ((v - yMin) / (yMax - yMin || 1)) * PLOT_H;

  const hasBenchmark = Boolean(groups[0]?.isBenchmark);
  const dividerGap = hasBenchmark ? 34 : 0;
  const usableW = PLOT_W - dividerGap;
  const slotW = usableW / groups.length;

  const stepCount = stepLabels.length;
  const intraGap = 6;
  const clusterW = Math.min(118, slotW * 0.78);
  const barW = (clusterW - intraGap * (stepCount - 1)) / stepCount;

  const groupCenterX = (gi: number) => {
    const extra = hasBenchmark && gi > 0 ? dividerGap : 0;
    return PLOT.left + extra + gi * slotW + slotW / 2;
  };

  const dividerX = PLOT.left + slotW + dividerGap / 2;

  return (
    <ChartFrame title={title} subtitle={subtitle} source={source}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {/* Clean 3-item legend */}
        <g transform={`translate(${PLOT.left}, 16)`}>
          <rect x={0} y={0} width={15} height={15} rx={3} fill={THEME.colors.accent} />
          <text
            x={23}
            y={13}
            fill={THEME.colors.ink}
            fontSize={18}
            fontWeight={600}
            fontFamily={THEME.fonts.sans}
          >
            QoQ gain
          </text>

          <rect x={148} y={0} width={15} height={15} rx={3} fill={THEME.colors.negative} />
          <text
            x={171}
            y={13}
            fill={THEME.colors.ink}
            fontSize={18}
            fontWeight={600}
            fontFamily={THEME.fonts.sans}
          >
            QoQ drop
          </text>

          <line
            x1={302}
            x2={326}
            y1={8}
            y2={8}
            stroke={THEME.colors.ink}
            strokeWidth={3}
          />
          <text
            x={334}
            y={13}
            fill={THEME.colors.ink}
            fontSize={18}
            fontWeight={600}
            fontFamily={THEME.fonts.sans}
          >
            Q1–Q3 YTD total
          </text>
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

        {/* Optional S&P 500 YTD benchmark line */}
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

        {/* Floating QoQ waterfall bridges */}
        {groups.map((group, gi) => {
          const cx = groupCenterX(gi);
          const startX = cx - clusterW / 2;
          const isBench = Boolean(group.isBenchmark);

          // Compound each quarter sequentially so bar heights match exact YTD total
          let level = 1.0;
          const steps = group.qoq.map((q, si) => {
            const prevPct = (level - 1) * 100;
            level *= 1 + q / 100;
            const nextPct = (level - 1) * 100;
            return {
              si,
              q,
              from: prevPct,
              to: nextPct,
              x: startX + si * (barW + intraGap),
            };
          });

          const ytd = steps[steps.length - 1].to;
          const peakPct = Math.max(...steps.flatMap((s) => [s.from, s.to]));
          const hasLabelAbovePeak = steps.some((s) => {
            const h = Math.abs(toY(s.to) - toY(s.from));
            const yTop = Math.min(toY(s.from), toY(s.to));
            const nearFloor = yTop + h > PLOT.bottom - 22;
            const labelAbove = h < 32 && (s.q >= 0 || nearFloor);
            return labelAbove && Math.max(s.from, s.to) >= peakPct - 0.5;
          });
          const labelY = toY(peakPct) - (hasLabelAbovePeak ? 36 : 16);
          const lastStep = steps[steps.length - 1];
          const lastEndY = toY(ytd);

          return (
            <g key={group.label}>
              {/* Thin Think-Cell connector hairlines between consecutive quarters */}
              {steps.slice(0, -1).map((s, si) => {
                const next = steps[si + 1];
                const cy = toY(s.to);
                return (
                  <line
                    key={`conn-${si}`}
                    x1={s.x + barW}
                    x2={next.x}
                    y1={cy}
                    y2={cy}
                    stroke={THEME.colors.axis}
                    strokeWidth={1.25}
                  />
                );
              })}

              {/* Floating bars */}
              {steps.map((s) => {
                const y1 = toY(s.from);
                const y2 = toY(s.to);
                const yTop = Math.min(y1, y2);
                const h = Math.max(4, Math.abs(y2 - y1));
                const isNeg = s.q < 0;
                const fill = isNeg
                  ? THEME.colors.negative
                  : isBench
                  ? THEME.colors.ink
                  : THEME.colors.accent;

                const barMidY = yTop + h / 2 + 5;
                const qLabel = `${s.q >= 0 ? "+" : "−"}${Math.abs(s.q).toFixed(1)}`;
                const fitsInside = h >= 32;
                const nearFloor = yTop + h > PLOT.bottom - 22;
                const qLabelY = fitsInside
                  ? barMidY
                  : isNeg && !nearFloor
                  ? yTop + h + 16
                  : yTop - 7;
                const qLabelFill = fitsInside
                  ? THEME.colors.bg
                  : isNeg
                  ? THEME.colors.negative
                  : THEME.colors.muted;

                return (
                  <g key={`bar-${s.si}`}>
                    <rect
                      x={s.x}
                      y={yTop}
                      width={barW}
                      height={h}
                      rx={2}
                      fill={fill}
                    />
                    {/* Per-quarter QoQ change label */}
                    <text
                      x={s.x + barW / 2}
                      y={qLabelY}
                      textAnchor="middle"
                      fill={qLabelFill}
                      stroke={fitsInside ? "none" : THEME.colors.bg}
                      strokeWidth={fitsInside ? 0 : 4}
                      paintOrder="stroke"
                      fontSize={13}
                      fontWeight={700}
                      fontFamily={THEME.fonts.sans}
                      style={{ fontVariantNumeric: "tabular-nums" }}
                    >
                      {qLabel}
                    </text>
                    {/* Subtle Q1 / Q2 / Q3 sub-ticks directly under each bar */}
                    <text
                      x={s.x + barW / 2}
                      y={PLOT.bottom + 22}
                      textAnchor="middle"
                      fill={THEME.colors.muted}
                      fontSize={13}
                      fontWeight={600}
                      fontFamily={THEME.fonts.sans}
                    >
                      {stepLabels[s.si]}
                    </text>
                  </g>
                );
              })}

              {/* Crisp dark ending tick on Q3 showing final YTD level */}
              <line
                x1={lastStep.x - 3}
                x2={lastStep.x + barW + 3}
                y1={lastEndY}
                y2={lastEndY}
                stroke={THEME.colors.ink}
                strokeWidth={3}
              />

              {/* Cumulative YTD total cleanly above the cluster peak */}
              <text
                x={cx}
                y={labelY}
                textAnchor="middle"
                fill={THEME.colors.ink}
                stroke={THEME.colors.bg}
                strokeWidth={5}
                paintOrder="stroke"
                fontSize={21}
                fontWeight={700}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {`${ytd >= 0 ? "+" : "−"}${Math.abs(ytd).toFixed(1)}%`}
              </text>

              {/* Group label */}
              <text
                x={cx}
                y={PLOT.bottom + 52}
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
                  y={PLOT.bottom + 74}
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
