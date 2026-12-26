import React from "react";
import { Audio, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ChartFrame, SourceAttribution } from "./ChartFrame";
import { THEME, clamp01, easeOutCubic, lerp } from "../theme";

export interface LinePoint {
  x: number; // fractional year, e.g. 2000.25
  label: string;
  value: number;
}

export interface LineSeries {
  name?: string;
  role: "ink" | "accent";
  points: LinePoint[];
}

export interface LineAnnotation {
  x: number;
  value: number;
  label: string;
  position?: "above" | "below";
}

export interface LineChartProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  series: LineSeries[];
  unit: string;
  yMin: number;
  yMax: number;
  yTicks: number[];
  xTicks: number[];
  referenceLine?: { value: number; label?: string };
  callout?: {
    startLabel?: string;
    deltaLabel?: string;
  };
  annotations?: LineAnnotation[];
  audioFile?: string | null;
}

const W = 928;
const H = 690;
const PLOT_TOP = 44;
const PLOT_BOTTOM = 622;
const PLOT_LEFT = 68;
const PLOT_H = PLOT_BOTTOM - PLOT_TOP;

export const LineChart: React.FC<LineChartProps> = ({
  title,
  subtitle,
  source,
  series,
  unit,
  yMin,
  yMax,
  yTicks,
  xTicks,
  referenceLine,
  callout,
  annotations = [],
  audioFile = null,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const validSeries = series.filter((s) => s.points.length >= 2);
  if (validSeries.length === 0) return null;

  const isMulti = validSeries.length > 1;
  const hasDeltaBracket = Boolean(callout?.deltaLabel);
  const PLOT = {
    left: PLOT_LEFT,
    right: isMulti ? 650 : hasDeltaBracket ? 700 : 824,
    top: PLOT_TOP,
    bottom: PLOT_BOTTOM,
  };
  const PLOT_W = PLOT.right - PLOT.left;

  const allX = validSeries.flatMap((s) => s.points.map((p) => p.x));
  const xMin = Math.min(...allX);
  const xMax = Math.max(...allX);

  const toX = (x: number) =>
    PLOT.left + ((x - xMin) / (xMax - xMin || 1)) * PLOT_W;
  const toY = (v: number) =>
    PLOT.bottom - ((v - yMin) / (yMax - yMin || 1)) * PLOT_H;

  const drawStart = Math.round(durationInFrames * 0.08);
  const drawEnd = Math.round(durationInFrames * 0.72);
  const drawT = easeOutCubic(
    clamp01((frame - drawStart) / Math.max(1, drawEnd - drawStart))
  );

  const calloutStart = drawEnd;
  const calloutEnd = Math.round(durationInFrames * 0.84);
  const calloutAlpha = easeOutCubic(
    clamp01((frame - calloutStart) / Math.max(1, calloutEnd - calloutStart))
  );

  const primary = validSeries[0];

  const computed = validSeries.map((s) => {
    const cursor = drawT * (s.points.length - 1);
    const idx = Math.floor(cursor);
    const frac = cursor - idx;
    const nextIdx = Math.min(idx + 1, s.points.length - 1);

    const tipXVal = lerp(s.points[idx].x, s.points[nextIdx].x, frac);
    const tipVal = lerp(s.points[idx].value, s.points[nextIdx].value, frac);
    const tipPx = toX(tipXVal);
    const tipPy = toY(tipVal);

    const coords = s.points
      .slice(0, idx + 1)
      .map((p) => `${toX(p.x).toFixed(1)},${toY(p.value).toFixed(1)}`);
    if (frac > 0) {
      coords.push(`${tipPx.toFixed(1)},${tipPy.toFixed(1)}`);
    }

    const linePath = `M ${coords.join(" L ")}`;
    const areaPath = `${linePath} L ${tipPx.toFixed(1)},${PLOT.bottom} L ${toX(
      s.points[0].x
    ).toFixed(1)},${PLOT.bottom} Z`;

    return {
      series: s,
      tipXVal,
      tipVal,
      tipPx,
      tipPy,
      linePath,
      areaPath,
      endY: toY(s.points[s.points.length - 1].value),
    };
  });

  // Think-Cell bracket endpoints:
  // Single series -> start value to end value; Multi series -> series[0] end to series[1] end
  const bracketY1 = isMulti
    ? computed[0].endY
    : toY(primary.points[0].value);
  const bracketY2 = isMulti
    ? computed[1].endY
    : computed[0].endY;
  const bracketX = isMulti ? PLOT.right + 16 : PLOT.right + 106;

  return (
    <ChartFrame title={title} subtitle={subtitle} source={source}>
      {audioFile ? <Audio src={staticFile(audioFile)} /> : null}
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <defs>
          <linearGradient id="areaFade" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={THEME.colors.accent} stopOpacity="0.12" />
            <stop offset="100%" stopColor={THEME.colors.accent} stopOpacity="0.0" />
          </linearGradient>
        </defs>

        {/* Horizontal gridlines and Y ticks */}
        {yTicks.map((tick) => {
          const y = toY(tick);
          return (
            <g key={tick}>
              <line
                x1={PLOT.left}
                x2={PLOT.right}
                y1={y}
                y2={y}
                stroke={tick === yMin ? THEME.colors.axis : THEME.colors.grid}
                strokeWidth={tick === yMin ? 1.5 : 1}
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
                {tick}
                {unit}
              </text>
            </g>
          );
        })}

        {/* X ticks */}
        {xTicks.map((yr) => {
          const x = toX(yr);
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

        {/* Optional dashed reference line */}
        {referenceLine ? (
          <g opacity={calloutAlpha}>
            <line
              x1={PLOT.left}
              x2={PLOT.right}
              y1={toY(referenceLine.value)}
              y2={toY(referenceLine.value)}
              stroke={THEME.colors.accent}
              strokeWidth={1.5}
              strokeDasharray="6 6"
            />
            {referenceLine.label ? (
              <text
                x={PLOT.left + 8}
                y={toY(referenceLine.value) - 10}
                fill={THEME.colors.accent}
                fontSize={17}
                fontWeight={600}
                fontFamily={THEME.fonts.sans}
              >
                {referenceLine.label}
              </text>
            ) : null}
          </g>
        ) : null}

        {/* Area fill only for single-series charts */}
        {!isMulti ? <path d={computed[0].areaPath} fill="url(#areaFade)" /> : null}

        {/* Series lines + live tracking tips */}
        {computed.map((c, idx) => {
          const stroke =
            c.series.role === "accent" ? THEME.colors.accent : THEME.colors.ink;
          const dotFill = !isMulti ? THEME.colors.accent : stroke;
          const valStr = `${c.tipVal.toFixed(1)}${unit}`;
          const labelText = c.series.name ? `${c.series.name}: ${valStr}` : valStr;

          return (
            <g key={c.series.name ?? idx}>
              <path
                d={c.linePath}
                fill="none"
                stroke={stroke}
                strokeWidth={3.5}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <circle
                cx={c.tipPx}
                cy={c.tipPy}
                r={6}
                fill={dotFill}
                stroke={THEME.colors.bg}
                strokeWidth={2.5}
              />
              <text
                x={c.tipPx + (isMulti ? 36 : 14)}
                y={c.tipPy + 7}
                fill={dotFill}
                fontSize={isMulti ? 20 : 25}
                fontWeight={700}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {labelText}
              </text>
            </g>
          );
        })}

        {/* Start anchor for single-series charts */}
        {!isMulti && callout?.startLabel ? (
          <g>
            <circle
              cx={toX(primary.points[0].x)}
              cy={toY(primary.points[0].value)}
              r={4.5}
              fill={THEME.colors.ink}
            />
            <text
              x={toX(primary.points[0].x) + 10}
              y={toY(primary.points[0].value) + 28}
              fill={THEME.colors.muted}
              fontSize={18}
              fontWeight={600}
              fontFamily={THEME.fonts.sans}
              style={{ fontVariantNumeric: "tabular-nums" }}
            >
              {callout.startLabel}
            </text>
          </g>
        ) : null}

        {/* Milestone / peak annotations */}
        {annotations.map((ann) => {
          if (computed[0].tipXVal < ann.x) return null;
          const ax = toX(ann.x);
          const ay = toY(ann.value);
          const isBelow = ann.position === "below";
          return (
            <g key={ann.label}>
              <circle cx={ax} cy={ay} r={4.5} fill={THEME.colors.ink} />
              <text
                x={ax}
                y={isBelow ? ay + 26 : ay - 16}
                textAnchor="middle"
                fill={THEME.colors.muted}
                stroke={THEME.colors.bg}
                strokeWidth={4}
                paintOrder="stroke"
                fontSize={18}
                fontWeight={600}
                fontFamily={THEME.fonts.sans}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {ann.label}
              </text>
            </g>
          );
        })}

        {/* Think-Cell hairline gap/delta bracket */}
        {callout?.deltaLabel ? (
          <g opacity={calloutAlpha}>
            {!isMulti ? (
              <line
                x1={PLOT.left}
                x2={bracketX}
                y1={bracketY1}
                y2={bracketY1}
                stroke={THEME.colors.grid}
                strokeWidth={1.25}
                strokeDasharray="4 4"
              />
            ) : null}
            <path
              d={`M ${bracketX} ${bracketY1} L ${bracketX + 10} ${bracketY1} L ${
                bracketX + 10
              } ${bracketY2} L ${bracketX} ${bracketY2}`}
              fill="none"
              stroke={THEME.colors.muted}
              strokeWidth={1.75}
            />
            <text
              x={bracketX + 20}
              y={(bracketY1 + bracketY2) / 2 + 6}
              fill={THEME.colors.muted}
              fontSize={19}
              fontWeight={700}
              fontFamily={THEME.fonts.sans}
              style={{ fontVariantNumeric: "tabular-nums" }}
            >
              {callout.deltaLabel}
            </text>
          </g>
        ) : null}
      </svg>
    </ChartFrame>
  );
};
