"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api-client";
import type { SiteAuditDetail, AuditWithRole } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { GeoScoreCard } from "@/components/dashboard/geo-score-card";
import { GeoRadarChart } from "@/components/charts/geo-radar-chart";
import { getScoreColor, AUDIT_STATUS_VARIANTS } from "@/lib/constants";
import {
  ArrowLeft,
  ArrowRight,
  AlertTriangle,
  Layers,
  Users,
  Globe,
  Trophy,
} from "lucide-react";
import { cn } from "@/lib/utils";

const ROLE_LABELS: Record<string, string> = {
  primary: "You",
  competitor: "Competitor",
  page: "Page",
  single: "Single",
};

const ROLE_VARIANTS: Record<string, string> = {
  primary: "bg-primary/10 text-primary border-primary/30",
  competitor: "bg-orange-500/10 text-orange-400 border-orange-500/30",
  page: "bg-muted text-muted-foreground border-border",
  single: "bg-muted text-muted-foreground border-border",
};

export default function SiteAuditDetailPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const projectId = params.id as string;
  const siteAuditId = params.siteAuditId as string;

  const [data, setData] = useState<SiteAuditDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const token = await getToken();
        if (!token) return;
        const sa = await api.getSiteAudit(token, siteAuditId);
        if (!cancelled) setData(sa);
      } catch (e) {
        console.error(e);
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    load();

    // Poll while pending/running
    const interval = setInterval(async () => {
      try {
        const token = await getToken();
        if (!token) return;
        const sa = await api.getSiteAudit(token, siteAuditId);
        if (cancelled) return;
        setData(sa);
        if (sa.status === "completed" || sa.status === "failed") {
          clearInterval(interval);
        }
      } catch (e) {
        console.error(e);
      }
    }, 5000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [getToken, siteAuditId]);

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-48 w-full rounded-xl" />
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-24 rounded-xl" />
          ))}
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex items-center justify-center min-h-[40vh]">
        <Card className="w-full max-w-md">
          <CardContent className="py-12 text-center space-y-3">
            <div className="flex justify-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-destructive/10">
                <AlertTriangle className="h-6 w-6 text-destructive" />
              </div>
            </div>
            <p className="font-heading font-semibold">Site audit not found</p>
            <Link
              href={`/dashboard/projects/${projectId}/site-audits`}
              className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to site audits
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  const isMulti = data.audit_type === "multi_page";
  const isPending = data.status === "pending" || data.status === "running";
  const agg = data.aggregate_scores;
  const children = data.audits ?? [];

  // Partition children by role for competitor comparison layout
  const primary = children.find((c) => c.role === "primary");
  const competitors = children.filter((c) => c.role === "competitor");

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Back link */}
      <Link
        href={`/dashboard/projects/${projectId}/site-audits`}
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to site audits
      </Link>

      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 mb-1">
            {isMulti ? (
              <Layers className="h-4 w-4 text-muted-foreground" />
            ) : (
              <Users className="h-4 w-4 text-muted-foreground" />
            )}
            <span className="text-xs text-muted-foreground font-medium">
              {isMulti ? "Multi-page audit" : "Competitor comparison"}
            </span>
          </div>
          <h1 className="font-heading text-2xl font-semibold tracking-tight truncate">
            {data.name}
          </h1>
          <p className="mt-1 text-xs text-muted-foreground font-mono truncate">
            {data.seed_url}
          </p>
        </div>
        <Badge
          variant="outline"
          className={cn(
            "capitalize border shrink-0",
            AUDIT_STATUS_VARIANTS[data.status] ?? "",
          )}
        >
          {data.status}
        </Badge>
      </div>

      {/* Error state */}
      {data.status === "failed" && data.error_message && (
        <Card className="border-destructive/30 bg-destructive/5">
          <CardContent className="py-4 flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 shrink-0 text-destructive mt-0.5" />
            <div>
              <p className="font-semibold text-sm">Site audit failed</p>
              <p className="text-xs text-muted-foreground">{data.error_message}</p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Running state */}
      {isPending && (
        <Card>
          <CardContent className="py-8 text-center space-y-2">
            <p className="text-sm font-medium">Audit in progress…</p>
            <p className="text-xs text-muted-foreground">
              {children.length > 0
                ? `${children.filter((c) => c.status === "completed").length} of ${children.length} pages complete`
                : "Discovering pages…"}
            </p>
          </CardContent>
        </Card>
      )}

      {/* Aggregate scores (multi-page) */}
      {isMulti && agg && (
        <>
          {agg.geo_score != null && (
            <div className="flex justify-center py-2">
              <GeoScoreCard
                score={agg.geo_score}
                label="Average GEO Score"
                className="w-48"
              />
            </div>
          )}

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <GeoScoreCard score={agg.citability_score ?? 0} label="Citability" />
            <GeoScoreCard score={agg.brand_score ?? 0} label="Brand" />
            <GeoScoreCard score={agg.eeat_score ?? 0} label="E-E-A-T" />
            <GeoScoreCard score={agg.technical_score ?? 0} label="Technical" />
            <GeoScoreCard score={agg.schema_score ?? 0} label="Schema" />
            <GeoScoreCard score={agg.platform_score ?? 0} label="Platform" />
          </div>

          {agg.geo_score != null && (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Aggregate breakdown</CardTitle>
              </CardHeader>
              <CardContent>
                <GeoRadarChart
                  citability={agg.citability_score ?? 0}
                  brand={agg.brand_score ?? 0}
                  eeat={agg.eeat_score ?? 0}
                  technical={agg.technical_score ?? 0}
                  schema={agg.schema_score ?? 0}
                  platform={agg.platform_score ?? 0}
                />
              </CardContent>
            </Card>
          )}

          <p className="text-xs text-muted-foreground text-center">
            Averaged across {agg.successful_children} of {agg.total_children} pages
          </p>
        </>
      )}

      {/* Competitor comparison — side by side */}
      {!isMulti && (primary || competitors.length > 0) && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm flex items-center gap-2">
              <Trophy className="h-4 w-4" />
              Side-by-side comparison
            </CardTitle>
          </CardHeader>
          <CardContent>
            <CompetitorTable primary={primary} competitors={competitors} projectId={projectId} />
          </CardContent>
        </Card>
      )}

      {/* Child audits list */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm flex items-center gap-2">
            {isMulti ? "Pages" : "All audits"}
            {children.length > 0 && (
              <span className="inline-flex items-center justify-center rounded-full bg-muted px-2 py-0.5 text-xs font-mono text-muted-foreground">
                {children.length}
              </span>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="px-4 pb-4">
          {children.length === 0 ? (
            <p className="text-sm text-muted-foreground py-6 text-center">
              No child audits yet.
            </p>
          ) : (
            <div className="space-y-1">
              {children.map((child) => (
                <ChildAuditRow key={child.id} child={child} projectId={projectId} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function ChildAuditRow({
  child,
  projectId,
}: {
  child: AuditWithRole;
  projectId: string;
}) {
  const isFailed = child.status === "failed";
  return (
    <Link href={`/dashboard/projects/${projectId}/audits/${child.id}`}>
      <div className="group flex items-center justify-between rounded-md border border-transparent px-3 py-2.5 transition-colors hover:border-border hover:bg-muted/40 cursor-pointer">
        <div className="flex items-center gap-3 min-w-0 flex-1">
          <div
            className={cn(
              "flex h-8 w-8 shrink-0 items-center justify-center rounded-md",
              isFailed ? "bg-destructive/10" : "bg-muted",
            )}
          >
            {isFailed ? (
              <AlertTriangle className="h-4 w-4 text-destructive" />
            ) : (
              <Globe className="h-4 w-4 text-muted-foreground" />
            )}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium leading-tight font-mono">
              {child.url}
            </p>
            <div className="mt-0.5 flex items-center gap-2">
              <Badge
                variant="outline"
                className={cn(
                  "text-[10px] px-1.5 py-0 capitalize border",
                  ROLE_VARIANTS[child.role] ?? "",
                )}
              >
                {ROLE_LABELS[child.role] ?? child.role}
              </Badge>
              {isFailed && child.error_message && (
                <span className="text-[10px] text-destructive truncate max-w-xs">
                  {child.error_message}
                </span>
              )}
            </div>
          </div>
        </div>
        <div className="ml-3 flex items-center gap-2 shrink-0">
          {child.geo_score != null && (
            <span
              className="font-mono text-sm font-bold tabular-nums"
              style={{ color: getScoreColor(child.geo_score).color }}
            >
              {Math.round(child.geo_score)}
            </span>
          )}
          <Badge
            variant="outline"
            className={cn(
              "text-[10px] px-1.5 py-0 capitalize border",
              AUDIT_STATUS_VARIANTS[child.status] ?? "",
            )}
          >
            {child.status}
          </Badge>
          <ArrowRight className="h-3.5 w-3.5 text-muted-foreground/30 transition-all group-hover:text-primary group-hover:translate-x-0.5" />
        </div>
      </div>
    </Link>
  );
}

function CompetitorTable({
  primary,
  competitors,
  projectId,
}: {
  primary: AuditWithRole | undefined;
  competitors: AuditWithRole[];
  projectId: string;
}) {
  const all = primary ? [primary, ...competitors] : competitors;
  if (all.length === 0) return null;

  const dimensions: Array<{ key: keyof AuditWithRole; label: string }> = [
    { key: "geo_score", label: "GEO" },
    { key: "citability_score", label: "Citability" },
    { key: "brand_score", label: "Brand" },
    { key: "eeat_score", label: "E-E-A-T" },
    { key: "technical_score", label: "Technical" },
    { key: "schema_score", label: "Schema" },
    { key: "platform_score", label: "Platform" },
  ];

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border">
            <th className="text-left py-2 pr-3 text-xs font-medium text-muted-foreground">
              Dimension
            </th>
            {all.map((a) => (
              <th
                key={a.id}
                className="text-right py-2 px-3 text-xs font-medium text-muted-foreground min-w-[120px]"
              >
                <Link
                  href={`/dashboard/projects/${projectId}/audits/${a.id}`}
                  className="hover:text-foreground transition-colors"
                >
                  <div className="flex flex-col items-end gap-0.5">
                    <Badge
                      variant="outline"
                      className={cn(
                        "text-[10px] px-1.5 py-0 capitalize border",
                        ROLE_VARIANTS[a.role] ?? "",
                      )}
                    >
                      {ROLE_LABELS[a.role] ?? a.role}
                    </Badge>
                    <span className="font-mono text-[11px] truncate max-w-[140px]">
                      {new URL(a.url).hostname}
                    </span>
                  </div>
                </Link>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {dimensions.map((dim) => {
            // find the max among successful children for this dim
            const values = all
              .map((a) => (a.status === "completed" ? (a[dim.key] as number | null) : null))
              .filter((v): v is number => v != null);
            const max = values.length > 0 ? Math.max(...values) : null;
            return (
              <tr key={dim.key as string} className="border-b border-border/50">
                <td className="py-2 pr-3 font-medium">{dim.label}</td>
                {all.map((a) => {
                  const v = a[dim.key] as number | null;
                  const isWinner = max != null && v === max && values.length > 1;
                  return (
                    <td
                      key={a.id}
                      className="text-right py-2 px-3 font-mono tabular-nums"
                    >
                      {a.status === "failed" ? (
                        <span className="text-destructive text-xs">failed</span>
                      ) : v != null ? (
                        <span
                          className={cn("font-semibold", isWinner && "underline")}
                          style={{ color: getScoreColor(v).color }}
                        >
                          {Math.round(v)}
                        </span>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
