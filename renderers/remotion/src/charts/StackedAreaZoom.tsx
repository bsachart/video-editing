import React, { useId } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { CHART_VIEWBOX, DataRole, THEME, roleColor } from "../theme";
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

  const toX = linearScale(years[0], years[n - 1], plot.left, plot.right);
  const toY = linearScale(0, currYMax, plot.bottom, plot.top);

  const beat0RevealT =
    isStill || activeStage > 0
      ? 1
      : clamp01(frame / Math.max(1, fps * TIMING.stacked_area_zoom.beat0RevealSec));

  const layerScale = layers.map((_, idx) => {
    if (isStill || idx < activeStage) return 1;
    if (idx > activeStage) return 0;
    return idx === 0 ? 1 : stageT;
  });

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

    const topPts = currTop
      .map((v, i) => `${toX(years[i]).toFixed(1)},${toY(v).toFixed(1)}`)
      .join(" L ");
    const botPts = prevTop
      .map((v, i) => `${toX(years[i]).toFixed(1)},${toY(v).toFixed(1)}`)
      .reverse()
      .join(" L ");

    polygons.push({
      layer,
      idx,
      color: roleColor(layer.role),
      path: `M ${topPts} L ${botPts} Z`,
      midEndY: (toY(prevTop[n - 1]) + toY(currTop[n - 1])) / 2,
      alpha: idx === 0 ? clamp01(beat0RevealT * 1.6) : clamp01(scale * 1.4),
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

  const resolvedXTicks = xTicks ?? niceYearTicks(years[0], years[n - 1]);
  const clipY: [number, number] = [plot.top - 10, plot.bottom - 14];

  return (
    <ChartFrame {...frameProps} badge={layers[activeStage].cumulativeBadge}>
      <defs>
        <clipPath id={clipId}>
          <rect
            x={plot.left}
            y={plot.top - 24}
            width={plotW * beat0RevealT + 2}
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
        stroke={THEME.colors.ink}
        strokeWidth={1.75}
      />
      <ChartText
        x={plot.left - 14}
        y={plot.bottom + 6}
        textAnchor="end"
        fill={THEME.colors.muted}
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
