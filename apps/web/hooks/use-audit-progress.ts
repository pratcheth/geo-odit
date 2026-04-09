"use client";

import { useEffect, useRef, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { api } from "@/lib/api-client";

interface ProgressEvent {
  step: string;
  status: string;
}

export function useAuditProgress(auditId: string | null, projectId?: string) {
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [isComplete, setIsComplete] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { getToken } = useAuth();
  const completedRef = useRef(false);

  const finish = (failed: string | null = null) => {
    if (completedRef.current) return;
    completedRef.current = true;
    if (failed) setError(failed);
    setIsComplete(true);
  };

  useEffect(() => {
    if (!auditId) return;

    let ws: WebSocket | null = null;
    let pollTimer: ReturnType<typeof setInterval> | null = null;
    let cancelled = false;

    async function connect() {
      const token = await getToken();
      if (!token || cancelled) {
        finish("Authentication failed");
        return;
      }

      // --- WebSocket: live progress events ---
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const wsUrl = `${apiUrl.replace("http", "ws")}/ws/audits/${auditId}?token=${token}`;
      try {
        ws = new WebSocket(wsUrl);
        ws.onmessage = (event) => {
          const data: ProgressEvent = JSON.parse(event.data);
          setEvents((prev) => [...prev, data]);
          if (data.step === "complete") {
            finish(data.status === "failed" ? "Audit failed" : null);
            ws?.close();
          }
        };
        ws.onerror = () => {
          // Don't finish here — let polling take over
        };
      } catch {
        // Fall through to polling
      }

      // --- Polling fallback: ensures we still detect completion if WS fails
      // or if events were published before the WS connected. ---
      pollTimer = setInterval(async () => {
        if (cancelled || completedRef.current || !projectId) return;
        try {
          const audit = await api.getAudit(token, projectId, auditId!);
          if (audit.status === "completed") {
            finish(null);
          } else if (audit.status === "failed") {
            finish(audit.error_message || "Audit failed");
          }
        } catch {
          // Ignore transient errors during polling
        }
      }, 2000);
    }

    connect();

    return () => {
      cancelled = true;
      ws?.close();
      if (pollTimer) clearInterval(pollTimer);
    };
  }, [auditId, projectId, getToken]);

  return { events, isComplete, error };
}
