import React from "react";
import { Composition } from "remotion";
import { THEME } from "./theme";
import { TIMING } from "./chart/motion";
import { LineChart, LineChartProps } from "./charts/LineChart";
import { DivergingBar, DivergingBarProps } from "./charts/DivergingBar";
import {
  HorizontalBarTable,
  HorizontalBarTableProps,
} from "./charts/HorizontalBarTable";
import {
  StackedAreaZoom,
  StackedAreaZoomProps,
} from "./charts/StackedAreaZoom";

export type ChartSpec =
  | ({ chartType: "line" } & LineChartProps)
  | ({ chartType: "diverging_bar" } & DivergingBarProps)
  | ({ chartType: "bar_table" } & HorizontalBarTableProps)
  | ({ chartType: "stacked_area_zoom" } & StackedAreaZoomProps);

const SAMPLE_SOURCE = {
  publisher: "Sample Publisher",
  date: "2026",
  underlying_data: "Sample Dataset",
};

const DEFAULT_LINE: LineChartProps = {
  title: "Sample line trend over time",
  subtitle: "Quarterly series, 2020–2026 (%)",
  source: SAMPLE_SOURCE,
  format: { suffix: "%" },
  callout: { startLabel: "2020: 10%", deltaLabel: "+8 pp" },
  series: [
    {
      role: "ink",
      points: [
        { x: 2020.0, value: 10.0 },
        { x: 2022.0, value: 13.5 },
        { x: 2024.0, value: 15.2 },
        { x: 2026.0, value: 18.0 },
      ],
    },
  ],
};

const DEFAULT_DIVERGING: DivergingBarProps = {
  title: "Sample quarterly net flows",
  subtitle: "Quarterly net change, 2024–2026 ($B)",
  source: SAMPLE_SOURCE,
  format: { prefix: "$", suffix: "B" },
  band: { lastN: 2, label: "Recent surge" },
  bars: [
    { x: 2024.0, value: 45, role: "muted" },
    { x: 2024.5, value: -60, role: "muted" },
    { x: 2025.0, value: 90, role: "muted" },
    { x: 2025.5, value: 210, role: "ink", valueLabel: "+$210B" },
    { x: 2026.0, value: 165, role: "accent", valueLabel: "+$165B" },
  ],
};

const DEFAULT_BAR_TABLE: HorizontalBarTableProps = {
  title: "Sample group comparison",
  subtitle: "Cumulative change with period breakdown (%)",
  source: SAMPLE_SOURCE,
  summaryLabel: "YTD",
  summarySublabel: "Q1–Q3",
  columnLabels: ["Q1", "Q2", "Q3"],
  benchmarkLine: { value: 10, label: "Benchmark +10%" },
  rows: [
    { label: "Group A", total: 11.4, cells: [2.4, 8.9, -0.2], role: "accent" },
    { label: "Benchmark", total: 7.8, cells: [0.4, 8.1, -0.7], role: "benchmark" },
    { label: "Group B", total: 1.0, cells: [1.0, -0.7, 0.7], role: "callout" },
  ],
};

const DEFAULT_STACKED_ZOOM: StackedAreaZoomProps = {
  title: "Sample multi-scale stacked zoom",
  subtitle: "Cumulative holdings by tier, 2000–2026",
  source: SAMPLE_SOURCE,
  years: [2000, 2010, 2020, 2026],
  layers: [
    {
      id: "tier1",
      name: "Tier 1",
      cumulativeBadge: "Tier 1",
      role: "negative",
      endLabel: "$300B",
      values: [0.05, 0.1, 0.2, 0.3],
    },
    {
      id: "tier2",
      name: "Tier 2",
      cumulativeBadge: "Tier 1 + 2",
      role: "accent",
      endLabel: "$12T",
      values: [1.5, 4.0, 8.0, 12.0],
    },
  ],
};

const DEFAULT_DURATION_SEC: Record<ChartSpec["chartType"], number> = {
  line: TIMING.line.defaultDurationSec,
  diverging_bar: TIMING.diverging_bar.defaultDurationSec,
  bar_table: TIMING.bar_table.defaultDurationSec,
  stacked_area_zoom: TIMING.stacked_area_zoom.defaultDurationSec,
};

function durationFrames(
  chartType: ChartSpec["chartType"],
  durationSec?: number
): number {
  const sec = durationSec ?? DEFAULT_DURATION_SEC[chartType];
  return Math.max(1, Math.round(sec * THEME.canvas.fps));
}

const ChartDispatcher: React.FC<ChartSpec> = (props) => {
  switch (props.chartType) {
    case "line":
      return <LineChart {...props} />;
    case "diverging_bar":
      return <DivergingBar {...props} />;
    case "bar_table":
      return <HorizontalBarTable {...props} />;
    case "stacked_area_zoom":
      return <StackedAreaZoom {...props} />;
  }
};

const DEFAULT_CHART_PROPS: ChartSpec = {
  chartType: "line",
  title: "Sample line trend over time",
  subtitle: "Quarterly series, 2020–2026 (%)",
  source: SAMPLE_SOURCE,
  series: DEFAULT_LINE.series,
};

export const RemotionRoot: React.FC = () => {
  const baseCanvas = {
    fps: THEME.canvas.fps,
    width: THEME.canvas.width,
    height: THEME.canvas.height,
  };

  return (
    <>
      {/* Production animated renderer: reads chartType + durationSec from props.json */}
      <Composition
        id="Chart"
        component={ChartDispatcher}
        {...baseCanvas}
        durationInFrames={durationFrames("line")}
        defaultProps={DEFAULT_CHART_PROPS}
        calculateMetadata={({ props }) => ({
          durationInFrames: durationFrames(props.chartType, props.durationSec),
        })}
      />

      {/* Production still renderer: always renders the final state at frame 0 */}
      <Composition
        id="ChartStill"
        component={ChartDispatcher}
        {...baseCanvas}
        durationInFrames={1}
        defaultProps={DEFAULT_CHART_PROPS}
        calculateMetadata={() => ({ durationInFrames: 1 })}
      />

      {/* Remotion Studio template previews */}
      <Composition
        id="LineChart"
        component={LineChart}
        {...baseCanvas}
        durationInFrames={durationFrames("line")}
        defaultProps={DEFAULT_LINE}
        calculateMetadata={({ props }) => ({
          durationInFrames: durationFrames("line", props.durationSec),
        })}
      />
      <Composition
        id="DivergingBar"
        component={DivergingBar}
        {...baseCanvas}
        durationInFrames={durationFrames("diverging_bar")}
        defaultProps={DEFAULT_DIVERGING}
        calculateMetadata={({ props }) => ({
          durationInFrames: durationFrames("diverging_bar", props.durationSec),
        })}
      />
      <Composition
        id="HorizontalBarTable"
        component={HorizontalBarTable}
        {...baseCanvas}
        durationInFrames={1}
        defaultProps={DEFAULT_BAR_TABLE}
      />
      <Composition
        id="StackedAreaZoom"
        component={StackedAreaZoom}
        {...baseCanvas}
        durationInFrames={durationFrames("stacked_area_zoom")}
        defaultProps={DEFAULT_STACKED_ZOOM}
        calculateMetadata={({ props }) => ({
          durationInFrames: durationFrames("stacked_area_zoom", props.durationSec),
        })}
      />
    </>
  );
};
