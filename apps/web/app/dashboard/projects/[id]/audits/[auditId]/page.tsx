"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { GeoScoreCard } from "@/components/dashboard/geo-score-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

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

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Audit Results</h1>
        <p className="text-gray-500">{audit.url}</p>
      </div>

      <div className="grid gap-4 md:grid-cols-5">
        <GeoScoreCard score={audit.geo_score || 0} label="GEO Score" />
        <GeoScoreCard score={audit.citability_score || 0} label="Citability" />
        <GeoScoreCard score={audit.crawler_score || 0} label="Crawlers" />
        <GeoScoreCard score={audit.brand_score || 0} label="Brand" />
        <GeoScoreCard score={audit.content_quality_score || 0} label="Content" />
      </div>

      <Tabs defaultValue="action-plan">
        <TabsList>
          <TabsTrigger value="action-plan">Action Plan</TabsTrigger>
          <TabsTrigger value="citability">Citability</TabsTrigger>
          <TabsTrigger value="crawlers">Crawlers</TabsTrigger>
          <TabsTrigger value="content">Content Quality</TabsTrigger>
        </TabsList>

        <TabsContent value="action-plan">
          <Card>
            <CardHeader><CardTitle>Action Plan</CardTitle></CardHeader>
            <CardContent>
              {results.action_plan?.length ? (
                <div className="space-y-3">
                  {results.action_plan.map((item: any, i: number) => (
                    <div key={i} className="rounded-lg border p-3">
                      <div className="flex items-center gap-2 mb-1">
                        <Badge className={item.priority === "high" ? "bg-red-100 text-red-800" : "bg-yellow-100 text-yellow-800"}>
                          {item.priority}
                        </Badge>
                        <Badge variant="outline">{item.category}</Badge>
                      </div>
                      <p className="text-sm">{item.action}</p>
                      <p className="text-xs text-gray-500 mt-1">{item.impact}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-gray-500">No actions needed.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="citability">
          <Card>
            <CardHeader><CardTitle>Citability Analysis</CardTitle></CardHeader>
            <CardContent>
              <p className="text-sm text-gray-600 mb-3">
                Total passages: {results.citability?.total_passages || 0} |
                Optimal: {results.citability?.optimal_passages || 0}
              </p>
              {results.citability?.passages?.slice(0, 10).map((p: any, i: number) => (
                <div key={i} className="border-b py-2">
                  <div className="flex justify-between text-sm">
                    <span>{p.word_count} words ({p.tag})</span>
                    <span style={{ color: p.in_optimal_range ? "#22c55e" : "#f97316" }}>
                      {p.citability_score}
                    </span>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="crawlers">
          <Card>
            <CardHeader><CardTitle>AI Crawler Access</CardTitle></CardHeader>
            <CardContent>
              <div className="grid gap-2 md:grid-cols-2">
                {results.crawlers?.crawlers && Object.entries(results.crawlers.crawlers).map(([name, data]: [string, any]) => (
                  <div key={name} className="flex items-center justify-between rounded border p-2">
                    <span className="text-sm">{data.label}</span>
                    <Badge className={data.allowed ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800"}>
                      {data.allowed ? "Allowed" : "Blocked"}
                    </Badge>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="content">
          <Card>
            <CardHeader><CardTitle>Content Quality</CardTitle></CardHeader>
            <CardContent>
              {results.content_quality?.score_breakdown && (
                <div className="space-y-2">
                  {Object.entries(results.content_quality.score_breakdown).map(([key, score]: [string, any]) => (
                    <div key={key} className="flex items-center justify-between">
                      <span className="text-sm capitalize">{key.replace(/_/g, " ")}</span>
                      <span className="text-sm font-medium">{score}</span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
