"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { cn } from "@/lib/utils";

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

function barColor(score: number, max: number): string {
  const pct = score / max;
  if (pct >= 0.75) return "bg-geo-success";
  if (pct >= 0.5) return "bg-geo-warning";
  return "bg-geo-danger";
}

export function ScoreBreakdown({ dimension, breakdown, benchmarkText }: ScoreBreakdownProps) {
  const [open, setOpen] = useState(false);
  if (!breakdown || Object.keys(breakdown).length === 0) return null;

  const entries = Object.entries(breakdown) as [string, SubScore][];

  return (
    <div className="mt-2 w-full">
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-center gap-1 text-[10px] text-muted-foreground/60 hover:text-muted-foreground transition-colors py-1"
      >
        {open ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
        {open ? "hide" : "breakdown"}
      </button>

      {open && (
        <div className="mt-2 space-y-2.5 border-t border-border pt-2">
          {entries.map(([key, sub]) => (
            <div key={key}>
              <div className="flex items-center justify-between mb-1">
                <span className="text-[10px] text-muted-foreground capitalize leading-none">{key.replace(/_/g, " ")}</span>
                <span className="font-mono text-[10px] text-muted-foreground">{sub.score}/{sub.max}</span>
              </div>
              <div className="h-1 w-full rounded-full bg-border">
                <div
                  className={cn("h-1 rounded-full transition-all", barColor(sub.score, sub.max))}
                  style={{ width: `${(sub.score / sub.max) * 100}%` }}
                />
              </div>
              {sub.note && (
                <p className="mt-0.5 text-[10px] text-muted-foreground/60 leading-tight">{sub.note}</p>
              )}
            </div>
          ))}
          {benchmarkText && (
            <p className="text-[10px] text-primary/70 pt-1.5 border-t border-border leading-snug">{benchmarkText}</p>
          )}
        </div>
      )}
    </div>
  );
}
