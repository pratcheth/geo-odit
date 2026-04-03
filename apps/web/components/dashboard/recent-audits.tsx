"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { getScoreColor } from "@/lib/constants";
import Link from "next/link";
import { Activity, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";

const statusVariants: Record<string, string> = {
  completed: "text-geo-success border-geo-success/30 bg-geo-success/10",
  running: "text-primary border-primary/30 bg-primary/10",
  pending: "text-geo-warning border-geo-warning/30 bg-geo-warning/10",
  failed: "text-destructive border-destructive/30 bg-destructive/10",
};

export function RecentAudits() {
  const { getToken } = useAuth();
  const [audits, setAudits] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function fetchAudits() {
      try {
        const token = await getToken();
        if (token) {
          const data = await api.getRecentAudits(token);
          setAudits(data);
        }
      } catch (e) {
        console.error("Failed to fetch audits:", e);
      } finally {
        setIsLoading(false);
      }
    }
    fetchAudits();
  }, [getToken]);

  return (
    <Card className="bg-card border border-border rounded-lg">
      <CardHeader className="pb-3 pt-4 px-4">
        <div className="flex items-center justify-between">
          <CardTitle className="text-sm font-medium text-foreground flex items-center gap-2">
            Recent Audits
            {!isLoading && audits.length > 0 && (
              <span className="inline-flex items-center justify-center rounded-full bg-muted px-2 py-0.5 text-xs font-mono text-muted-foreground">
                {audits.length}
              </span>
            )}
          </CardTitle>
          <Link href="/dashboard/projects">
            <Button variant="ghost" size="sm" className="h-7 gap-1 text-xs text-muted-foreground hover:text-foreground">
              View all
              <ArrowRight className="h-3 w-3" />
            </Button>
          </Link>
        </div>
      </CardHeader>
      <CardContent className="px-4 pb-4">
        {isLoading ? (
          <div className="space-y-2">
            {[1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-12 w-full rounded-md" />
            ))}
          </div>
        ) : audits.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-muted">
              <Activity className="h-5 w-5 text-muted-foreground" />
            </div>
            <p className="mb-1 text-sm font-medium">No audits yet</p>
            <p className="mb-4 text-xs text-muted-foreground">Run your first audit to see results here</p>
            <Link href="/dashboard/projects">
              <Button size="sm" variant="outline" className="gap-2 text-xs">
                Run Audit
              </Button>
            </Link>
          </div>
        ) : (
          <div className="space-y-1">
            {audits.map((audit) => (
              <div
                key={audit.id}
                className="group flex items-center justify-between rounded-md border border-transparent px-3 py-2.5 transition-colors hover:border-border hover:bg-muted/40"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium leading-tight max-w-xs">
                    {audit.url}
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {new Date(audit.created_at).toLocaleDateString(undefined, {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </p>
                </div>
                <div className="ml-3 flex items-center gap-2 shrink-0">
                  {audit.geo_score != null && (
                    <span
                      className="font-mono text-sm font-bold tabular-nums"
                      style={{ color: getScoreColor(audit.geo_score).color }}
                    >
                      {Math.round(audit.geo_score)}
                    </span>
                  )}
                  <Badge
                    variant="outline"
                    className={`text-[10px] px-1.5 py-0 capitalize border ${statusVariants[audit.status] ?? ""}`}
                  >
                    {audit.status}
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
