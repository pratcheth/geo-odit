"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { getScoreColor } from "@/lib/constants";

export function RecentAudits() {
  const { getToken } = useAuth();
  const [audits, setAudits] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function fetchAudits() {
      try {
        const token = await getToken();
        if (token) {
          const data = await api.getRecentAudits(token);
          setAudits(data);
        }
      } catch (e) {
        console.error("Failed to fetch audits:", e);
      } finally {
        setIsLoading(false);
      }
    }
    fetchAudits();
  }, [getToken]);

  const statusColors: Record<string, string> = {
    completed: "bg-green-100 text-green-800",
    running: "bg-blue-100 text-blue-800",
    pending: "bg-yellow-100 text-yellow-800",
    failed: "bg-red-100 text-red-800",
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent Audits</CardTitle>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <p className="text-sm text-gray-500">Loading...</p>
        ) : audits.length === 0 ? (
          <p className="text-sm text-gray-500">No audits yet. Run your first audit!</p>
        ) : (
          <div className="space-y-3">
            {audits.map((audit) => (
              <div key={audit.id} className="flex items-center justify-between rounded-lg border p-3">
                <div>
                  <p className="text-sm font-medium truncate max-w-xs">{audit.url}</p>
                  <p className="text-xs text-gray-500">
                    {new Date(audit.created_at).toLocaleDateString()}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {audit.geo_score != null && (
                    <span
                      className="text-sm font-bold"
                      style={{ color: getScoreColor(audit.geo_score).color }}
                    >
                      {Math.round(audit.geo_score)}
                    </span>
                  )}
                  <Badge className={statusColors[audit.status] || ""}>
                    {audit.status}
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
