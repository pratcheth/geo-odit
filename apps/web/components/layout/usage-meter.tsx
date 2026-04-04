"use client";

import { useUsage } from "@/hooks/use-usage";
import { cn } from "@/lib/utils";

export function UsageMeter() {
  const { usage, isLoading } = useUsage();

  if (isLoading || !usage) return null;

  const { audits_used, audits_limit } = usage;
  const isUnlimited = audits_limit === null;
  const percentage = isUnlimited ? 0 : (audits_used / audits_limit!) * 100;

  return (
    <div className="flex flex-col gap-1.5 px-1">
      <div className="flex items-center justify-between">
        <span className="text-[11px] text-muted-foreground/60">
          {audits_used}{isUnlimited ? "" : ` / ${audits_limit}`} audits
        </span>
        {!isUnlimited && (
          <span className="font-mono text-[10px] text-muted-foreground/40">
            {Math.round(percentage)}%
          </span>
        )}
      </div>
      {!isUnlimited && (
        <div className="h-0.5 w-full rounded-full bg-border">
          <div
            className={cn(
              "h-0.5 rounded-full transition-all",
              percentage >= 90 ? "bg-geo-danger" : percentage >= 70 ? "bg-geo-warning" : "bg-geo-success"
            )}
            style={{ width: `${Math.min(percentage, 100)}%` }}
          />
        </div>
      )}
    </div>
  );
}
