"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";

export interface SubScore {
  score: number;
  max: number;
  note: string;
}

interface ScoreBreakdownProps {
  dimension: string;
  breakdown: Record<string, SubScore>;
  benchmarkText?: string;
}

function scoreBarColor(score: number, max: number): string {
  const pct = score / max;
  if (pct >= 0.75) return "bg-green-500";
  if (pct >= 0.5) return "bg-yellow-500";
  return "bg-red-400";
}

export function ScoreBreakdown({ dimension, breakdown, benchmarkText }: ScoreBreakdownProps) {
  const [open, setOpen] = useState(false);

  if (!breakdown || Object.keys(breakdown).length === 0) return null;

  const entries = Object.entries(breakdown) as [string, SubScore][];

  return (
    <div className="mt-1">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-1 text-xs text-gray-400 hover:text-gray-600 transition-colors"
      >
        {open ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
        {open ? "Скрий детайли" : "Виж детайли"}
      </button>

      {open && (
        <div className="mt-2 space-y-2 text-xs">
          {entries.map(([key, sub]) => (
            <div key={key}>
              <div className="flex items-center justify-between mb-0.5">
                <span className="text-gray-600 capitalize">{key.replace(/_/g, " ")}</span>
                <span className="text-gray-500 font-medium">{sub.score}/{sub.max}</span>
              </div>
              <div className="w-full bg-gray-100 rounded-full h-1.5">
                <div
                  className={`h-1.5 rounded-full ${scoreBarColor(sub.score, sub.max)}`}
                  style={{ width: `${(sub.score / sub.max) * 100}%` }}
                />
              </div>
              {sub.note && (
                <p className="text-gray-400 mt-0.5 leading-tight">{sub.note}</p>
              )}
            </div>
          ))}
          {benchmarkText && (
            <p className="text-blue-600 pt-1 border-t border-gray-100">{benchmarkText}</p>
          )}
        </div>
      )}
    </div>
  );
}
