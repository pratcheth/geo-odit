"use client";

import {
  Radar, RadarChart, PolarGrid, PolarAngleAxis,
  ResponsiveContainer, Tooltip
} from "recharts";

interface GeoRadarChartProps {
  citability: number;
  brand: number;
  eeat: number;
  technical: number;
  schema: number;
  platform: number;
}

const CustomTooltip = ({ active, payload }: any) => {
  if (active && payload && payload.length) {
    return (
      <div className="rounded-md border border-border bg-card px-3 py-2 shadow-lg">
        <p className="font-mono text-sm font-bold" style={{ color: "oklch(0.65 0.19 264)" }}>
          {Math.round(payload[0].value)}
        </p>
        <p className="text-xs text-muted-foreground">{payload[0].payload.dimension}</p>
      </div>
    );
  }
  return null;
};

export function GeoRadarChart({ citability, brand, eeat, technical, schema, platform }: GeoRadarChartProps) {
  const data = [
    { dimension: "Citability", value: citability, fullMark: 100 },
    { dimension: "Brand",      value: brand,      fullMark: 100 },
    { dimension: "E-E-A-T",    value: eeat,       fullMark: 100 },
    { dimension: "Technical",  value: technical,  fullMark: 100 },
    { dimension: "Schema",     value: schema,     fullMark: 100 },
    { dimension: "Platform",   value: platform,   fullMark: 100 },
  ];

  return (
    <ResponsiveContainer width="100%" height={260}>
      <RadarChart data={data} margin={{ top: 10, right: 20, bottom: 10, left: 20 }}>
        <PolarGrid
          stroke="oklch(1 0 0 / 8%)"
          strokeDasharray="3 3"
        />
        <PolarAngleAxis
          dataKey="dimension"
          tick={{ fill: "oklch(0.55 0.02 260)", fontSize: 11, fontFamily: "var(--font-dm-sans)" }}
        />
        <Radar
          name="Score"
          dataKey="value"
          stroke="oklch(0.65 0.19 264)"
          fill="oklch(0.65 0.19 264)"
          fillOpacity={0.15}
          strokeWidth={2}
        />
        <Tooltip content={<CustomTooltip />} />
      </RadarChart>
    </ResponsiveContainer>
  );
}
