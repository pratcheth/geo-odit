"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@clerk/nextjs";

interface ProgressEvent {
  step: string;
  status: string;
}

export function useAuditProgress(auditId: string | null) {
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [isComplete, setIsComplete] = useState(false);
  const { getToken } = useAuth();

  useEffect(() => {
    if (!auditId) return;

    let ws: WebSocket | null = null;

    async function connect() {
      const token = await getToken();
      if (!token) {
        setIsComplete(true);
        return;
      }

      const apiUrl =
        process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const wsUrl = `${apiUrl.replace("http", "ws")}/ws/audits/${auditId}?token=${token}`;
      ws = new WebSocket(wsUrl);

      ws.onmessage = (event) => {
        const data: ProgressEvent = JSON.parse(event.data);
        setEvents((prev) => [...prev, data]);

        if (data.step === "complete") {
          setIsComplete(true);
          ws?.close();
        }
      };

      ws.onerror = () => {
        setIsComplete(true);
      };
    }

    connect();

    return () => {
      ws?.close();
    };
  }, [auditId, getToken]);

  return { events, isComplete };
}
