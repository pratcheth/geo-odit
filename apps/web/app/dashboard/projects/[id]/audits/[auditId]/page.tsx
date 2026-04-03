"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { GeoScoreCard } from "@/components/dashboard/geo-score-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

const SEVERITY_ORDER: Record<string, number> = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3 };
const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "bg-red-100 text-red-800",
  HIGH: "bg-orange-100 text-orange-800",
  MEDIUM: "bg-yellow-100 text-yellow-800",
  LOW: "bg-gray-100 text-gray-700",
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

  if (isLoading) return <p className="text-gray-500">Loading...</p>;
  if (!audit) return <p className="text-red-500">Audit not found</p>;

  if (audit.status === "pending" || audit.status === "running") {
    return (
      <Card className="mx-auto max-w-lg">
        <CardContent className="py-12 text-center">
          <p className="text-gray-500">Audit is still {audit.status}...</p>
        </CardContent>
      </Card>
    );
  }

  if (audit.status === "failed") {
    return (
      <Card className="mx-auto max-w-lg">
        <CardContent className="py-12 text-center">
          <Badge className="bg-red-100 text-red-800 mb-4">Failed</Badge>
          <p className="text-red-600">{audit.error_message || "Audit failed"}</p>
        </CardContent>
      </Card>
    );
  }

  const results = audit.results || {};
  const issues: any[] = (results.issues || []).sort(
    (a: any, b: any) => (SEVERITY_ORDER[a.severity] ?? 4) - (SEVERITY_ORDER[b.severity] ?? 4)
  );
  const actionPlan: any[] = results.action_plan || [];
  const platformBreakdown: Record<string, number> = audit.platform_breakdown || results.platform_breakdown || {};

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold">Audit Results</h1>
          <p className="text-gray-500">{audit.url}</p>
        </div>
        {audit.business_type && (
          <Badge variant="outline" className="text-sm">{audit.business_type}</Badge>
        )}
      </div>

      {/* 6-dimension score grid */}
      <div className="grid gap-4 grid-cols-2 md:grid-cols-4 lg:grid-cols-7">
        <div className="col-span-2 md:col-span-1">
          <GeoScoreCard score={audit.geo_score || 0} label="GEO Score" />
        </div>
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

      {/* Platform breakdown */}
      {Object.keys(platformBreakdown).length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-base">Platform Scores</CardTitle></CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-5">
              {Object.entries(platformBreakdown).map(([key, score]) => (
                <div key={key} className="flex flex-col items-center gap-1 rounded-lg border p-3">
                  <span className="text-xs text-gray-500 text-center">{PLATFORM_LABELS[key] || key}</span>
                  <span className="text-2xl font-bold">{Math.round(score as number)}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      <Tabs defaultValue="action-plan">
        <TabsList>
          <TabsTrigger value="action-plan">Action Plan</TabsTrigger>
          <TabsTrigger value="issues">
            Issues {issues.length > 0 && <span className="ml-1 rounded-full bg-red-100 text-red-700 text-xs px-1.5">{issues.length}</span>}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="action-plan">
          <Card>
            <CardHeader><CardTitle>Action Plan</CardTitle></CardHeader>
            <CardContent>
              {actionPlan.length ? (
                <div className="space-y-3">
                  {actionPlan.map((item: any, i: number) => (
                    <div key={i} className="rounded-lg border p-4">
                      <div className="flex items-center gap-2 mb-2">
                        <Badge className={
                          item.priority === "high" ? "bg-red-100 text-red-800" :
                          item.priority === "medium" ? "bg-yellow-100 text-yellow-800" :
                          "bg-gray-100 text-gray-700"
                        }>
                          {item.priority}
                        </Badge>
                        <span className="font-medium text-sm">{item.title}</span>
                      </div>
                      <p className="text-xs text-gray-500 mb-2">{item.impact}</p>
                      {item.steps?.length > 0 && (
                        <ol className="list-decimal list-inside space-y-1">
                          {item.steps.map((step: string, j: number) => (
                            <li key={j} className="text-xs text-gray-700">{step}</li>
                          ))}
                        </ol>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-gray-500">No actions generated.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="issues">
          <Card>
            <CardHeader><CardTitle>Issues Found</CardTitle></CardHeader>
            <CardContent>
              {issues.length ? (
                <div className="space-y-3">
                  {issues.map((issue: any, i: number) => (
                    <div key={i} className="rounded-lg border p-4">
                      <div className="flex items-center gap-2 mb-1">
                        <Badge className={SEVERITY_COLORS[issue.severity] || "bg-gray-100 text-gray-700"}>
                          {issue.severity}
                        </Badge>
                        <Badge variant="outline" className="text-xs">{issue.category}</Badge>
                        <span className="font-medium text-sm">{issue.title}</span>
                      </div>
                      <p className="text-xs text-gray-600 mb-1">{issue.description}</p>
                      {issue.fix && (
                        <p className="text-xs text-blue-600">Fix: {issue.fix}</p>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-gray-500">No issues found.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
