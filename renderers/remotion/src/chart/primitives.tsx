import React from "react";
import { AbsoluteFill, Audio, staticFile, useVideoConfig } from "remotion";
import { CHART_VIEWBOX, THEME } from "../theme";
import { ValueFormat, formatValue } from "./scale";

export interface SourceAttribution {
  publisher: string;
  date: string;
  underlying_data?: string;
}

export type BaseChartProps = {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  badge?: string;
  audioFile?: string | null;
  durationSec?: number;
};

interface ChartFrameProps extends BaseChartProps {
  children: React.ReactNode;
}

/**
 * Shared editorial chrome, audio playback, and root SVG canvas for every chart.
 * Audio is automatically omitted on single-frame still renders (ChartStill).
 */
export const ChartFrame: React.FC<ChartFrameProps> = ({
  title,
  subtitle,
  source,
  badge,
  audioFile,
  children,
}) => {
  const { durationInFrames } = useVideoConfig();
  const sourceLine = [
    `Source: ${source.publisher} (${source.date})`,
    source.underlying_data,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.bg,
        paddingLeft: THEME.layout.padX,
        paddingRight: THEME.layout.padX,
        paddingTop: THEME.layout.padTop,
        paddingBottom: THEME.layout.padBottom,
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        color: THEME.colors.ink,
        fontFamily: THEME.fonts.sans,
      }}
    >
      {audioFile && durationInFrames > 1 ? (
        <Audio src={staticFile(audioFile)} />
      ) : null}

      <div
        style={{
          minHeight: THEME.layout.headerHeight,
          display: "flex",
          flexDirection: "column",
          justifyContent: "flex-start",
          gap: 10,
        }}
      >
        {badge ? (
          <div style={{ display: "flex" }}>
            <span
              style={{
                padding: "5px 12px",
                borderRadius: 4,
                backgroundColor: THEME.colors.ink,
                color: THEME.colors.bg,
                fontSize: 16,
                fontWeight: 600,
                fontVariantNumeric: "tabular-nums",
                letterSpacing: "0.02em",
                textTransform: "uppercase",
              }}
            >
              {badge}
            </span>
          </div>
        ) : null}

        <h1
          style={{
            margin: 0,
            fontFamily: THEME.fonts.display,
            fontWeight: 600,
            fontSize: 50,
            lineHeight: 1.08,
            letterSpacing: "-0.015em",
            color: THEME.colors.ink,
            maxWidth: CHART_VIEWBOX.width,
            textWrap: "balance",
          }}
        >
          {title}
        </h1>
        <p
          style={{
            margin: 0,
            fontSize: 22,
            fontWeight: 500,
            color: THEME.colors.muted,
            lineHeight: 1.35,
            textWrap: "balance",
          }}
        >
          {subtitle}
        </p>
      </div>

      <div
        style={{
          flex: 1,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          width: "100%",
        }}
      >
        <svg
          width={CHART_VIEWBOX.width}
          height={CHART_VIEWBOX.height}
          viewBox={`0 0 ${CHART_VIEWBOX.width} ${CHART_VIEWBOX.height}`}
        >
          {children}
        </svg>
      </div>

      <div
        style={{
          height: THEME.layout.footerHeight,
          borderTop: `1px solid ${THEME.colors.grid}`,
          paddingTop: 14,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          fontSize: 16,
          fontWeight: 500,
          color: THEME.colors.muted,
        }}
      >
        <span>{sourceLine}</span>
      </div>
    </AbsoluteFill>
  );
};

/** SVG text with shared sans font and tabular numerals enabled by default. */
export const ChartText: React.FC<React.SVGProps<SVGTextElement>> = ({
  style,
  fontFamily = THEME.fonts.sans,
  ...rest
}) => (
  <text
    fontFamily={fontFamily}
    style={{ fontVariantNumeric: "tabular-nums", ...style }}
    {...rest}
  />
);

