import React from "react";
import { Audio, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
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
  audioFile?: string | null;
}

const W = 928;
const H = 690;
const PLOT = { left: 84, right: 654, top: 38, bottom: 622 };
const PLOT_W = PLOT.right - PLOT.left;
const PLOT_H = PLOT.bottom - PLOT.top;

function easeInOutCubic(t: number): number {
  const c = clamp01(t);
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}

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
  return [0, 20, 40, 60, 80];
}

export const StackedAreaZoom: React.FC<StackedAreaZoomProps> = ({
  title,
  subtitle,
  source,
  years,
  xTicks,
  layers,
  audioFile = "audio/zoom-riser-11s.wav",
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();

  if (years.length < 2 || layers.length === 0) return null;

  // Timeline: 4 beats over first 82% of duration, final 18% clean hold
  const activeDuration = durationInFrames * 0.82;
  const beatLen = activeDuration / layers.length;
  const transitionFrames = Math.round(fps * 1.15);

  const activeStage = Math.min(
    layers.length - 1,
    Math.floor(frame / beatLen)
  );
  const localFrame = frame - activeStage * beatLen;
  const stageT = easeInOutCubic(
    clamp01(localFrame / Math.max(1, transitionFrames))
  );

  // Logarithmic Y-axis zoom so large scale jumps (0.4T -> 10T -> 40T -> 70T)
  // shrink prior layers at a smooth, constant perceptual speed.
  const prevYMax =
    activeStage === 0
      ? layers[0].yMaxTarget
      : layers[activeStage - 1].yMaxTarget;
  const targetYMax = layers[activeStage].yMaxTarget;
  const currYMax =
    activeStage === 0
      ? targetYMax
      : Math.exp(lerp(Math.log(prevYMax), Math.log(targetYMax), stageT));

  const xMin = years[0];
  const xMax = years[years.length - 1];
  const toX = (yr: number) =>
    PLOT.left + ((yr - xMin) / (xMax - xMin || 1)) * PLOT_W;
  const toY = (valT: number) =>
    PLOT.bottom - (valT / (currYMax || 1)) * PLOT_H;

  // Per-layer reveal scale:
  // Layer 0 draws horizontally via SVG clipPath; Layers 1..3 rise smoothly after zoom begins
  const layerScale = layers.map((_, idx) => {
    if (idx < activeStage) return 1;
    if (idx > activeStage) return 0;
    if (idx === 0) return 1;
    // Slight lag behind camera zoom so viewer sees prior stack compress first, then new layer rises
    const riseT = easeInOutCubic(clamp01((localFrame - fps * 0.12) / (transitionFrames * 0.9)));
    return riseT;
  });

  // Beat 0 smooth pixel-level horizontal reveal (no quarter-by-quarter stepping)
  const beat0RevealT =
    activeStage === 0
      ? easeOutCubic(clamp01(frame / Math.max(1, fps * 1.35)))
      : 1;
  const revealClipW = PLOT_W * beat0RevealT;

  // Build cumulative stacked polygons across all quarters
  const n = years.length;
  const prevTop = new Array<number>(n).fill(0);
  const layerPolygons: {
    layer: CohortLayer;
    idx: number;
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
      alpha: idx === 0 ? clamp01(beat0RevealT * 1.6) : clamp01(scale * 1.4),
    });

    for (let i = 0; i < n; i++) {
      prevTop[i] = currTop[i];
    }
  }

  // Prevent right-side label collisions with minimum 38px vertical separation
  const labelPositions = layerPolygons.map((lp) => ({
    ...lp,
    labelY: Math.min(PLOT.bottom - 8, lp.midEndY),
  }));
  labelPositions.sort((a, b) => b.labelY - a.labelY);
  for (let i = 1; i < labelPositions.length; i++) {
    if (labelPositions[i - 1].labelY - labelPositions[i].labelY < 38) {
      labelPositions[i].labelY = labelPositions[i - 1].labelY - 38;
    }
  }

  // Cross-fade previous and current Y-axis gridlines so ticks glide smoothly instead of snapping
  const prevTicks = activeStage > 0 ? niceTicks(prevYMax).filter((t) => t > 0) : [];
  const currTicks = niceTicks(targetYMax).filter((t) => t > 0);
  const labelFadeT =
    activeStage === 0
      ? easeOutCubic(clamp01((beat0RevealT - 0.65) / 0.35))
      : easeOutCubic(clamp01((stageT - 0.35) / 0.65));

  return (
    <ChartFrame
      title={title}
      subtitle={subtitle}
      source={source}
      badge={layers[activeStage].cumulativeBadge}
    >
      {audioFile ? <Audio src={staticFile(audioFile)} /> : null}
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <defs>
          <clipPath id="plotClip">
            <rect
              x={PLOT.left}
              y={PLOT.top - 24}
              width={revealClipW + 2}
              height={PLOT_H + 26}
            />
          </clipPath>
        </defs>

        {/* Outgoing Y ticks (gliding downward + fading out) */}
        {prevTicks.map((tick) => {
          const y = toY(tick);
          const opacity = (1 - stageT) * 0.9;
          if (opacity <= 0.02 || y < PLOT.top - 10 || y > PLOT.bottom - 14) return null;
          return (
            <g key={`prev-${tick}`} opacity={opacity}>
              <line
                x1={PLOT.left}
                x2={PLOT.right}
                y1={y}
                y2={y}
                stroke={THEME.colors.grid}
                strokeWidth={1}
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

        {/* Incoming / active Y ticks (gliding into position + fading in) */}
        {currTicks.map((tick) => {
          const y = toY(tick);
          const opacity = activeStage === 0 ? 1 : stageT;
          if (opacity <= 0.02 || y < PLOT.top - 10 || y > PLOT.bottom - 14) return null;
          return (
            <g key={`curr-${tick}`} opacity={opacity}>
              <line
                x1={PLOT.left}
                x2={PLOT.right}
                y1={y}
                y2={y}
                stroke={THEME.colors.grid}
                strokeWidth={1}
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

        {/* Baseline $0 axis */}
        <line
          x1={PLOT.left}
          x2={PLOT.right}
          y1={PLOT.bottom}
          y2={PLOT.bottom}
          stroke={THEME.colors.ink}
          strokeWidth={1.75}
        />
        <text
          x={PLOT.left - 14}
          y={PLOT.bottom + 6}
          textAnchor="end"
          fill={THEME.colors.muted}
          fontSize={19}
          fontWeight={500}
          fontFamily={THEME.fonts.sans}
          style={{ fontVariantNumeric: "tabular-nums" }}
        >
          $0
        </text>

        {/* Stacked area layers (clipped cleanly during Beat 0 horizontal reveal) */}
        <g clipPath="url(#plotClip)">
          {layerPolygons.map((lp) => (
            <path
              key={lp.layer.id}
              d={lp.path}
              fill={lp.layer.color}
              opacity={lp.alpha}
            />
          ))}
        </g>

        {/* Right-side cohort labels */}
        {labelPositions.map((lp) => {
          const op = lp.idx === activeStage ? labelFadeT : 1;
          return (
            <g key={lp.layer.id} opacity={op}>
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
          );
        })}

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
