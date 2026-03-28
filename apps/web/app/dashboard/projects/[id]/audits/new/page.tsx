"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams, useRouter } from "next/navigation";
import { useState, useCallback } from "react";
import { api } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuditProgress } from "@/components/audit/audit-progress";

export default function NewAuditPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;
  const [url, setUrl] = useState("");
  const [auditId, setAuditId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setIsSubmitting(true);

    try {
      const token = await getToken();
      if (!token) return;
      const audit = await api.createAudit(token, projectId, url);
      setAuditId(audit.id);
    } catch (err: any) {
      setError(err.message || "Failed to start audit");
      setIsSubmitting(false);
    }
  }

  const handleComplete = useCallback(() => {
    router.push(`/dashboard/projects/${projectId}/audits/${auditId}`);
  }, [router, projectId, auditId]);

  if (auditId) {
    return (
      <Card className="mx-auto max-w-lg">
        <AuditProgress auditId={auditId} onComplete={handleComplete} />
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-lg space-y-6">
      <h1 className="text-2xl font-bold">Run Audit</h1>
      <Card>
        <CardHeader>
          <CardTitle>Enter URL to audit</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="url">URL</Label>
              <Input
                id="url" type="url" value={url} onChange={(e) => setUrl(e.target.value)}
                placeholder="https://example.com/page" required
              />
            </div>
            {error && <p className="text-sm text-red-500">{error}</p>}
            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? "Starting..." : "Start Audit"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
