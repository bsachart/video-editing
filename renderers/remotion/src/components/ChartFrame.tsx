import React from "react";
import { AbsoluteFill } from "remotion";
import { THEME } from "../theme";

export interface SourceAttribution {
  publisher: string;
  title?: string;
  date: string;
  underlying_data?: string;
}

interface ChartFrameProps {
  title: string;
  subtitle: string;
  source: SourceAttribution;
  badge?: string;
  children: React.ReactNode;
}

/**
 * Shared editorial chrome for every chart primitive.
 * Keeps typography, margins, and attribution identical across all projects.
 */
export const ChartFrame: React.FC<ChartFrameProps> = ({
  title,
  subtitle,
  source,
  badge,
  children,
}) => {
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
      {/* Header */}
      <div
        style={{
          minHeight: THEME.layout.headerHeight,
          display: "flex",
          flexDirection: "column",
          justifyContent: "flex-start",
          gap: 12,
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            gap: 24,
          }}
        >
          <h1
            style={{
              margin: 0,
              fontFamily: THEME.fonts.display,
              fontWeight: 600,
              fontSize: 52,
              lineHeight: 1.08,
              letterSpacing: "-0.015em",
              color: THEME.colors.ink,
              maxWidth: badge ? 700 : 928,
            }}
          >
            {title}
          </h1>
          {badge ? (
            <div
              style={{
                flexShrink: 0,
                padding: "8px 16px",
                borderRadius: 6,
                backgroundColor: THEME.colors.ink,
                color: THEME.colors.bg,
                fontSize: 19,
                fontWeight: 600,
                fontVariantNumeric: "tabular-nums",
                letterSpacing: "0.01em",
                marginTop: 6,
              }}
            >
              {badge}
            </div>
          ) : null}
        </div>
        <p
          style={{
            margin: 0,
            fontSize: 22,
            fontWeight: 500,
            color: THEME.colors.muted,
            lineHeight: 1.35,
          }}
        >
          {subtitle}
        </p>
      </div>

      {/* Main chart slot */}
      <div
        style={{
          flex: 1,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          width: "100%",
        }}
      >
        {children}
      </div>

      {/* Footer */}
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
        <span style={{ fontVariantNumeric: "tabular-nums" }}>
          citadelsecurities.com
        </span>
      </div>
    </AbsoluteFill>
  );
};
