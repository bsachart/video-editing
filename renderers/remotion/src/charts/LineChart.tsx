import React, { useId } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { CHART_VIEWBOX, THEME, roleColor } from "../theme";
import { TIMING, lerp, progress } from "../chart/motion";
import {
  ValueFormat,
  formatValue,
  linearScale,
  niceYearTicks,
  resolveAxis,
} from "../chart/scale";
import {
  BaseChartProps,
  ChartFrame,
  ChartText,
  HorizontalGrid,
  ReferenceLine,
  XAxisTicks,
} from "../chart/primitives";

export interface LinePoint {
  x: number;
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

export type LineChartProps = BaseChartProps & {
  series: LineSeries[];
  format?: ValueFormat;
  yMin?: number;
  yMax?: number;
  yTicks?: number[];
  xTicks?: number[];
  referenceLine?: { value: number; label?: string } | null;
  callout?: { startLabel?: string; deltaLabel?: string } | null;
  annotations?: LineAnnotation[];
  dynamicAxes?: boolean;
};

const DEFAULT_FORMAT: ValueFormat = { suffix: "%" };

export const LineChart: React.FC<LineChartProps> = ({
  series,
  format = DEFAULT_FORMAT,
  yMin,
  yMax,
  yTicks,
  xTicks,
  referenceLine,
  callout,
  annotations = [],
  dynamicAxes = true,
  ...frameProps
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const gradId = useId();

  const validSeries = series.filter((s) => s.points.length >= 2);
  if (validSeries.length === 0) return null;

  const isMulti = validSeries.length > 1;
  const hasDeltaBracket = Boolean(callout?.deltaLabel);
  const plot = {
    left: 68,
    right: isMulti
      ? CHART_VIEWBOX.width - 278
      : hasDeltaBracket
        ? CHART_VIEWBOX.width - 228
        : CHART_VIEWBOX.width - 104,
    top: 44,
    bottom: CHART_VIEWBOX.height - 68,
  };

  const allX = validSeries.flatMap((s) => s.points.map((p) => p.x));
  const allY = validSeries.flatMap((s) => s.points.map((p) => p.value));
  const xMin = Math.min(...allX);
  const xMax = Math.max(...allX);
  const yAxis = resolveAxis(allY, { min: yMin, max: yMax, ticks: yTicks });
  const resolvedXTicks = xTicks ?? niceYearTicks(xMin, xMax);

  const drawStart = Math.round(durationInFrames * TIMING.line.drawStart);
  const drawEnd = Math.round(durationInFrames * TIMING.line.drawEnd);
  const calloutEnd = Math.round(durationInFrames * TIMING.line.calloutEnd);

  // Linear draw from 0.0s to 5.04s keeps visual momentum locked right into the audio drop
  const isStill = durationInFrames <= 1;
  const drawT = isStill
    ? 1
    : Math.max(0, Math.min(1, (frame - drawStart) / Math.max(1, drawEnd - drawStart)));
  const calloutAlpha = progress(frame, drawEnd, calloutEnd, durationInFrames);
  const landPulse =
    !isStill && frame >= drawEnd
      ? 1 + 0.42 * Math.exp(-(frame - drawEnd) / 8)
      : 1;

  // Dynamic X and Y axes (active for animations; stills always show full domain)
  const useDynamic = dynamicAxes && !isStill;
  const primaryPts = validSeries[0].points;
  const primaryCursor = drawT * (primaryPts.length - 1);
  const pIdx = Math.floor(primaryCursor);
  const pFrac = primaryCursor - pIdx;
  const pNext = Math.min(pIdx + 1, primaryPts.length - 1);
  const currentTipX = lerp(primaryPts[pIdx].x, primaryPts[pNext].x, pFrac);

  // X-axis expands smoothly rightward once the line passes the initial 28% window
  const minXSpan = (xMax - xMin) * 0.28;
  const currXMax = useDynamic ? Math.max(xMin + minXSpan, currentTipX) : xMax;

  // Smooth monotonic Y-axis ratchet (interpolated continuously across a damped running-max curve)
  let currYMax = yAxis.max;
  if (useDynamic) {
    const nPts = primaryPts.length;
    const minYCeiling = yAxis.min + (yAxis.max - yAxis.min) * 0.54;
    const rawCeil = new Array<number>(nPts);
    let peak = yAxis.min;
    for (let i = 0; i < nPts; i++) {
      for (const s of validSeries) {
        const si = Math.min(
          s.points.length - 1,
          Math.round((i / Math.max(1, nPts - 1)) * (s.points.length - 1))
        );
        if (s.points[si].value > peak) peak = s.points[si].value;
      }
      rawCeil[i] = Math.min(yAxis.max, Math.max(minYCeiling, peak * 1.12));
    }
    // Forward/backward Gaussian-like box smoothing so ceiling glides smoothly before new peaks
    const smoothCeil = new Array<number>(nPts);
    const radius = Math.max(4, Math.round(nPts * 0.06));
    for (let i = 0; i < nPts; i++) {
      let sum = 0;
      let cnt = 0;
      for (let j = Math.max(0, i - radius); j <= Math.min(nPts - 1, i + radius); j++) {
        sum += rawCeil[j];
        cnt++;
      }
      smoothCeil[i] = Math.max(rawCeil[i], sum / cnt);
    }
    const baseY = lerp(smoothCeil[pIdx], smoothCeil[pNext], pFrac);
    const endBlend = Math.max(0, Math.min(1, (drawT - 0.86) / 0.14));
    currYMax = lerp(baseY, yAxis.max, endBlend);
  }

  const toX = linearScale(xMin, currXMax, plot.left, plot.right);
  const toY = linearScale(yAxis.min, currYMax, plot.bottom, plot.top);

  const visibleYTicks = yAxis.ticks.filter((t) => t <= currYMax + 1e-6);
  const visibleXTicks = resolvedXTicks
    .filter((yr) => yr >= xMin && yr <= currXMax)
    .map((yr) => ({ x: toX(yr), label: yr }));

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
    if (frac > 0) coords.push(`${tipPx.toFixed(1)},${tipPy.toFixed(1)}`);

    const linePath = `M ${coords.join(" L ")}`;
    const areaPath = `${linePath} L ${tipPx.toFixed(1)},${plot.bottom} L ${toX(
      s.points[0].x
    ).toFixed(1)},${plot.bottom} Z`;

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

  const primary = validSeries[0];
  const tipFormat: ValueFormat = { ...format, decimals: format.decimals ?? 1 };
  const maxTipX = Math.max(...computed.map((c) => c.tipXVal));

  // Single series -> start-to-end change; multi-series -> first-to-last series gap
  const bracketY1 = isMulti ? computed[0].endY : toY(primary.points[0].value);
  const bracketY2 = isMulti
    ? computed[computed.length - 1].endY
    : computed[0].endY;
  const bracketX = isMulti ? plot.right + 16 : plot.right + 106;

  return (
    <ChartFrame {...frameProps}>
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={THEME.colors.accent} stopOpacity="0.12" />
          <stop offset="100%" stopColor={THEME.colors.accent} stopOpacity="0.0" />
        </linearGradient>
      </defs>

      <HorizontalGrid
        ticks={visibleYTicks}
        toY={toY}
        plot={plot}
        format={format}
        emphasizeValue={yAxis.min}
        emphasisColor={THEME.colors.axis}
        emphasisWidth={1.5}
      />

      <XAxisTicks ticks={visibleXTicks} bottom={plot.bottom} />

      {referenceLine ? (
        <ReferenceLine
          orientation="horizontal"
          pos={toY(referenceLine.value)}
          start={plot.left}
          end={plot.right}
          label={referenceLine.label}
          color={THEME.colors.accent}
          labelColor={THEME.colors.accent}
          opacity={calloutAlpha}
        />
      ) : null}

      {!isMulti ? <path d={computed[0].areaPath} fill={`url(#${gradId})`} /> : null}

      {computed.map((c, idx) => {
        const stroke = roleColor(c.series.role);
        const dotFill = !isMulti ? THEME.colors.accent : stroke;
        const valStr = formatValue(c.tipVal, tipFormat);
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
              r={6 * landPulse}
              fill={dotFill}
              stroke={THEME.colors.bg}
              strokeWidth={2.5}
            />
            <ChartText
              x={c.tipPx + (isMulti ? 36 : 14)}
              y={c.tipPy + 7}
              fill={dotFill}
              fontSize={isMulti ? 20 : 25}
              fontWeight={700}
            >
              {labelText}
            </ChartText>
          </g>
        );
      })}

      {!isMulti && callout?.startLabel ? (
        <g>
          <circle
            cx={toX(primary.points[0].x)}
            cy={toY(primary.points[0].value)}
            r={4.5}
            fill={THEME.colors.ink}
          />
          <ChartText
            x={toX(primary.points[0].x) + 10}
            y={toY(primary.points[0].value) + 28}
            fill={THEME.colors.muted}
            fontSize={18}
            fontWeight={600}
          >
            {callout.startLabel}
          </ChartText>
        </g>
      ) : null}

      {annotations.map((ann) => {
        if (maxTipX < ann.x) return null;
        const ax = toX(ann.x);
        const ay = toY(ann.value);
        const isBelow = ann.position === "below";
        return (
          <g key={ann.label}>
            <circle cx={ax} cy={ay} r={4.5} fill={THEME.colors.ink} />
            <ChartText
              x={ax}
              y={isBelow ? ay + 26 : ay - 16}
              textAnchor="middle"
              fill={THEME.colors.muted}
              stroke={THEME.colors.bg}
              strokeWidth={4}
              paintOrder="stroke"
              fontSize={18}
              fontWeight={600}
            >
              {ann.label}
            </ChartText>
          </g>
        );
      })}

      {callout?.deltaLabel ? (
        <g opacity={calloutAlpha}>
          {!isMulti ? (
            <line
              x1={plot.left}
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
          <ChartText
            x={bracketX + 20}
            y={(bracketY1 + bracketY2) / 2 + 6}
            fill={THEME.colors.muted}
            fontSize={19}
            fontWeight={700}
          >
            {callout.deltaLabel}
          </ChartText>
        </g>
      ) : null}
    </ChartFrame>
  );
};
