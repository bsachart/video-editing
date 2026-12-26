import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { ChartFrame, SourceAttribution } from "./ChartFrame";
import { THEME, clamp01, easeOutCubic, lerp } from "../theme";

export interface CohortLayer {
  id: string;
  name: string;
  cumulativeBadge: string; // e.g. "Bottom 50%", "Bottom 90%", "Bottom 99%", "All 100%"
  color: string;
  endLabel: string; // e.g. "$288B (0.4%)"
  yMaxTarget: number; // Y-axis ceiling in $ Trillions when this layer is revealed
  values: number[]; // in $ Trillions, aligned with `years`
}

export interface StackedAreaZoomProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  years: number[];
  xTicks: number[];
  layers: CohortLayer[];
}

const W = 928;
const H = 690;
const PLOT = { left: 84, right: 654, top: 38, bottom: 622 };
const PLOT_W = PLOT.right - PLOT.left;
const PLOT_H = PLOT.bottom - PLOT.top;

function formatDollarAxis(tVal: number): string {
  if (tVal === 0) return "$0";
  if (tVal < 1) return `$${Math.round(tVal * 1000)}B`;
  return `$${tVal % 1 === 0 ? tVal.toFixed(0) : tVal.toFixed(1)}T`;
}

function niceTicks(yMax: number): number[] {
  if (yMax <= 0.5) return [0, 0.1, 0.2, 0.3, 0.4];
  if (yMax <= 1.2) return [0, 0.25, 0.5, 0.75, 1.0];
  if (yMax <= 12) return [0, 2, 4, 6, 8, 10];
  if (yMax <= 45) return [0, 10, 20, 30, 40];
  return [0, 20, 40, 60];
}

