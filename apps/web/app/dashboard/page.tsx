"use client";

import { RecentAudits } from "@/components/dashboard/recent-audits";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { Zap, ArrowRight } from "lucide-react";

export default function DashboardPage() {
  return (
    <div className="space-y-8 animate-fade-up">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="font-heading text-2xl font-semibold tracking-tight">Dashboard</h1>
          <p className="mt-1 text-sm text-muted-foreground">Monitor your AI search visibility</p>
        </div>
        <Link href="/dashboard/projects">
          <Button size="sm" className="gap-2">
            <Zap className="h-3.5 w-3.5" />
            Run Audit
          </Button>
        </Link>
      </div>

      {/* Recent audits */}
      <div className="animate-fade-up animate-fade-up-delay-1">
        <RecentAudits />
      </div>
    </div>
  );
}
