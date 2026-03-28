"use client";

import { useEffect, useState } from "react";

interface ProgressEvent {
  step: string;
  status: string;
}

export function useAuditProgress(auditId: string | null) {
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [isComplete, setIsComplete] = useState(false);

  useEffect(() => {
    if (!auditId) return;

    const wsUrl = `${process.env.NEXT_PUBLIC_API_URL?.replace("http", "ws")}/ws/audits/${auditId}`;
    const ws = new WebSocket(wsUrl);

    ws.onmessage = (event) => {
      const data: ProgressEvent = JSON.parse(event.data);
      setEvents((prev) => [...prev, data]);

      if (data.step === "complete") {
        setIsComplete(true);
        ws.close();
      }
    };

    ws.onerror = () => {
      setIsComplete(true);
    };

    return () => ws.close();
  }, [auditId]);

  return { events, isComplete };
}
