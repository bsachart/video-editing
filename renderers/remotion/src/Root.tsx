import React from "react";
import { Composition } from "remotion";
import { LineChart, LineChartProps } from "./components/LineChart";
import { DivergingBar, DivergingBarProps } from "./components/DivergingBar";
import { MorphingBar, MorphingBarProps } from "./components/MorphingBar";
import { StackedAreaZoom, StackedAreaZoomProps } from "./components/StackedAreaZoom";
import { StackedQuarterBar, StackedQuarterBarProps } from "./components/StackedQuarterBar";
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

const DEFAULT_MORPHING_PROPS: MorphingBarProps = {
  title: "When the S&P jumped 14.9%, the bottom 20% lost net worth",
  subtitle: "Quarterly net worth change by U.S. household group, Q1–Q3 2026 (%)",
  source: {
    publisher: "Citadel Securities",
    date: "Dec 2026",
    underlying_data: "Federal Reserve DFA",
  },
  groups: [
    "All households",
    "Bottom 20%",
    "Income 20–40%",
    "Under 40",
    "Millennials",
    "Top 1%",
  ],
  yMin: -5,
  yMax: 15,
  yTicks: [-5, 0, 5, 10, 15],
  beats: [
    {
      quarter: "Q1 2026",
      sp500: "−4.6%",
      values: [0.4, 1.0, 0.7, 0.8, 2.4, 0.1],
    },
    {
      quarter: "Q2 2026",
      sp500: "+14.9%",
      highlightIndex: 1,
      callout: "Top 1%: +11.7%  vs.  Bottom 20%: −0.7%",
      values: [8.1, -0.7, 4.7, 5.5, 8.9, 11.7],
    },
    {
      quarter: "Q3 2026",
      sp500: "+2.0%",
      values: [-0.7, 0.7, -0.3, -1.3, -0.2, -1.1],
    },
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
        id="MorphingBar"
        component={MorphingBar}
        durationInFrames={8 * THEME.canvas.fps}
        fps={THEME.canvas.fps}
        width={THEME.canvas.width}
        height={THEME.canvas.height}
        defaultProps={DEFAULT_MORPHING_PROPS}
      />
      <Composition
        id="StackedAreaZoom"
        component={StackedAreaZoom}
        durationInFrames={11 * THEME.canvas.fps}
        fps={THEME.canvas.fps}
        width={THEME.canvas.width}
        height={THEME.canvas.height}
        defaultProps={{
          title: "Who actually owns U.S. household stocks?",
          subtitle: "Household equity & mutual fund holdings by wealth cohort, 1989–2026",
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
      <Composition
        id="StackedQuarterBar"
        component={StackedQuarterBar}
        durationInFrames={1}
        fps={THEME.canvas.fps}
        width={THEME.canvas.width}
        height={THEME.canvas.height}
        defaultProps={{
          title: "Cumulative net worth change",
          subtitle: "Q1–Q3 2026 (%)",
          source: {
            publisher: "Citadel Securities",
            date: "Dec 2026",
            underlying_data: "Federal Reserve DFA",
          },
          groups: [],
          quarters: [],
          yMin: -3,
          yMax: 14,
          yTicks: [0, 5, 10],
        } as StackedQuarterBarProps}
      />
    </>
  );
};
