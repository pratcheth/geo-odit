"use client";

import { useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { api } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Download, RefreshCw } from "lucide-react";

interface PdfDownloadButtonProps {
  projectId: string;
  auditId: string;
  hasPdf: boolean;
}

export function PdfDownloadButton({
  projectId,
  auditId,
  hasPdf,
}: PdfDownloadButtonProps) {
  const { getToken } = useAuth();
  const [isDownloading, setIsDownloading] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [pdfAvailable, setPdfAvailable] = useState(hasPdf);

  async function handleDownload() {
    setIsDownloading(true);
    try {
      const token = await getToken();
      if (!token) return;
      const blob = await api.downloadReport(token, projectId, auditId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `geo-audit-${auditId}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      console.error("Download failed:", e);
    } finally {
      setIsDownloading(false);
    }
  }

  async function handleRegenerate() {
    setIsRegenerating(true);
    try {
      const token = await getToken();
      if (!token) return;
      await api.regenerateReport(token, projectId, auditId);
      setPdfAvailable(true);
    } catch (e) {
      console.error("Regenerate failed:", e);
    } finally {
      setIsRegenerating(false);
    }
  }

  return (
    <div className="flex items-center gap-2">
      <Button
        variant="outline"
        size="sm"
        onClick={handleDownload}
        disabled={!pdfAvailable || isDownloading}
      >
        <Download className="h-4 w-4 mr-1.5" />
        {isDownloading ? "Downloading..." : "Download PDF"}
      </Button>
      <Button
        variant="ghost"
        size="sm"
        onClick={handleRegenerate}
        disabled={isRegenerating}
      >
        <RefreshCw className={`h-4 w-4 mr-1.5 ${isRegenerating ? "animate-spin" : ""}`} />
        {isRegenerating ? "Generating..." : "Regenerate"}
      </Button>
    </div>
  );
}
