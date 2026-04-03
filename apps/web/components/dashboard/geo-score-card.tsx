"use client";

import { getScoreColor } from "@/lib/constants";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScoreBreakdown } from "@/components/dashboard/score-breakdown";

interface SubScore {
  score: number;
  max: number;
  note: string;
}

interface GeoScoreCardProps {
  score: number;
  label?: string;
  breakdown?: Record<string, SubScore>;
  benchmarkText?: string;
}

export function GeoScoreCard({ score, label = "GEO Score", breakdown, benchmarkText }: GeoScoreCardProps) {
  const { color, label: scoreLabel } = getScoreColor(score);
  const circumference = 2 * Math.PI * 45;
  const offset = circumference - (score / 100) * circumference;

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-gray-600">{label}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col items-center">
        <div className="relative h-32 w-32">
          <svg className="h-32 w-32 -rotate-90" viewBox="0 0 100 100">
            <circle cx="50" cy="50" r="45" fill="none" stroke="#e5e7eb" strokeWidth="8" />
            <circle
              cx="50" cy="50" r="45" fill="none" stroke={color} strokeWidth="8"
              strokeDasharray={circumference} strokeDashoffset={offset}
              strokeLinecap="round" className="transition-all duration-1000"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-3xl font-bold" style={{ color }}>{Math.round(score)}</span>
            <span className="text-xs text-gray-500">{scoreLabel}</span>
          </div>
        </div>
        {breakdown && (
          <div className="w-full mt-2">
            <ScoreBreakdown
              dimension={label}
              breakdown={breakdown}
              benchmarkText={benchmarkText}
            />
          </div>
        )}
      </CardContent>
    </Card>
  );
}
