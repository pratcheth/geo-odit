"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { getScoreColor } from "@/lib/constants";
import Link from "next/link";
import { Play, Trash2 } from "lucide-react";

export default function ProjectPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;
  const [project, setProject] = useState<any>(null);
  const [audits, setAudits] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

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
    if (!confirm("Delete this project and all its audits?")) return;
    const token = await getToken();
    if (!token) return;
    await api.deleteProject(token, projectId);
    router.push("/dashboard/projects");
  }

  if (isLoading) return <p className="text-gray-500">Loading...</p>;
  if (!project) return <p className="text-red-500">Project not found</p>;

  const statusColors: Record<string, string> = {
    completed: "bg-green-100 text-green-800",
    running: "bg-blue-100 text-blue-800",
    pending: "bg-yellow-100 text-yellow-800",
    failed: "bg-red-100 text-red-800",
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{project.name}</h1>
          <p className="text-gray-500">{project.domain}</p>
        </div>
        <div className="flex gap-2">
          <Link href={`/dashboard/projects/${projectId}/audits/new`}>
            <Button><Play className="mr-2 h-4 w-4" /> Run Audit</Button>
          </Link>
          <Button variant="outline" size="icon" onClick={handleDelete}>
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Audit History</CardTitle>
        </CardHeader>
        <CardContent>
          {audits.length === 0 ? (
            <p className="text-sm text-gray-500">No audits yet. Run your first audit!</p>
          ) : (
            <div className="space-y-3">
              {audits.map((audit) => (
                <Link key={audit.id} href={`/dashboard/projects/${projectId}/audits/${audit.id}`}>
                  <div className="flex items-center justify-between rounded-lg border p-3 hover:bg-gray-50 cursor-pointer">
                    <div>
                      <p className="text-sm font-medium truncate max-w-md">{audit.url}</p>
                      <p className="text-xs text-gray-500">
                        {new Date(audit.created_at).toLocaleString()}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {audit.geo_score != null && (
                        <span className="text-sm font-bold" style={{ color: getScoreColor(audit.geo_score).color }}>
                          {Math.round(audit.geo_score)}
                        </span>
                      )}
                      <Badge className={statusColors[audit.status] || ""}>{audit.status}</Badge>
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
