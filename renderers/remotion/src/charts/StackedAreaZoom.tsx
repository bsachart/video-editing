import React, { useId } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { CHART_VIEWBOX, DataRole, getPalette, roleColor } from "../theme";
import {
  TIMING,
  clamp01,
  easeInOutCubic,
  easeOutCubic,
  lerp,
} from "../chart/motion";
import {
  ValueFormat,
  formatValue,
  linearScale,
  niceCeiling,
  niceTicks,
  niceYearTicks,
} from "../chart/scale";
import {
  BaseChartProps,
  ChartFrame,
  ChartText,
  HorizontalGrid,
  XAxisTicks,
} from "../chart/primitives";

export interface CohortLayer {
  id: string;
  name: string;
  cumulativeBadge: string;
  stageTitle?: string;
  role: DataRole;
  endLabel: string;
  yMaxTarget?: number;
  values: number[];
}

export type StackedAreaZoomProps = BaseChartProps & {
  years: number[];
  xTicks?: number[];
  format?: ValueFormat;
  layers: CohortLayer[];
};

const DEFAULT_FORMAT: ValueFormat = { compactDollars: true };

export const StackedAreaZoom: React.FC<StackedAreaZoomProps> = ({
  years,
  xTicks,
  format = DEFAULT_FORMAT,
  layers,
  ...frameProps
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const clipId = useId();
  const colors = getPalette(frameProps.palette);

  if (years.length < 2 || layers.length === 0) return null;

  const plot = {
    left: 84,
    right: CHART_VIEWBOX.width - 274,
    top: 38,
    bottom: CHART_VIEWBOX.height - 68,
  };
  const plotW = plot.right - plot.left;
  const plotH = plot.bottom - plot.top;

  // Derive stage ceilings automatically when omitted, guarded > 0 for log zoom
  const n = years.length;
  const stageCeilings: number[] = [];
  const runningPeak = new Array<number>(n).fill(0);
  for (const layer of layers) {
    let maxCum = 0;
    for (let i = 0; i < n; i++) {
      runningPeak[i] += layer.values[i] ?? 0;
      if (runningPeak[i] > maxCum) maxCum = runningPeak[i];
    }
    stageCeilings.push(Math.max(1e-6, layer.yMaxTarget ?? niceCeiling(maxCum)));
  }

  const isStill = durationInFrames <= 1;
  const activeDuration = durationInFrames * TIMING.stacked_area_zoom.activeFraction;
  const beatLen = activeDuration / layers.length;
  const transitionFrames = Math.round(fps * TIMING.stacked_area_zoom.transitionSec);

  const activeStage = isStill
    ? layers.length - 1
    : Math.min(layers.length - 1, Math.floor(frame / beatLen));
  const localFrame = frame - activeStage * beatLen;
  // Snappy easeOutQuart with zero delay so each zoom & layer lands right on the downbeat
  const rawT = clamp01(localFrame / Math.max(1, transitionFrames));
  const stageT = isStill ? 1 : 1 - Math.pow(1 - rawT, 4);

  const prevYMax =
    activeStage === 0 ? stageCeilings[0] : stageCeilings[activeStage - 1];
  const targetYMax = stageCeilings[activeStage];
  const currYMax =
    activeStage === 0
      ? targetYMax
      : Math.exp(lerp(Math.log(prevYMax), Math.log(targetYMax), stageT));

  const beat0RevealT =
    isStill || activeStage > 0
      ? 1
      : clamp01(frame / Math.max(1, fps * TIMING.stacked_area_zoom.beat0RevealSec));

  // Dynamic X-axis during Beat 0 (Bottom 50%): expands smoothly from early years to 2026
  const xMin = years[0];
  const xMaxFull = years[n - 1];
  const minXSpan = (xMaxFull - xMin) * 0.28;
  const tipYear = lerp(xMin, xMaxFull, beat0RevealT);
  const currXMax =
    isStill || activeStage > 0 ? xMaxFull : Math.max(xMin + minXSpan, tipYear);

  const toX = linearScale(xMin, currXMax, plot.left, plot.right);
  const toY = linearScale(0, currYMax, plot.bottom, plot.top);

  const layerScale = layers.map((_, idx) => {
    if (isStill || idx < activeStage) return 1;
    if (idx > activeStage) return 0;
    return idx === 0 ? 1 : stageT;
  });

  // Number of quarters drawn during Beat 0 (smooth fractional tip)
  const b0Cursor = beat0RevealT * (n - 1);
  const b0EndIdx = Math.floor(b0Cursor);
  const b0Frac = b0Cursor - b0EndIdx;
  const b0NextIdx = Math.min(b0EndIdx + 1, n - 1);

  const prevTop = new Array<number>(n).fill(0);
  const polygons: {
    layer: CohortLayer;
    idx: number;
    color: string;
    path: string;
    midEndY: number;
    alpha: number;
  }[] = [];

  for (let idx = 0; idx < layers.length; idx++) {
    const scale = layerScale[idx];
    if (scale <= 0.001) continue;
    const layer = layers[idx];
    const currTop = new Array<number>(n);
    for (let i = 0; i < n; i++) {
      currTop[i] = prevTop[i] + (layer.values[i] ?? 0) * scale;
    }

    const lastI = activeStage === 0 && !isStill ? b0EndIdx : n - 1;
    const topPtsArr = currTop
      .slice(0, lastI + 1)
      .map((v, i) => `${toX(years[i]).toFixed(1)},${toY(v).toFixed(1)}`);
    const botPtsArr = prevTop
      .slice(0, lastI + 1)
      .map((v, i) => `${toX(years[i]).toFixed(1)},${toY(v).toFixed(1)}`);

    let endPrev = prevTop[lastI];
    let endCurr = currTop[lastI];
    if (activeStage === 0 && !isStill && b0Frac > 0) {
      const tx = toX(lerp(years[b0EndIdx], years[b0NextIdx], b0Frac)).toFixed(1);
      endPrev = lerp(prevTop[b0EndIdx], prevTop[b0NextIdx], b0Frac);
      endCurr = lerp(currTop[b0EndIdx], currTop[b0NextIdx], b0Frac);
      topPtsArr.push(`${tx},${toY(endCurr).toFixed(1)}`);
      botPtsArr.push(`${tx},${toY(endPrev).toFixed(1)}`);
    }

    const topPts = topPtsArr.join(" L ");
    const botPts = botPtsArr.reverse().join(" L ");

    polygons.push({
      layer,
      idx,
      color: roleColor(layer.role, colors),
      path: `M ${topPts} L ${botPts} Z`,
      midEndY: (toY(endPrev) + toY(endCurr)) / 2,
      alpha: idx === 0 ? clamp01(beat0RevealT * 2.2) : clamp01(scale * 1.4),
    });

    for (let i = 0; i < n; i++) prevTop[i] = currTop[i];
  }

  // Push colliding right-side labels apart by >= 38px
  const labels = polygons.map((p) => ({
    ...p,
    labelY: Math.min(plot.bottom - 8, p.midEndY),
  }));
  labels.sort((a, b) => b.labelY - a.labelY);
  for (let i = 1; i < labels.length; i++) {
    if (labels[i - 1].labelY - labels[i].labelY < 38) {
      labels[i].labelY = labels[i - 1].labelY - 38;
    }
  }

  const prevTicks =
    activeStage > 0 ? niceTicks(0, prevYMax, 5).filter((t) => t > 0) : [];
  const currTicks = niceTicks(0, targetYMax, 5).filter((t) => t > 0);
  const labelFadeT = isStill
    ? 1
    : activeStage === 0
      ? easeOutCubic(clamp01((beat0RevealT - 0.65) / 0.35))
      : easeOutCubic(clamp01((stageT - 0.35) / 0.65));

  const resolvedXTicks = (xTicks ?? niceYearTicks(xMin, xMaxFull)).filter(
    (yr) => yr >= xMin && yr <= currXMax
  );
  const clipY: [number, number] = [plot.top - 10, plot.bottom - 14];

  // Zoomed inset box for Bottom 50% appears only at the end, after Top 1% has landed (and on stills)
  const isFinalStage = isStill || activeStage === layers.length - 1;
  const insetDelayFrames = Math.round(fps * 1.15);
  const insetFadeFrames = Math.round(fps * 0.45);
  const insetAlpha = isStill
    ? 1
    : isFinalStage
      ? easeOutCubic(clamp01((localFrame - insetDelayFrames) / Math.max(1, insetFadeFrames)))
      : 0;
  const insetLayer = layers[0];
  const insetColor = roleColor(insetLayer.role);
  const insetBox = { x: plot.left + 58, y: plot.top + 32, w: 326, h: 184 };
  const insetMaxVal = Math.max(...insetLayer.values, 0.01);
  const insetYMax = niceCeiling(insetMaxVal);
  const toInsetX = linearScale(xMin, xMaxFull, insetBox.x, insetBox.x + insetBox.w);
  const toInsetY = linearScale(0, insetYMax, insetBox.y + insetBox.h, insetBox.y + 10);
  const insetLinePts = insetLayer.values
    .map((v, i) => `${toInsetX(years[i]).toFixed(1)},${toInsetY(v).toFixed(1)}`)
    .join(" L ");
  const insetAreaPath = `M ${insetLinePts} L ${toInsetX(xMaxFull).toFixed(1)},${(
    insetBox.y + insetBox.h
  ).toFixed(1)} L ${toInsetX(xMin).toFixed(1)},${(insetBox.y + insetBox.h).toFixed(1)} Z`;
  const insetEndX = toInsetX(xMaxFull);
  const insetEndY = toInsetY(insetLayer.values[n - 1] ?? 0);
  const mainBottomEndY = toY(insetLayer.values[n - 1] ?? 0);

  return (
    <ChartFrame
      {...frameProps}
      title={layers[activeStage].stageTitle ?? frameProps.title}
      badge={layers[activeStage].cumulativeBadge}
    >
      <defs>
        <clipPath id={clipId}>
          <rect
            x={plot.left}
            y={plot.top - 24}
            width={plotW + 2}
            height={plotH + 26}
          />
        </clipPath>
      </defs>

      <HorizontalGrid
        ticks={prevTicks}
        toY={toY}
        plot={plot}
        format={format}
        opacity={(1 - stageT) * 0.9}
        clipY={clipY}
        keyPrefix="prev"
      />
      <HorizontalGrid
        ticks={currTicks}
        toY={toY}
        plot={plot}
        format={format}
        opacity={activeStage === 0 ? 1 : stageT}
        clipY={clipY}
        keyPrefix="curr"
      />

      {/* Baseline $0 axis */}
      <line
        x1={plot.left}
        x2={plot.right}
        y1={plot.bottom}
        y2={plot.bottom}
        stroke={colors.ink}
        strokeWidth={1.75}
      />
      <ChartText
        x={plot.left - 14}
        y={plot.bottom + 6}
        textAnchor="end"
        fill={colors.muted}
        fontSize={19}
        fontWeight={500}
      >
        {formatValue(0, format)}
      </ChartText>

      <g clipPath={`url(#${clipId})`}>
        {polygons.map((p) => (
          <path key={p.layer.id} d={p.path} fill={p.color} opacity={p.alpha} />
        ))}
      </g>

      {/* Zoomed inset callout for Bottom 50% on final stage and still */}
      {insetAlpha > 0.01 ? (
        <g opacity={insetAlpha}>
          {/* Leader line from inset corner to Bottom 50% floor sliver */}
          <line
            x1={insetBox.x + insetBox.w}
            y1={insetBox.y + insetBox.h}
            x2={plot.right}
            y2={mainBottomEndY}
            stroke={insetColor}
            strokeWidth={1.5}
            opacity={0.85}
          />
          <circle cx={plot.right} cy={mainBottomEndY} r={3.5} fill={insetColor} />

          {/* Inset title */}
          <ChartText
            x={insetBox.x}
            y={insetBox.y - 12}
            fill={colors.ink}
            fontSize={16}
            fontWeight={700}
          >
            {insetLayer.name} (own scale)
          </ChartText>

          {/* Inset frame */}
          <rect
            x={insetBox.x}
            y={insetBox.y}
            width={insetBox.w}
            height={insetBox.h}
            rx={4}
            fill="#FCFBF8"
            stroke={colors.grid}
            strokeWidth={1.25}
          />

          {/* Inset Y-ticks ($0 and $200B) */}
          {[0, 0.2].map((tk) => {
            const ty = toInsetY(tk);
            return (
              <g key={`inset-y-${tk}`}>
                <line
                  x1={insetBox.x}
                  x2={insetBox.x + insetBox.w}
                  y1={ty}
                  y2={ty}
                  stroke={colors.gridSoft}
                  strokeWidth={1}
                />
                <ChartText
                  x={insetBox.x - 8}
                  y={ty + 5}
                  textAnchor="end"
                  fill={colors.muted}
                  fontSize={14}
                  fontWeight={500}
                >
                  {formatValue(tk, format)}
                </ChartText>
              </g>
            );
          })}

          {/* Inset X-ticks */}
          {[1990, 2000, 2010, 2020].map((yr) => (
            <ChartText
              key={`inset-x-${yr}`}
              x={toInsetX(yr)}
              y={insetBox.y + insetBox.h + 18}
              textAnchor="middle"
              fill={colors.muted}
              fontSize={13}
              fontWeight={500}
            >
              {yr}
            </ChartText>
          ))}

          {/* Inset area + line + endpoint */}
          <path d={insetAreaPath} fill={insetColor} opacity={0.14} />
          <path
            d={`M ${insetLinePts}`}
            fill="none"
            stroke={insetColor}
            strokeWidth={2.25}
            strokeLinejoin="round"
          />
          <circle cx={insetEndX} cy={insetEndY} r={3.5} fill={insetColor} />
          <ChartText
            x={insetEndX - 10}
            y={insetEndY - 12}
            textAnchor="end"
            fill={insetColor}
            fontSize={16}
            fontWeight={700}
          >
            {insetLayer.endLabel.split(" ")[0]}
          </ChartText>
        </g>
      ) : null}

      {labels.map((lp) => (
        <g key={lp.layer.id} opacity={lp.idx === activeStage ? labelFadeT : 1}>
          <line
            x1={plot.right + 4}
            x2={plot.right + 14}
            y1={lp.midEndY}
            y2={lp.labelY}
            stroke={lp.color}
            strokeWidth={1.5}
            opacity={0.6}
          />
          <ChartText
            x={plot.right + 20}
            y={lp.labelY + 6}
            fill={lp.color}
            fontSize={19}
            fontWeight={700}
          >
            {lp.layer.name}: {lp.layer.endLabel}
          </ChartText>
        </g>
      ))}

      <XAxisTicks
        ticks={resolvedXTicks.map((yr) => ({ x: toX(yr), label: yr }))}
        bottom={plot.bottom}
      />
    </ChartFrame>
  );
};