export interface PlotBox {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

export const HorizontalGrid: React.FC<{
  ticks: number[];
  toY: (v: number) => number;
  plot: PlotBox;
  format?: ValueFormat;
  emphasizeValue?: number;
  emphasisColor?: string;
  emphasisWidth?: number;
  opacity?: number;
  clipY?: [number, number];
  keyPrefix?: string;
}> = ({
  ticks,
  toY,
  plot,
  format,
  emphasizeValue,
  emphasisColor = THEME.colors.ink,
  emphasisWidth = 1.75,
  opacity = 1,
  clipY,
  keyPrefix = "y",
}) => {
  if (opacity <= 0.02) return null;
  return (
    <g opacity={opacity}>
      {ticks.map((tick) => {
        const y = toY(tick);
        if (clipY && (y < clipY[0] || y > clipY[1])) return null;
        const isEmphasized = emphasizeValue !== undefined && tick === emphasizeValue;
        return (
          <g key={`${keyPrefix}-${tick}`}>
            <line
              x1={plot.left}
              x2={plot.right}
              y1={y}
              y2={y}
              stroke={isEmphasized ? emphasisColor : THEME.colors.grid}
              strokeWidth={isEmphasized ? emphasisWidth : 1}
            />
            <ChartText
              x={plot.left - 14}
              y={y + 6}
              textAnchor="end"
              fill={THEME.colors.muted}
              fontSize={19}
              fontWeight={500}
            >
              {formatValue(tick, format)}
            </ChartText>
          </g>
        );
      })}
    </g>
  );
};

export const VerticalGrid: React.FC<{
  ticks: number[];
  toX: (v: number) => number;
  top: number;
  bottom: number;
  format?: ValueFormat;
  emphasizeValue?: number;
}> = ({ ticks, toX, top, bottom, format, emphasizeValue = 0 }) => (
  <>
    {ticks.map((tick) => {
      const x = toX(tick);
      const isEmphasized = tick === emphasizeValue;
      return (
        <g key={`x-${tick}`}>
          <line
            x1={x}
            x2={x}
            y1={top}
            y2={bottom}
            stroke={isEmphasized ? THEME.colors.ink : THEME.colors.grid}
            strokeWidth={isEmphasized ? 1.75 : 1}
          />
          <ChartText
            x={x}
            y={bottom + 28}
            textAnchor="middle"
            fill={THEME.colors.muted}
            fontSize={17}
            fontWeight={500}
          >
            {formatValue(tick, format)}
          </ChartText>
        </g>
      );
    })}
  </>
);

export const XAxisTicks: React.FC<{
  ticks: { x: number; label: string | number }[];
  bottom: number;
}> = ({ ticks, bottom }) => (
  <>
    {ticks.map(({ x, label }) => (
      <ChartText
        key={String(label)}
        x={x}
        y={bottom + 34}
        textAnchor="middle"
        fill={THEME.colors.muted}
        fontSize={19}
        fontWeight={500}
      >
        {label}
      </ChartText>
    ))}
  </>
);

export const ReferenceLine: React.FC<{
  orientation: "horizontal" | "vertical";
  pos: number;
  start: number;
  end: number;
  label?: string;
  color?: string;
  labelColor?: string;
  opacity?: number;
}> = ({
  orientation,
  pos,
  start,
  end,
  label,
  color = THEME.colors.axis,
  labelColor = THEME.colors.muted,
  opacity = 1,
}) => {
  if (orientation === "horizontal") {
    return (
      <g opacity={opacity}>
        <line
          x1={start}
          x2={end}
          y1={pos}
          y2={pos}
          stroke={color}
          strokeWidth={1.5}
          strokeDasharray="6 6"
        />
        {label ? (
          <ChartText
            x={start + 8}
            y={pos - 10}
            fill={labelColor}
            fontSize={17}
            fontWeight={600}
          >
            {label}
          </ChartText>
        ) : null}
      </g>
    );
  }

  return (
    <g opacity={opacity}>
      <line
        x1={pos}
        x2={pos}
        y1={start}
        y2={end}
        stroke={color}
        strokeWidth={1.75}
        strokeDasharray="6 5"
      />
      {label ? (
        <ChartText
          x={pos}
          y={start - 10}
          textAnchor="middle"
          fill={labelColor}
          fontSize={16}
          fontWeight={600}
        >
          {label}
        </ChartText>
      ) : null}
    </g>
  );
};
