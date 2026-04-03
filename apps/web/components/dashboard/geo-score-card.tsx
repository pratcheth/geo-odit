"use client";

import { getScoreColor } from "@/lib/constants";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScoreBreakdown, SubScore } from "@/components/dashboard/score-breakdown";
import { cn } from "@/lib/utils";

interface GeoScoreCardProps {
  score: number;
  label?: string;
  breakdown?: Record<string, SubScore>;
  benchmarkText?: string;
  className?: string;
}

export function GeoScoreCard({ score, label = "GEO Score", breakdown, benchmarkText, className }: GeoScoreCardProps) {
  const { color, label: scoreLabel } = getScoreColor(score);
  const circumference = 2 * Math.PI * 40;
  const offset = circumference - (score / 100) * circumference;

  // Determine glow class
  const glowClass = score >= 75 ? "score-glow-success" : score >= 50 ? "score-glow-warning" : "score-glow-danger";

  return (
    <Card className={cn("overflow-hidden", className)}>
      <CardHeader className="pb-1 pt-4 px-4">
        <CardTitle className="text-xs font-medium text-muted-foreground uppercase tracking-widest">{label}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col items-center pb-4 px-4">
        <div className={cn("relative h-24 w-24 my-1", glowClass)}>
          <svg className="h-24 w-24 -rotate-90" viewBox="0 0 100 100">
            <circle cx="50" cy="50" r="40" fill="none" stroke="oklch(1 0 0 / 6%)" strokeWidth="7" />
            <circle
              cx="50" cy="50" r="40" fill="none"
              stroke={color} strokeWidth="7"
              strokeDasharray={circumference} strokeDashoffset={offset}
              strokeLinecap="round"
              className="transition-all duration-1000 ease-out"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="font-mono text-2xl font-bold leading-none" style={{ color }}>{Math.round(score)}</span>
            <span className="mt-0.5 text-[10px] text-muted-foreground">{scoreLabel}</span>
          </div>
        </div>
        {breakdown && (
          <div className="w-full mt-2">
            <ScoreBreakdown dimension={label} breakdown={breakdown} benchmarkText={benchmarkText} />
          </div>
        )}
      </CardContent>
    </Card>
  );
}
