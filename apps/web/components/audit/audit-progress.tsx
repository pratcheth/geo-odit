"use client";

import { useEffect } from "react";
import { useAuditProgress } from "@/hooks/use-audit-progress";
import { CheckCircle, Circle, Loader2 } from "lucide-react";

const STEPS = [
  { key: "fetch", label: "Fetching page..." },
  { key: "analyze", label: "Running analyzers..." },
  { key: "score", label: "Calculating score..." },
  { key: "plan", label: "Generating action plan..." },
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

  const completedSteps = new Set(
    events.filter((e) => e.status === "completed").map((e) => e.step)
  );
  const runningSteps = new Set(
    events.filter((e) => e.status === "running").map((e) => e.step)
  );

  return (
    <div className="space-y-4 p-6">
      <h2 className="text-lg font-semibold">Audit in progress...</h2>
      <div className="space-y-3">
        {STEPS.map(({ key, label }) => (
          <div key={key} className="flex items-center gap-3">
            {completedSteps.has(key) ? (
              <CheckCircle className="h-5 w-5 text-green-500" />
            ) : runningSteps.has(key) ? (
              <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />
            ) : (
              <Circle className="h-5 w-5 text-gray-300" />
            )}
            <span className={completedSteps.has(key) ? "text-green-700" : "text-gray-600"}>
              {label}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
