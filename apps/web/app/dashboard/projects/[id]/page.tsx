"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { getScoreColor, AUDIT_STATUS_VARIANTS } from "@/lib/constants";
import Link from "next/link";
import { Play, Trash2, Globe, ArrowLeft, History, ArrowRight, Layers, Radar } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";

export default function ProjectPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;
  const [project, setProject] = useState<any>(null);
  const [audits, setAudits] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    async function fetchData() {
      try {
        const token = await getToken();
        if (!token) return;
        const [proj, auds] = await Promise.all([
          api.getProject(token, projectId),
          api.getProjectAudits(token, projectId),
        ]);
        setProject(proj);
        setAudits(auds);
      } catch (e) {
        console.error(e);
      } finally {
        setIsLoading(false);
      }
    }
    fetchData();
  }, [getToken, projectId]);

  async function handleDelete() {
    if (!confirm("Delete this project and all its audits? This cannot be undone.")) return;
    setIsDeleting(true);
    try {
      const token = await getToken();
      if (!token) return;
      await api.deleteProject(token, projectId);
      toast.success("Project deleted");
      router.push("/dashboard/projects");
    } catch (e: any) {
      toast.error(e.message || "Failed to delete project");
      setIsDeleting(false);
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-6 animate-fade-up">
        <div className="flex items-center justify-between">
          <div className="space-y-2">
            <Skeleton className="h-7 w-48 rounded-md" />
            <Skeleton className="h-4 w-32 rounded-md" />
          </div>
          <div className="flex gap-2">
            <Skeleton className="h-8 w-24 rounded-md" />
            <Skeleton className="h-8 w-8 rounded-md" />
          </div>
        </div>
        <div className="space-y-2">
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-14 w-full rounded-md" />
          ))}
        </div>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="flex flex-col items-center justify-center py-20 animate-fade-up">
        <p className="text-sm text-destructive">Project not found</p>
        <Link href="/dashboard/projects" className="mt-4">
          <Button size="sm" variant="outline" className="gap-2">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Projects
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Back link */}
      <Link
        href="/dashboard/projects"
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Projects
      </Link>

      {/* Project header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-muted">
            <Globe className="h-5 w-5 text-muted-foreground" />
          </div>
          <div>
            <h1 className="font-heading text-2xl font-semibold tracking-tight">{project.name}</h1>
            <span className="mt-0.5 inline-flex items-center rounded-full border border-border px-2 py-0.5 text-xs font-mono text-muted-foreground">
              {project.domain}
            </span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Link href={`/dashboard/projects/${projectId}/brand-tracking`}>
            <Button size="sm" variant="outline" className="gap-2">
              <Radar className="h-3.5 w-3.5" />
              Brand Tracking
            </Button>
          </Link>
          <Link href={`/dashboard/projects/${projectId}/site-audits`}>
            <Button size="sm" variant="outline" className="gap-2">
              <Layers className="h-3.5 w-3.5" />
              Site Audits
            </Button>
          </Link>
          <Link href={`/dashboard/projects/${projectId}/audits/new`}>
            <Button size="sm" className="gap-2">
              <Play className="h-3.5 w-3.5" />
              Run Audit
            </Button>
          </Link>
          <Button
            variant="outline"
            size="icon"
            className="h-8 w-8 text-muted-foreground hover:text-destructive hover:border-destructive/40"
            onClick={handleDelete}
            disabled={isDeleting}
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Audit history */}
      <Card className="bg-card border border-border rounded-lg">
        <CardHeader className="pb-3 pt-4 px-4">
          <div className="flex items-center gap-2">
            <CardTitle className="text-sm font-medium text-foreground flex items-center gap-2">
              Audit History
              {audits.length > 0 && (
                <span className="inline-flex items-center justify-center rounded-full bg-muted px-2 py-0.5 text-xs font-mono text-muted-foreground">
                  {audits.length}
                </span>
              )}
            </CardTitle>
          </div>
        </CardHeader>
        <CardContent className="px-4 pb-4">
          {audits.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12">
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-muted">
                <History className="h-5 w-5 text-muted-foreground" />
              </div>
              <p className="mb-1 text-sm font-medium">No audits yet</p>
              <p className="mb-4 text-xs text-muted-foreground">Run your first audit to track GEO performance</p>
              <Link href={`/dashboard/projects/${projectId}/audits/new`}>
                <Button size="sm" variant="outline" className="gap-2 text-xs">
                  <Play className="h-3 w-3" />
                  Run Audit
                </Button>
              </Link>
            </div>
          ) : (
            <div className="space-y-1">
              {audits.map((audit) => (
                <Link
                  key={audit.id}
                  href={`/dashboard/projects/${projectId}/audits/${audit.id}`}
                >
                  <div className="group flex items-center justify-between rounded-md border border-transparent px-3 py-2.5 transition-colors hover:border-border hover:bg-muted/40 cursor-pointer">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium leading-tight max-w-md">
                        {audit.url}
                      </p>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {new Date(audit.created_at).toLocaleString(undefined, {
                          month: "short",
                          day: "numeric",
                          year: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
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
                        className={cn(
                          "text-[10px] px-1.5 py-0 capitalize border",
                          AUDIT_STATUS_VARIANTS[audit.status] ?? ""
                        )}
                      >
                        {audit.status}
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
