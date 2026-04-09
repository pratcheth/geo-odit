"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api-client";
import type { BrandTracker } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ArrowLeft, ArrowRight, Plus, Radar, Clock, Power } from "lucide-react";
import { cn } from "@/lib/utils";

export default function BrandTrackingListPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const projectId = params.id as string;
  const [trackers, setTrackers] = useState<BrandTracker[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const token = await getToken();
        if (!token) return;
        const list = await api.getProjectBrandTrackers(token, projectId);
        setTrackers(list);
      } catch (e) {
        console.error(e);
      } finally {
        setIsLoading(false);
      }
    }
    load();
  }, [getToken, projectId]);

  return (
    <div className="space-y-6 animate-fade-up">
      <Link
        href={`/dashboard/projects/${projectId}`}
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to project
      </Link>

      <div className="flex items-start justify-between">
        <div>
          <h1 className="font-heading text-2xl font-semibold tracking-tight">Brand Tracking</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Monitor how AI models mention your brand across Perplexity, Claude and ChatGPT.
            Available on Starter and above.
          </p>
        </div>
        <Link href={`/dashboard/projects/${projectId}/brand-tracking/new`}>
          <Button size="sm" className="gap-2">
            <Plus className="h-3.5 w-3.5" />
            New tracker
          </Button>
        </Link>
      </div>

      <Card>
        <CardHeader className="pb-3 pt-4 px-4">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            Trackers
            {trackers.length > 0 && (
              <span className="inline-flex items-center justify-center rounded-full bg-muted px-2 py-0.5 text-xs font-mono text-muted-foreground">
                {trackers.length}
              </span>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="px-4 pb-4">
          {isLoading ? (
            <div className="space-y-2">
              {[1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-14 w-full rounded-md" />
              ))}
            </div>
          ) : trackers.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12">
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-muted">
                <Radar className="h-5 w-5 text-muted-foreground" />
              </div>
              <p className="mb-1 text-sm font-medium">No trackers yet</p>
              <p className="mb-4 text-xs text-muted-foreground">
                Set up prompts and let the AI tell you how often your brand gets mentioned.
              </p>
              <Link href={`/dashboard/projects/${projectId}/brand-tracking/new`}>
                <Button size="sm" variant="outline" className="gap-2 text-xs">
                  <Plus className="h-3 w-3" />
                  Create first tracker
                </Button>
              </Link>
            </div>
          ) : (
            <div className="space-y-1">
              {trackers.map((t) => (
                <Link
                  key={t.id}
                  href={`/dashboard/projects/${projectId}/brand-tracking/${t.id}`}
                >
                  <div className="group flex items-center justify-between rounded-md border border-transparent px-3 py-2.5 transition-colors hover:border-border hover:bg-muted/40 cursor-pointer">
                    <div className="flex items-center gap-3 min-w-0 flex-1">
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-muted">
                        <Radar className="h-4 w-4 text-muted-foreground" />
                      </div>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium leading-tight">{t.brand_name}</p>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {t.prompts.length} prompts · {t.platforms.join(", ")} · {t.frequency}
                        </p>
                      </div>
                    </div>
                    <div className="ml-3 flex items-center gap-2 shrink-0">
                      {t.last_run_at ? (
                        <span className="inline-flex items-center gap-1 text-[10px] text-muted-foreground font-mono">
                          <Clock className="h-3 w-3" />
                          {new Date(t.last_run_at).toLocaleDateString()}
                        </span>
                      ) : (
                        <span className="text-[10px] text-muted-foreground italic">never run</span>
                      )}
                      <Badge
                        variant="outline"
                        className={cn(
                          "text-[10px] px-1.5 py-0 gap-1",
                          t.enabled
                            ? "border-green-500/30 bg-green-500/5 text-green-700 dark:text-green-400"
                            : "border-muted-foreground/30 text-muted-foreground",
                        )}
                      >
                        <Power className="h-2.5 w-2.5" />
                        {t.enabled ? "Active" : "Paused"}
                      </Badge>
                      <ArrowRight className="h-3.5 w-3.5 text-muted-foreground/30 transition-all group-hover:text-primary group-hover:translate-x-0.5" />
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
