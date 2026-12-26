import React from "react";
import { Composition } from "remotion";
import { LineChart, LineChartProps } from "./components/LineChart";
import { DivergingBar, DivergingBarProps } from "./components/DivergingBar";
import { HorizontalBarTable, HorizontalBarTableProps } from "./components/HorizontalBarTable";
import { StackedAreaZoom, StackedAreaZoomProps } from "./components/StackedAreaZoom";
import { THEME } from "./theme";

const DEFAULT_LINE_PROPS: LineChartProps = {
  title: "Foreign investors now own 18% of U.S. stocks",
  subtitle: "Foreign investors' share of U.S. corporate equities, Q1 2000–Q3 2026 (%)",
  source: {
    publisher: "Citadel Securities",
    date: "Dec 2026",
    underlying_data: "Federal Reserve Z.1",
  },
  unit: "%",
  yMin: 0,
  yMax: 20,
  yTicks: [0, 5, 10, 15, 20],
  xTicks: [2005, 2010, 2015, 2020, 2025],
  callout: {
    startLabel: "Q1 2000: 7%",
    deltaLabel: "+11 pp",
  },
  series: [
    {
      role: "ink",
      points: [
        { x: 2000.25, label: "2000-Q1", value: 7.0 },
        { x: 2005.0, label: "2005-Q1", value: 9.8 },
        { x: 2010.0, label: "2010-Q1", value: 12.6 },
        { x: 2015.0, label: "2015-Q1", value: 15.5 },
        { x: 2020.0, label: "2020-Q1", value: 15.4 },
        { x: 2026.75, label: "2026-Q3", value: 18.0 },
      ],
    },
  ],
};

const DEFAULT_DIVERGING_PROPS: DivergingBarProps = {
  title: "Foreign investors bought $773B of U.S. stocks in 4 quarters",
  subtitle: "Foreign investors' net purchases of corporate equities, Q1 2005–Q3 2026 ($B)",
  source: {
    publisher: "Citadel Securities",
    date: "Dec 2026",
    underlying_data: "Federal Reserve Z.1",
  },
  unitPrefix: "$",
  unitSuffix: "B",
  yMin: -300,
  yMax: 500,
  yTicks: [-300, -200, -100, 0, 100, 200, 300, 400, 500],
  xTicks: [2005, 2010, 2015, 2020, 2025],
  band: { lastN: 4, label: "Last four quarters: +$773B" },
  bars: [
    { label: "2025-Q4", year: 2025.75, value: 196, role: "muted" },
    { label: "2026-Q1", year: 2026.0, value: -24, role: "muted" },
    { label: "2026-Q2", year: 2026.25, value: 407, role: "ink", valueLabel: "+$407B" },
    { label: "2026-Q3", year: 2026.5, value: 194, role: "accent", valueLabel: "+$194B" },
  ],
};

const DEFAULT_BAR_TABLE_PROPS: HorizontalBarTableProps = {
  title: "Millennials and the top 1% grew net worth ~11% through Q3 2026; the bottom 20% grew 1%",
  subtitle: "Net worth change, Q1–Q3 2026",
  source: {
    publisher: "Citadel Securities",
    date: "Dec 2026",
    underlying_data: "Federal Reserve DFA",
  },
  columnLabels: ["Q1", "Q2", "Q3"],
  xMax: 13,
  xTicks: [0, 4, 8, 12],
  benchmarkLine: { value: 11.8, label: "S&P 500 +11.8%" },
  footnote: "Quarterly changes compound and may not sum to the YTD total.",
  rows: [
    { label: "Millennials", qoq: [2.4, 8.9, -0.2], role: "accent" },
    { label: "Top 1%", qoq: [0.1, 11.7, -1.1], role: "accent" },
    { label: "All households", sublabel: "U.S. benchmark", qoq: [0.4, 8.1, -0.7], role: "benchmark" },
    { label: "Income 20–40%", qoq: [0.7, 4.7, -0.3], role: "muted" },
    { label: "Under 40", qoq: [0.8, 5.5, -1.3], role: "muted" },
    { label: "Bottom 20%", qoq: [1.0, -0.7, 0.7], role: "callout" },
  ],
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="LineChart"
        component={LineChart}
        durationInFrames={7 * THEME.canvas.fps}
        fps={THEME.canvas.fps}
        width={THEME.canvas.width}
        height={THEME.canvas.height}
        defaultProps={DEFAULT_LINE_PROPS}
      />
      <Composition
        id="DivergingBar"
        component={DivergingBar}
        durationInFrames={7 * THEME.canvas.fps}
        fps={THEME.canvas.fps}
        width={THEME.canvas.width}
        height={THEME.canvas.height}
        defaultProps={DEFAULT_DIVERGING_PROPS}
      />
      <Composition
        id="HorizontalBarTable"
        component={HorizontalBarTable}
        durationInFrames={1}
        fps={THEME.canvas.fps}
        width={THEME.canvas.width}
        height={THEME.canvas.height}
        defaultProps={DEFAULT_BAR_TABLE_PROPS}
      />
      <Composition
        id="StackedAreaZoom"
        component={StackedAreaZoom}
        durationInFrames={11 * THEME.canvas.fps}
        fps={THEME.canvas.fps}
        width={THEME.canvas.width}
        height={THEME.canvas.height}
        defaultProps={{
          title: "Top 1% owns 47% of household stocks; bottom 50% owns 0.4%",
          subtitle: "Stocks and mutual funds by wealth tier, 1989–2026",
          source: {
            publisher: "Citadel Securities",
            date: "Dec 2026",
            underlying_data: "Federal Reserve DFA",
          },
          years: [1990, 2026],
          xTicks: [1990, 2000, 2010, 2020],
          layers: [],
        } as StackedAreaZoomProps}
      />
    </>
  );
};
