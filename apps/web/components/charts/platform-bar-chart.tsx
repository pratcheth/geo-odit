"use client";

import { BarChart, Bar, XAxis, YAxis, ResponsiveContainer, Tooltip, Cell } from "recharts";
import { getScoreColor } from "@/lib/constants";

interface PlatformBarChartProps {
  data: Record<string, number>;
}

const PLATFORM_LABELS: Record<string, string> = {
  chatgpt: "ChatGPT",
  perplexity: "Perplexity",
  google_aio: "Google AIO",
  gemini: "Gemini",
  bing_copilot: "Bing Copilot",
};

const CustomTooltip = ({ active, payload }: any) => {
  if (active && payload && payload.length) {
    return (
      <div className="rounded-md border border-border bg-card px-3 py-2 shadow-lg">
        <p className="font-mono text-sm font-bold">{Math.round(payload[0].value)}</p>
        <p className="text-xs text-muted-foreground">{payload[0].payload.platform}</p>
      </div>
    );
  }
  return null;
};

export function PlatformBarChart({ data }: PlatformBarChartProps) {
  const chartData = Object.entries(data).map(([key, value]) => ({
    platform: PLATFORM_LABELS[key] || key,
    score: Math.round(value),
  }));

  return (
    <ResponsiveContainer width="100%" height={180}>
      <BarChart data={chartData} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 8 }}>
        <XAxis
          type="number"
          domain={[0, 100]}
          tick={{ fill: "oklch(0.55 0.02 260)", fontSize: 10 }}
          axisLine={false}
          tickLine={false}
        />
        <YAxis
          type="category"
          dataKey="platform"
          tick={{ fill: "oklch(0.55 0.02 260)", fontSize: 11, fontFamily: "var(--font-dm-sans)" }}
          axisLine={false}
          tickLine={false}
          width={88}
        />
        <Tooltip content={<CustomTooltip />} cursor={{ fill: "oklch(1 0 0 / 4%)" }} />
        <Bar dataKey="score" radius={[0, 4, 4, 0]}>
          {chartData.map((entry, index) => (
            <Cell key={index} fill={getScoreColor(entry.score).color} fillOpacity={0.8} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
