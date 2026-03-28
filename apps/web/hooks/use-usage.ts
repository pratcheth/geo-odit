"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";

interface Usage {
  plan: string;
  audits_used: number;
  audits_limit: number | null;
  can_run_audit: boolean;
}

export function useUsage() {
  const { getToken } = useAuth();
  const [usage, setUsage] = useState<Usage | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function fetchUsage() {
      try {
        const token = await getToken();
        if (token) {
          const data = await api.getUsage(token);
          setUsage(data);
        }
      } catch (e) {
        console.error("Failed to fetch usage:", e);
      } finally {
        setIsLoading(false);
      }
    }
    fetchUsage();
  }, [getToken]);

  return { usage, isLoading, refetch: () => setIsLoading(true) };
}
