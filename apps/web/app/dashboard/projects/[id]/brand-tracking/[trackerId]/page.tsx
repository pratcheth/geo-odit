"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, ApiError } from "@/lib/api-client";
import type {
  BrandTracker,
  BrandTrackingSnapshot,
  BrandTrackingTrend,
} from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ArrowLeft,
  ArrowRight,
  Play,
  Trash2,
  Power,
  Radar,
  Loader2,
  AlertTriangle,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { toast } from "sonner";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

const SNAPSHOT_STATUS_VARIANTS: Record<string, string> = {
  pending: "border-muted-foreground/30 text-muted-foreground",
  running: "border-blue-500/30 bg-blue-500/5 text-blue-700 dark:text-blue-400",
  completed: "border-green-500/30 bg-green-500/5 text-green-700 dark:text-green-400",
  failed: "border-red-500/30 bg-red-500/5 text-red-700 dark:text-red-400",
};

export default function BrandTrackerDetailPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;
  const trackerId = params.trackerId as string;

  const [tracker, setTracker] = useState<BrandTracker | null>(null);
  const [snapshots, setSnapshots] = useState<BrandTrackingSnapshot[]>([]);
  const [trend, setTrend] = useState<BrandTrackingTrend | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRunning, setIsRunning] = useState(false);
  const [isToggling, setIsToggling] = useState(false);

  async function loadAll() {
    const token = await getToken();
    if (!token) return;
    const [t, snaps, tr] = await Promise.all([
      api.getBrandTracker(token, trackerId),
      api.getBrandTrackerSnapshots(token, trackerId, { limit: 20 }),
      api.getBrandTrackerTrend(token, trackerId, 30),
    ]);
    setTracker(t);
    setSnapshots(snaps);
    setTrend(tr);
  }

  useEffect(() => {
    async function initial() {
      try {
        await loadAll();
      } catch (e) {
        console.error(e);
      } finally {
        setIsLoading(false);
      }
    }
    initial();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [getToken, trackerId]);

  // Poll while any snapshot is pending/running
  useEffect(() => {
    const hasPending = snapshots.some(
      (s) => s.status === "pending" || s.status === "running",
    );
    if (!hasPending) return;
    const interval = setInterval(() => {
      loadAll().catch(console.error);
    }, 5000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [snapshots]);

  async function handleRunNow() {
    setIsRunning(true);
    try {
      const token = await getToken();
      if (!token) return;
      await api.runBrandTrackerNow(token, trackerId);
      toast.success("Snapshot queued — this usually takes 30-90 seconds");
      // Trigger an immediate reload so the new pending snapshot shows up
      setTimeout(() => loadAll().catch(console.error), 1000);
    } catch (err: unknown) {
      const message =
        err instanceof ApiError ? err.message : err instanceof Error ? err.message : "Failed";
      toast.error(message);
    } finally {
      setIsRunning(false);
    }
  }

  async function handleToggleEnabled() {
    if (!tracker) return;
    setIsToggling(true);
    try {
      const token = await getToken();
      if (!token) return;
      const updated = await api.updateBrandTracker(token, trackerId, {
        enabled: !tracker.enabled,
      });
      setTracker(updated);
      toast.success(updated.enabled ? "Tracker resumed" : "Tracker paused");
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed";
      toast.error(message);
    } finally {
      setIsToggling(false);
    }
  }

  async function handleDelete() {
    if (!confirm("Delete this tracker and all its snapshots? This can't be undone.")) return;
    try {
      const token = await getToken();
      if (!token) return;
      await api.deleteBrandTracker(token, trackerId);
      toast.success("Tracker deleted");
      router.push(`/dashboard/projects/${projectId}/brand-tracking`);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed";
      toast.error(message);
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (!tracker) {
    return (
      <div className="text-sm text-muted-foreground">Tracker not found.</div>
    );
  }

  const latest = snapshots.find((s) => s.status === "completed");

  return (
    <div className="space-y-6 animate-fade-up">
      <Link
        href={`/dashboard/projects/${projectId}/brand-tracking`}
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to trackers
      </Link>

      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="font-heading text-2xl font-semibold tracking-tight">
              {tracker.brand_name}
            </h1>
            <Badge
              variant="outline"
              className={cn(
                "text-[10px] px-1.5 py-0 gap-1",
                tracker.enabled
                  ? "border-green-500/30 bg-green-500/5 text-green-700 dark:text-green-400"
                  : "border-muted-foreground/30 text-muted-foreground",
              )}
            >
              <Power className="h-2.5 w-2.5" />
              {tracker.enabled ? "Active" : "Paused"}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            {tracker.prompts.length} prompts · {tracker.platforms.join(", ")} · {tracker.frequency}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={handleToggleEnabled}
            disabled={isToggling}
            className="gap-2"
          >
            <Power className="h-3.5 w-3.5" />
            {tracker.enabled ? "Pause" : "Resume"}
          </Button>
          <Button
            size="sm"
            onClick={handleRunNow}
            disabled={isRunning || !tracker.enabled}
            className="gap-2"
          >
            {isRunning ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            Run now
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={handleDelete}
            className="gap-2 text-red-600 hover:text-red-600 hover:bg-red-500/5"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Latest snapshot summary */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <MetricCard
          label="Share of Voice"
          value={latest?.share_of_voice != null ? `${latest.share_of_voice}%` : "—"}
          hint="% of queries mentioning your brand"
        />
        <MetricCard
          label="Citation rate"
          value={latest?.citation_rate != null ? `${latest.citation_rate}%` : "—"}
          hint="% of mentions that link to you"
        />
        <MetricCard
          label="Avg. position"
          value={latest?.avg_position != null ? `#${latest.avg_position}` : "—"}
          hint="Rank among named brands"
        />
        <MetricCard
          label="Sentiment"
          value={
            latest?.sentiment_score != null
              ? latest.sentiment_score > 0
                ? `+${latest.sentiment_score}`
                : latest.sentiment_score.toFixed(2)
              : "—"
          }
          hint="-1 negative … +1 positive"
        />
      </div>

      {/* Trend chart */}
      <Card>
        <CardHeader className="pb-2 pt-4 px-4">
          <CardTitle className="text-sm font-medium">Share of Voice trend</CardTitle>
        </CardHeader>
        <CardContent className="px-4 pb-4">
          {trend && trend.points.length >= 2 ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={trend.points.map((p) => ({
                    date: new Date(p.captured_at).toLocaleDateString(undefined, {
                      month: "short",
                      day: "numeric",
                    }),
                    sov: p.share_of_voice,
                    sentiment: p.sentiment_score,
                  }))}
                  margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis
                    tick={{ fontSize: 11 }}
                    domain={[0, 100]}
                    tickFormatter={(v) => `${v}%`}
                  />
                  <Tooltip
                    contentStyle={{
                      fontSize: 12,
                      borderRadius: 6,
                      border: "1px solid hsl(var(--border))",
                      background: "hsl(var(--background))",
                    }}
                    formatter={(value) => [`${value}%`, "SoV"]}
                  />
                  <Line
                    type="monotone"
                    dataKey="sov"
                    stroke="hsl(var(--primary))"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                    activeDot={{ r: 5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-40 flex-col items-center justify-center text-center">
              <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-muted">
                <Radar className="h-5 w-5 text-muted-foreground" />
              </div>
              <p className="text-xs text-muted-foreground">
                Need at least 2 completed snapshots to show a trend. Run the tracker a few times.
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Snapshots list */}
      <Card>
        <CardHeader className="pb-3 pt-4 px-4">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            Recent snapshots
            {snapshots.length > 0 && (
              <span className="inline-flex items-center justify-center rounded-full bg-muted px-2 py-0.5 text-xs font-mono text-muted-foreground">
                {snapshots.length}
              </span>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="px-4 pb-4">
          {snapshots.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-10">
              <p className="text-xs text-muted-foreground">
                No snapshots yet. Click &ldquo;Run now&rdquo; to create the first one.
              </p>
            </div>
          ) : (
            <div className="space-y-1">
              {snapshots.map((s) => (
                <Link
                  key={s.id}
                  href={`/dashboard/projects/${projectId}/brand-tracking/${trackerId}/snapshots/${s.id}`}
                >
                  <div className="group flex items-center justify-between rounded-md border border-transparent px-3 py-2.5 transition-colors hover:border-border hover:bg-muted/40 cursor-pointer">
                    <div className="flex items-center gap-3 min-w-0 flex-1">
                      {s.status === "failed" ? (
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-red-500/10">
                          <AlertTriangle className="h-4 w-4 text-red-500" />
                        </div>
                      ) : (
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-muted">
                          <Radar className="h-4 w-4 text-muted-foreground" />
                        </div>
                      )}
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium leading-tight">
                          {new Date(s.captured_at).toLocaleString()}
                        </p>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {s.successful_queries}/{s.total_queries} queries · ${Number(s.cost_usd).toFixed(4)}
                          {s.error_message && ` · ${s.error_message.slice(0, 60)}`}
                        </p>
                      </div>
                    </div>
                    <div className="ml-3 flex items-center gap-2 shrink-0">
                      {s.share_of_voice != null && (
                        <span className="font-mono text-sm font-bold tabular-nums">
                          {s.share_of_voice}%
                        </span>
                      )}
                      <Badge
                        variant="outline"
                        className={cn(
                          "text-[10px] px-1.5 py-0 capitalize",
                          SNAPSHOT_STATUS_VARIANTS[s.status],
                        )}
                      >
                        {s.status}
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

function MetricCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint: string;
}) {
  return (
    <Card>
      <CardContent className="p-4">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">
          {label}
        </p>
        <p className="mt-1 font-mono text-2xl font-bold tabular-nums">{value}</p>
        <p className="mt-0.5 text-[10px] text-muted-foreground">{hint}</p>
      </CardContent>
    </Card>
  );
}
