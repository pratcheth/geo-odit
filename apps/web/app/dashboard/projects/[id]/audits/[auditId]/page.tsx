"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api-client";
import { GeoScoreCard } from "@/components/dashboard/geo-score-card";
import { GeoRadarChart } from "@/components/charts/geo-radar-chart";
import { PlatformBarChart } from "@/components/charts/platform-bar-chart";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ArrowLeft, AlertTriangle } from "lucide-react";

const SEVERITY_ORDER: Record<string, number> = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3 };
const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "bg-red-500/10 text-red-400 border-red-500/20",
  HIGH: "bg-orange-500/10 text-orange-400 border-orange-500/20",
  MEDIUM: "bg-yellow-500/10 text-yellow-400 border-yellow-500/20",
  LOW: "bg-muted text-muted-foreground border-border",
};
const PLATFORM_LABELS: Record<string, string> = {
  chatgpt: "ChatGPT",
  perplexity: "Perplexity",
  google_aio: "Google AI Overviews",
  gemini: "Gemini",
  bing_copilot: "Bing Copilot",
};

export default function AuditResultPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const projectId = params.id as string;
  const auditId = params.auditId as string;
  const [audit, setAudit] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function fetchAudit() {
      try {
        const token = await getToken();
        if (!token) return;
        const data = await api.getAudit(token, projectId, auditId);
        setAudit(data);
      } catch (e) {
        console.error(e);
      } finally {
        setIsLoading(false);
      }
    }
    fetchAudit();
  }, [getToken, projectId, auditId]);

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="space-y-2">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-7 w-96" />
          <Skeleton className="h-5 w-24" />
        </div>
        <div className="flex justify-center">
          <Skeleton className="h-48 w-48 rounded-full" />
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-72 rounded-xl" />
          <Skeleton className="h-72 rounded-xl" />
        </div>
      </div>
    );
  }

  if (!audit) {
    return (
      <div className="flex items-center justify-center min-h-[40vh]">
        <Card className="w-full max-w-md">
          <CardContent className="py-12 text-center space-y-3">
            <div className="flex justify-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-destructive/10">
                <AlertTriangle className="h-6 w-6 text-destructive" />
              </div>
            </div>
            <p className="font-heading font-semibold">Audit not found</p>
            <p className="text-sm text-muted-foreground">This audit may have been deleted or does not exist.</p>
            <Link
              href={`/dashboard/projects/${projectId}`}
              className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to project
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (audit.status === "pending" || audit.status === "running") {
    return (
      <div className="flex items-center justify-center min-h-[40vh]">
        <Card className="w-full max-w-md">
          <CardContent className="py-12 text-center space-y-2">
            <Badge variant="outline" className="capitalize">{audit.status}</Badge>
            <p className="text-sm text-muted-foreground">Audit is still in progress…</p>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (audit.status === "failed") {
    return (
      <div className="flex items-center justify-center min-h-[40vh]">
        <Card className="w-full max-w-md">
          <CardContent className="py-12 text-center space-y-3">
            <div className="flex justify-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-destructive/10">
                <AlertTriangle className="h-6 w-6 text-destructive" />
              </div>
            </div>
            <Badge className="bg-destructive/10 text-destructive border-destructive/20">Failed</Badge>
            <p className="text-sm text-muted-foreground">{audit.error_message || "The audit failed to complete."}</p>
            <Link
              href={`/dashboard/projects/${projectId}`}
              className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to project
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  const results = audit.results || {};
  const issues: any[] = (results.issues || []).sort(
    (a: any, b: any) => (SEVERITY_ORDER[a.severity] ?? 4) - (SEVERITY_ORDER[b.severity] ?? 4)
  );
  const actionPlan: any[] = results.action_plan || [];
  const platformBreakdown: Record<string, number> = audit.platform_breakdown || results.platform_breakdown || {};
  const hasPlatformData = Object.keys(platformBreakdown).length > 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <Link
          href={`/dashboard/projects/${projectId}`}
          className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors mb-3"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to project
        </Link>
        <h1 className="font-heading text-xl font-semibold mt-2 truncate">{audit.url}</h1>
        {audit.business_type && (
          <Badge variant="outline" className="mt-2 text-xs">{audit.business_type}</Badge>
        )}
      </div>

      {/* Hero GEO Score */}
      <div className="flex justify-center py-2">
        <GeoScoreCard score={audit.geo_score || 0} label="GEO Score" className="w-48" />
      </div>

      {/* 6-dimension grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <GeoScoreCard
          score={audit.citability_score || 0}
          label="Citability"
          breakdown={audit.score_breakdown?.citability}
          benchmarkText={audit.benchmark_context?.citability}
        />
        <GeoScoreCard
          score={audit.brand_score || 0}
          label="Brand"
          breakdown={audit.score_breakdown?.brand}
          benchmarkText={audit.benchmark_context?.brand}
        />
        <GeoScoreCard
          score={audit.eeat_score || 0}
          label="E-E-A-T"
          breakdown={audit.score_breakdown?.eeat}
          benchmarkText={audit.benchmark_context?.eeat}
        />
        <GeoScoreCard
          score={audit.technical_score || 0}
          label="Technical"
          breakdown={audit.score_breakdown?.technical}
          benchmarkText={audit.benchmark_context?.technical}
        />
        <GeoScoreCard
          score={audit.schema_score || 0}
          label="Schema"
          breakdown={audit.score_breakdown?.schema}
          benchmarkText={audit.benchmark_context?.schema}
        />
        <GeoScoreCard
          score={audit.platform_score || 0}
          label="Platform"
          breakdown={audit.score_breakdown?.platform}
          benchmarkText={audit.benchmark_context?.platform}
        />
      </div>

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Score Breakdown</CardTitle>
          </CardHeader>
          <CardContent>
            <GeoRadarChart
              citability={audit.citability_score || 0}
              brand={audit.brand_score || 0}
              eeat={audit.eeat_score || 0}
              technical={audit.technical_score || 0}
              schema={audit.schema_score || 0}
              platform={audit.platform_score || 0}
            />
          </CardContent>
        </Card>
        {hasPlatformData && (
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Platform Readiness</CardTitle>
            </CardHeader>
            <CardContent>
              <PlatformBarChart data={platformBreakdown} />
            </CardContent>
          </Card>
        )}
      </div>

      {/* Tabs: Action Plan + Issues */}
      <Tabs defaultValue="action-plan">
        <TabsList>
          <TabsTrigger value="action-plan">Action Plan</TabsTrigger>
          <TabsTrigger value="issues">
            Issues
            {issues.length > 0 && (
              <span className="ml-1.5 rounded-full bg-destructive/15 text-destructive text-xs px-1.5 py-0.5 font-mono leading-none">
                {issues.length}
              </span>
            )}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="action-plan">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Action Plan</CardTitle>
            </CardHeader>
            <CardContent>
              {actionPlan.length ? (
                <div className="space-y-3">
                  {actionPlan.map((item: any, i: number) => (
                    <div key={i} className="rounded-lg border border-border bg-muted/30 p-4">
                      <div className="flex items-center gap-2 mb-2">
                        <Badge
                          className={
                            item.priority === "high"
                              ? "bg-red-500/10 text-red-400 border-red-500/20"
                              : item.priority === "medium"
                              ? "bg-yellow-500/10 text-yellow-400 border-yellow-500/20"
                              : "bg-muted text-muted-foreground border-border"
                          }
                          variant="outline"
                        >
                          {item.priority}
                        </Badge>
                        <span className="font-medium text-sm">{item.title}</span>
                      </div>
                      {item.impact && (
                        <p className="text-xs text-muted-foreground mb-2">{item.impact}</p>
                      )}
                      {item.steps?.length > 0 && (
                        <ol className="list-decimal list-inside space-y-1">
                          {item.steps.map((step: string, j: number) => (
                            <li key={j} className="text-xs text-muted-foreground">{step}</li>
                          ))}
                        </ol>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">No actions generated.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="issues">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Issues Found</CardTitle>
            </CardHeader>
            <CardContent>
              {issues.length ? (
                <div className="space-y-3">
                  {issues.map((issue: any, i: number) => (
                    <div key={i} className="rounded-lg border border-border bg-muted/30 p-4">
                      <div className="flex flex-wrap items-center gap-2 mb-1">
                        <Badge
                          className={SEVERITY_COLORS[issue.severity] || "bg-muted text-muted-foreground border-border"}
                          variant="outline"
                        >
                          {issue.severity}
                        </Badge>
                        <Badge variant="outline" className="text-xs">{issue.category}</Badge>
                        <span className="font-medium text-sm">{issue.title}</span>
                      </div>
                      {issue.description && (
                        <p className="text-xs text-muted-foreground mb-1">{issue.description}</p>
                      )}
                      {issue.fix && (
                        <p className="text-xs text-primary/80">Fix: {issue.fix}</p>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">No issues found.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
