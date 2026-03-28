"use client";

import { useUsage } from "@/hooks/use-usage";

export function UsageMeter() {
  const { usage, isLoading } = useUsage();

  if (isLoading || !usage) return null;

  const { audits_used, audits_limit } = usage;
  const isUnlimited = audits_limit === null;
  const percentage = isUnlimited ? 0 : (audits_used / audits_limit!) * 100;

  return (
    <div className="flex items-center gap-2 text-sm text-gray-600">
      <span>
        {audits_used}{isUnlimited ? "" : `/${audits_limit}`} audits
      </span>
      {!isUnlimited && (
        <div className="h-2 w-20 rounded-full bg-gray-200">
          <div
            className={`h-full rounded-full transition-all ${
              percentage >= 90 ? "bg-red-500" : percentage >= 70 ? "bg-yellow-500" : "bg-green-500"
            }`}
            style={{ width: `${Math.min(percentage, 100)}%` }}
          />
        </div>
      )}
    </div>
  );
}
