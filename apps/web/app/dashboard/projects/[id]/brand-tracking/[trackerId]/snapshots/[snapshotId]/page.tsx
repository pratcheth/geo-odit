"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api-client";
import type { BrandTrackingSnapshotDetail, BrandMention } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ArrowLeft,
  Check,
  X,
  ExternalLink,
  AlertTriangle,
  Download,
  Loader2,
  Sparkles,
  CheckCircle2,
  ChevronDown,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { toast } from "sonner";
import { PLATFORM_LABELS } from "@/lib/constants";
import { InfoTooltip } from "@/components/brand-tracking/info-tooltip";
import { CompetitorTable } from "@/components/brand-tracking/competitor-table";

export default function SnapshotDetailPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const projectId = params.id as string;
  const trackerId = params.trackerId as string;
  const snapshotId = params.snapshotId as string;

  const [snapshot, setSnapshot] = useState<BrandTrackingSnapshotDetail | null>(null);
  const [brandName, setBrandName] = useState<string>("");
  const [isLoading, setIsLoading] = useState(true);
  const [isDownloading, setIsDownloading] = useState(false);

  async function handleDownloadPdf() {
    setIsDownloading(true);
    try {
      const token = await getToken();
      if (!token) return;
      const blob = await api.downloadBrandSnapshotReport(token, trackerId, snapshotId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `brand-report-${snapshotId}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed to download report";
      toast.error(message);
    } finally {
      setIsDownloading(false);
    }
  }

  useEffect(() => {
    async function load() {
      try {
        const token = await getToken();
        if (!token) return;
        const [detail, tracker] = await Promise.all([
          api.getBrandTrackerSnapshotDetail(token, trackerId, snapshotId),
          api.getBrandTracker(token, trackerId),
        ]);
        setSnapshot(detail);
        setBrandName(tracker.brand_name);
      } catch (e) {
        console.error(e);
      } finally {
        setIsLoading(false);
      }
    }
    load();
  }, [getToken, trackerId, snapshotId]);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  if (!snapshot) {
    return <div className="text-sm text-muted-foreground">Snapshot not found.</div>;
  }

  const byPlatform = snapshot.results?.by_platform ?? {};
  const competitorSov = snapshot.results?.competitor_sov ?? {};
  const aiSummary = snapshot.results?.ai_summary;
  const topCompetitors = Object.entries(competitorSov)
    .sort(([, a], [, b]) => b - a)
    .slice(0, 5);

  return (
    <div className="space-y-6 animate-fade-up">
      <Link
        href={`/dashboard/projects/${projectId}/brand-tracking/${trackerId}`}
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to tracker
      </Link>

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-heading text-xl font-semibold tracking-tight">
            Snapshot · {new Date(snapshot.captured_at).toLocaleString()}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {snapshot.successful_queries}/{snapshot.total_queries} queries succeeded
          </p>
          {snapshot.error_message && (
            <div className="mt-3 flex items-start gap-2 rounded-md border border-red-500/30 bg-red-500/5 p-3 text-sm text-red-700 dark:text-red-400">
              <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />
              <div>{snapshot.error_message}</div>
            </div>
          )}
        </div>
        {snapshot.status === "completed" && (
          <Button
            size="sm"
            variant="outline"
            onClick={handleDownloadPdf}
            disabled={isDownloading}
            className="gap-2"
          >
            {isDownloading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Download className="h-3.5 w-3.5" />
            )}
            Download PDF
          </Button>
        )}
      </div>

      {/* AI Summary */}
      {aiSummary?.executive_summary && (
        <Card className="border-primary/20 bg-primary/[0.02]">
          <CardHeader className="pb-2 pt-4 px-4">
            <CardTitle className="flex items-center gap-1.5 text-sm font-medium">
              <Sparkles className="h-3.5 w-3.5 text-primary" />
              AI Анализ
            </CardTitle>
          </CardHeader>
          <CardContent className="px-4 pb-4 space-y-3">
            <p className="text-sm leading-relaxed text-foreground/90">
              {aiSummary.executive_summary}
            </p>
            {aiSummary.recommendations && aiSummary.recommendations.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                  Препоръки
                </p>
                <ul className="space-y-1">
                  {aiSummary.recommendations.map((rec, i) => (
                    <li key={i} className="flex items-start gap-2 text-sm">
                      <CheckCircle2 className="h-3.5 w-3.5 mt-0.5 shrink-0 text-primary" />
                      <span>{rec}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Platform breakdown */}
      {Object.keys(byPlatform).length > 0 && (
        <Card>
          <CardHeader className="pb-2 pt-4 px-4">
            <CardTitle className="flex items-center gap-1.5 text-sm font-medium">
              By platform
              <InfoTooltip content="Share of Voice за всяка AI платформа поотделно. Показва къде брандът ви е по-видим и къде има нужда от подобрение." />
            </CardTitle>
          </CardHeader>
          <CardContent className="px-4 pb-4">
            <div className="space-y-2">
              {Object.entries(byPlatform).map(([platform, data]) => {
                const barColor = data.sov >= 60 ? "bg-green-500" : data.sov >= 30 ? "bg-amber-500" : "bg-red-500";
                return (
                  <div key={platform} className="flex items-center gap-3">
                    <div className="w-20 text-xs font-medium">
                      {PLATFORM_LABELS[platform] ?? platform}
                    </div>
                    <div className="flex-1 h-2 rounded-full bg-muted overflow-hidden">
                      <div
                        className={cn("h-full transition-all", barColor)}
                        style={{ width: `${Math.min(data.sov, 100)}%` }}
                      />
                    </div>
                    <div className="w-24 text-right font-mono text-xs tabular-nums">
                      {data.mentioned}/{data.queries} · {data.sov.toFixed(0)}%
                    </div>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Competitor comparison table */}
      {topCompetitors.length > 0 && snapshot.share_of_voice != null && (
        <Card>
          <CardHeader className="pb-2 pt-4 px-4">
            <CardTitle className="flex items-center gap-1.5 text-sm font-medium">
              Brand vs Competitors
              <InfoTooltip content="Сравнение на Share of Voice между вашия бранд и конкурентите. Показва къде стоите спрямо конкуренцията в AI резултатите." />
            </CardTitle>
          </CardHeader>
          <CardContent className="px-4 pb-4">
            <CompetitorTable
              brandName={brandName || "Brand"}
              brandSov={snapshot.share_of_voice}
              competitorSov={competitorSov}
              byPlatform={byPlatform}
            />
          </CardContent>
        </Card>
      )}

      {/* Mentions table */}
      <Card>
        <CardHeader className="pb-2 pt-4 px-4">
          <CardTitle className="text-sm font-medium">Query results</CardTitle>
        </CardHeader>
        <CardContent className="px-4 pb-4">
          <div className="space-y-3">
            {snapshot.mentions.map((m) => (
              <MentionRow key={m.id} mention={m} />
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function MentionRow({ mention }: { mention: BrandMention }) {
  const platformLabel = PLATFORM_LABELS[mention.platform] ?? mention.platform;
  const [showRaw, setShowRaw] = useState(false);
  const hasSummary = !!mention.mention_summary;
  const hasExcerpt = !!mention.raw_response_excerpt;

  return (
    <div className="rounded-md border border-border p-3 space-y-2">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2 min-w-0 flex-1">
          {mention.error ? (
            <AlertTriangle className="h-4 w-4 text-red-500 mt-0.5 shrink-0" />
          ) : mention.was_mentioned ? (
            <div className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-green-500/15">
              <Check className="h-3 w-3 text-green-600" />
            </div>
          ) : (
            <div className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-muted">
              <X className="h-3 w-3 text-muted-foreground" />
            </div>
          )}
          <p className="text-sm leading-tight">{mention.prompt}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Badge variant="outline" className="text-[10px] px-1.5 py-0">
            {platformLabel}
          </Badge>
          {mention.position != null && (
            <Badge variant="outline" className="text-[10px] px-1.5 py-0 font-mono">
              #{mention.position}
            </Badge>
          )}
        </div>
      </div>

      {mention.error && (
        <p className="text-xs text-red-600 dark:text-red-400">{mention.error}</p>
      )}

      {hasSummary ? (
        <div className="space-y-1">
          <p className="text-xs text-foreground/80 border-l-2 border-primary/30 pl-2">
            {mention.mention_summary}
          </p>
          {hasExcerpt && (
            <button
              onClick={() => setShowRaw(!showRaw)}
              className="inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground transition-colors"
            >
              <ChevronDown className={cn("h-3 w-3 transition-transform", showRaw && "rotate-180")} />
              {showRaw ? "Скрий оригинала" : "Покажи оригинала"}
            </button>
          )}
          {showRaw && hasExcerpt && (
            <p className="text-xs text-muted-foreground italic border-l-2 border-muted pl-2">
              &ldquo;{mention.raw_response_excerpt}&rdquo;
            </p>
          )}
        </div>
      ) : hasExcerpt ? (
        <p className="text-xs text-muted-foreground italic border-l-2 border-muted pl-2">
          &ldquo;{mention.raw_response_excerpt}&rdquo;
        </p>
      ) : null}

      {(mention.citation_url || mention.competitors_mentioned.length > 0 || mention.sentiment != null) && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted-foreground">
          {mention.citation_url && (
            <a
              href={mention.citation_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 hover:text-foreground transition-colors"
            >
              <ExternalLink className="h-3 w-3" />
              Citation
            </a>
          )}
          {mention.sentiment != null && (
            <span className={cn(
              "font-mono",
              mention.sentiment > 0.2 ? "text-green-600 dark:text-green-400" :
              mention.sentiment < -0.2 ? "text-red-600 dark:text-red-400" :
              "text-muted-foreground"
            )}>
              sentiment {mention.sentiment > 0 ? "+" : ""}{mention.sentiment.toFixed(2)}
            </span>
          )}
          {mention.competitors_mentioned.length > 0 && (
            <span>
              also mentioned: {mention.competitors_mentioned.join(", ")}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
