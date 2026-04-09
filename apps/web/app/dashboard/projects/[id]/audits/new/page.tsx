"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams, useRouter } from "next/navigation";
import { useState, useCallback } from "react";
import { api, ApiError } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { AuditProgress } from "@/components/audit/audit-progress";
import Link from "next/link";
import { ArrowLeft, Globe, Loader2, Zap } from "lucide-react";
import { toast } from "sonner";

export default function NewAuditPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;
  const [url, setUrl] = useState("");
  const [auditId, setAuditId] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      const token = await getToken();
      if (!token) return;
      const audit = await api.createAudit(token, projectId, url);
      setAuditId(audit.id);
    } catch (err: any) {
      if (err instanceof ApiError && err.status === 403) {
        toast.error(err.message, {
          action: {
            label: "Upgrade",
            onClick: () => router.push("/dashboard/settings/billing"),
          },
          duration: 10000,
        });
      } else {
        toast.error(err.message || "Failed to start audit");
      }
      setIsSubmitting(false);
    }
  }

  const handleComplete = useCallback(() => {
    router.push(`/dashboard/projects/${projectId}/audits/${auditId}`);
  }, [router, projectId, auditId]);

  if (auditId) {
    return (
      <div className="mx-auto max-w-lg">
        <Card>
          <AuditProgress auditId={auditId} projectId={projectId} onComplete={handleComplete} />
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-lg space-y-4 animate-fade-up">
      <Link
        href={`/dashboard/projects/${projectId}`}
        className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to project
      </Link>

      <Card>
        <CardHeader className="pb-4">
          <div className="flex items-center gap-3 mb-1">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/10">
              <Zap className="h-4 w-4 text-primary" />
            </div>
            <CardTitle className="font-heading text-base">Run GEO Audit</CardTitle>
          </div>
          <p className="text-xs text-muted-foreground">
            5 AI agents will analyze your page across all GEO dimensions. Takes ~60 seconds.
          </p>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="relative">
              <Globe className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://example.com/page"
                className="pl-9 font-mono text-sm"
                required
              />
            </div>
            <Button type="submit" className="w-full gap-2" disabled={isSubmitting}>
              {isSubmitting ? (
                <><Loader2 className="h-4 w-4 animate-spin" /> Starting audit...</>
              ) : (
                <><Zap className="h-4 w-4" /> Start audit</>
              )}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