export const StackedAreaZoom: React.FC<StackedAreaZoomProps> = ({
  title,
  subtitle,
  source,
  years,
  xTicks,
  layers,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();

  if (years.length < 2 || layers.length === 0) return null;

  // Timeline: 4 beats over first 82% of duration, final 18% clean hold
  const activeDuration = durationInFrames * 0.82;
  const beatLen = activeDuration / layers.length;
  const transitionFrames = Math.round(fps * 0.85);

  const activeStage = Math.min(
    layers.length - 1,
    Math.floor(frame / beatLen)
  );
  const localFrame = frame - activeStage * beatLen;
  const stageT = easeOutCubic(
    clamp01(localFrame / Math.max(1, transitionFrames))
  );

  // Smoothly zoom out the Y-axis ceiling as each richer cohort stacks on top
  const prevYMax =
    activeStage === 0
      ? layers[0].yMaxTarget
      : layers[activeStage - 1].yMaxTarget;
  const currYMax = lerp(prevYMax, layers[activeStage].yMaxTarget, stageT);

  const xMin = years[0];
  const xMax = years[years.length - 1];
  const toX = (yr: number) =>
    PLOT.left + ((yr - xMin) / (xMax - xMin || 1)) * PLOT_W;
  const toY = (valT: number) =>
    PLOT.bottom - (valT / (currYMax || 1)) * PLOT_H;

  // Per-layer reveal scale (0 = hidden, 0..1 = rising onto stack, 1 = fully stacked)
  const layerScale = layers.map((_, idx) => {
    if (idx < activeStage) return 1;
    if (idx > activeStage) return 0;
    // Beat 0 draws left-to-right; Beats 1..3 rise vertically onto the stack
    return idx === 0 ? 1 : stageT;
  });

  // Beat 0 horizontal draw progress
  const beat0DrawT =
    activeStage === 0
      ? easeOutCubic(clamp01(frame / Math.max(1, fps * 1.35)))
      : 1;
  const visibleCount = Math.max(
    2,
    Math.round(beat0DrawT * years.length)
  );

  // Build cumulative stacked polygons
  const n = visibleCount;
  const prevTop = new Array<number>(n).fill(0);
  const layerPolygons: {
    layer: CohortLayer;
    idx: number;
    path: string;
    midEndY: number;
    topEndY: number;
    alpha: number;
  }[] = [];

  for (let idx = 0; idx < layers.length; idx++) {
    const scale = layerScale[idx];
    if (scale <= 0.001) continue;
    const layer = layers[idx];
    const currTop = new Array<number>(n);
    for (let i = 0; i < n; i++) {
      currTop[i] = prevTop[i] + layer.values[i] * scale;
    }

    const topPts = currTop
      .map((v, i) => `${toX(years[i]).toFixed(1)},${toY(v).toFixed(1)}`)
      .join(" L ");
    const botPts = prevTop
      .map((v, i) => `${toX(years[i]).toFixed(1)},${toY(v).toFixed(1)}`)
      .reverse()
      .join(" L ");

    const path = `M ${topPts} L ${botPts} Z`;
    const endBotY = toY(prevTop[n - 1]);
    const endTopY = toY(currTop[n - 1]);

    layerPolygons.push({
      layer,
      idx,
      path,
      midEndY: (endBotY + endTopY) / 2,
      topEndY: endTopY,
      alpha: idx === activeStage ? clamp01(scale * 1.4) : 1,
    });

    for (let i = 0; i < n; i++) {
      prevTop[i] = currTop[i];
    }
  }

  // Prevent right-side label collisions by enforcing a minimum 34px vertical gap
  const labelPositions = layerPolygons.map((lp) => ({
    ...lp,
    labelY: Math.min(PLOT.bottom - 8, lp.midEndY),
  }));
  // Sort bottom-to-top (largest Y first) and push higher labels upward if colliding
  labelPositions.sort((a, b) => b.labelY - a.labelY);
  for (let i = 1; i < labelPositions.length; i++) {
    if (labelPositions[i - 1].labelY - labelPositions[i].labelY < 38) {
      labelPositions[i].labelY = labelPositions[i - 1].labelY - 38;
    }
  }

  const ticks = niceTicks(layers[activeStage].yMaxTarget);

  return (
    <ChartFrame
      title={title}
      subtitle={subtitle}
      source={source}
      badge={layers[activeStage].cumulativeBadge}
    >
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {/* Horizontal gridlines */}
        {ticks.map((tick) => {
          const y = toY(tick);
          if (y < PLOT.top - 16 || y > PLOT.bottom + 4) return null;
          return (
            <g key={tick}>
              <line
                x1={PLOT.left}
                x2={PLOT.right}
                y1={y}
                y2={y}
                stroke={tick === 0 ? THEME.colors.ink : THEME.colors.grid}
                strokeWidth={tick === 0 ? 1.75 : 1}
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
                {formatDollarAxis(tick)}
              </text>
            </g>
          );
        })}

        {/* Stacked area layers */}
        {layerPolygons.map((lp) => (
          <path
            key={lp.layer.id}
            d={lp.path}
            fill={lp.layer.color}
            opacity={lp.alpha}
          />
        ))}

        {/* Right-side cohort labels */}
        {labelPositions.map((lp) => (
          <g key={lp.layer.id} opacity={lp.alpha}>
            <line
              x1={PLOT.right + 4}
              x2={PLOT.right + 14}
              y1={lp.midEndY}
              y2={lp.labelY}
              stroke={lp.layer.color}
              strokeWidth={1.5}
              opacity={0.6}
            />
            <text
              x={PLOT.right + 20}
              y={lp.labelY + 6}
              fill={lp.layer.color}
              fontSize={19}
              fontWeight={700}
              fontFamily={THEME.fonts.sans}
              style={{ fontVariantNumeric: "tabular-nums" }}
            >
              {lp.layer.name}: {lp.layer.endLabel}
            </text>
          </g>
        ))}

        {/* X axis ticks */}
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
      </svg>
    </ChartFrame>
  );
};
