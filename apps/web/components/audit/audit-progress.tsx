"use client";

import { useEffect } from "react";
import { useAuditProgress } from "@/hooks/use-audit-progress";
import { CheckCircle2, Circle, Loader2, Zap } from "lucide-react";
import { cn } from "@/lib/utils";

const STEPS = [
  { key: "discovery",  label: "Discovering page",          desc: "Fetching content & metadata" },
  { key: "citability", label: "Citability analysis",        desc: "Answer blocks, structure, stats" },
  { key: "brand",      label: "Brand signals",              desc: "Wikipedia, YouTube, Reddit" },
  { key: "eeat",       label: "E-E-A-T scoring",            desc: "Experience, expertise, trust" },
  { key: "technical",  label: "Technical audit",            desc: "Crawlability, speed, schema" },
  { key: "schema",     label: "Schema markup",              desc: "Structured data validation" },
  { key: "platform",   label: "Platform readiness",         desc: "ChatGPT, Perplexity, Gemini" },
];

interface AuditProgressProps {
  auditId: string;
  onComplete: () => void;
}

export function AuditProgress({ auditId, onComplete }: AuditProgressProps) {
  const { events, isComplete } = useAuditProgress(auditId);

  useEffect(() => {
    if (isComplete) onComplete();
  }, [isComplete, onComplete]);

  const completedSteps = new Set(events.filter((e) => e.status === "completed").map((e) => e.step));
  const runningSteps = new Set(events.filter((e) => e.status === "running").map((e) => e.step));

  const completedCount = completedSteps.size;
  const progress = Math.round((completedCount / STEPS.length) * 100);

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/10">
          <Zap className="h-4 w-4 text-primary animate-pulse" />
        </div>
        <div>
          <p className="font-heading font-semibold text-sm">Analyzing your page</p>
          <p className="text-xs text-muted-foreground">Running {STEPS.length} AI agents in sequence</p>
        </div>
        <span className="ml-auto font-mono text-xs text-muted-foreground">{progress}%</span>
      </div>

      {/* Progress bar */}
      <div className="h-1 w-full rounded-full bg-border overflow-hidden">
        <div
          className="h-full rounded-full bg-primary transition-all duration-500 ease-out"
          style={{ width: `${progress}%` }}
        />
      </div>

      {/* Steps */}
      <div className="space-y-2">
        {STEPS.map(({ key, label, desc }) => {
          const isDone = completedSteps.has(key);
          const isRunning = runningSteps.has(key);

          return (
            <div
              key={key}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 transition-all duration-200",
                isDone && "bg-geo-success/5",
                isRunning && "bg-primary/5 border border-primary/20",
              )}
            >
              {isDone ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-geo-success" />
              ) : isRunning ? (
                <Loader2 className="h-4 w-4 shrink-0 text-primary animate-spin" />
              ) : (
                <Circle className="h-4 w-4 shrink-0 text-muted-foreground/30" />
              )}
              <div className="flex-1 min-w-0">
                <p className={cn(
                  "text-sm leading-tight",
                  isDone ? "text-muted-foreground line-through" : isRunning ? "font-medium" : "text-muted-foreground/50"
                )}>
                  {label}
                </p>
                {isRunning && (
                  <p className="text-xs text-muted-foreground mt-0.5">{desc}</p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
