"use client";

import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { AlertTriangle } from "lucide-react";

export default function DashboardError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="flex h-full items-center justify-center py-24">
      <div className="text-center space-y-4 max-w-sm">
        <div className="flex justify-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full border border-destructive/30 bg-destructive/10">
            <AlertTriangle className="h-5 w-5 text-destructive" />
          </div>
        </div>
        <h2 className="font-heading text-lg font-semibold">Something went wrong</h2>
        <p className="text-sm text-muted-foreground">{error.message || "Failed to load this page."}</p>
        <Button onClick={reset} size="sm" variant="outline">Try again</Button>
      </div>
    </div>
  );
}
