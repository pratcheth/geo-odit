"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, ApiError } from "@/lib/api-client";
import type { Usage } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ArrowLeft, Globe, Loader2, Layers, Users, Plus, X } from "lucide-react";
import { toast } from "sonner";

type Mode = "multi_page" | "competitor_comparison";

export default function NewSiteAuditPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;

  const [mode, setMode] = useState<Mode>("multi_page");
  const [usage, setUsage] = useState<Usage | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // shared fields
  const [name, setName] = useState("");

  // multi-page fields
  const [seedUrl, setSeedUrl] = useState("");
  const [maxPages, setMaxPages] = useState(5);

  // competitor fields
  const [primaryUrl, setPrimaryUrl] = useState("");
  const [competitors, setCompetitors] = useState<string[]>([""]);

  useEffect(() => {
    async function loadUsage() {
      try {
        const token = await getToken();
        if (!token) return;
        const u = await api.getUsage(token);
        setUsage(u);
        // Auto-clamp maxPages to plan ceiling
        if (u.site_audit_max_pages > 0) {
          setMaxPages(Math.min(5, u.site_audit_max_pages));
        }
      } catch (e) {
        console.error(e);
      }
    }
    loadUsage();
  }, [getToken]);

  async function handleSubmitMultiPage(e: React.FormEvent) {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      const token = await getToken();
      if (!token) return;
      const sa = await api.createMultiPageAudit(token, projectId, {
        name,
        seed_url: seedUrl,
        max_pages: maxPages,
      });
      router.push(`/dashboard/projects/${projectId}/site-audits/${sa.id}`);
    } catch (err: unknown) {
      handleError(err);
      setIsSubmitting(false);
    }
  }

  async function handleSubmitCompetitor(e: React.FormEvent) {
    e.preventDefault();
    const filtered = competitors.map((c) => c.trim()).filter(Boolean);
    if (filtered.length === 0) {
      toast.error("Add at least one competitor URL");
      return;
    }
    setIsSubmitting(true);
    try {
      const token = await getToken();
      if (!token) return;
      const sa = await api.createCompetitorComparison(token, projectId, {
        name,
        primary_url: primaryUrl,
        competitor_urls: filtered,
      });
      router.push(`/dashboard/projects/${projectId}/site-audits/${sa.id}`);
    } catch (err: unknown) {
      handleError(err);
      setIsSubmitting(false);
    }
  }

  function handleError(err: unknown) {
    if (err instanceof ApiError && err.status === 403) {
      toast.error(err.message, {
        action: {
          label: "Upgrade",
          onClick: () => router.push("/dashboard/settings/billing"),
        },
        duration: 10000,
      });
    } else {
      const message = err instanceof Error ? err.message : "Request failed";
      toast.error(message);
    }
  }

  const maxCompetitors = usage?.site_audit_max_competitors ?? 0;
  const maxPagesAllowed = usage?.site_audit_max_pages ?? 0;
  const planAllowsSiteAudit = (usage?.site_audits_limit ?? 0) > 0;

  if (usage && !planAllowsSiteAudit) {
    return (
      <div className="mx-auto max-w-lg space-y-4 animate-fade-up">
        <Link
          href={`/dashboard/projects/${projectId}/site-audits`}
          className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back
        </Link>
        <Card>
          <CardHeader>
            <CardTitle className="font-heading text-base">Upgrade required</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-sm text-muted-foreground">
              Multi-page audits and competitor comparisons are available on Pro (2/month,
              up to 20 pages) and Agency (4/month, up to 50 pages).
            </p>
            <p className="text-sm text-muted-foreground">
              Your current plan: <span className="font-mono">{usage?.plan}</span>
            </p>
            <Link href="/dashboard/settings/billing">
              <Button size="sm" className="mt-2">See plans</Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-xl space-y-4 animate-fade-up">
      <Link
        href={`/dashboard/projects/${projectId}/site-audits`}
        className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back
      </Link>

      {/* Mode switcher */}
      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={() => setMode("multi_page")}
          className={`rounded-md border px-3 py-3 text-left transition-colors ${
            mode === "multi_page"
              ? "border-primary bg-primary/5"
              : "border-border hover:bg-muted/40"
          }`}
        >
          <div className="flex items-center gap-2 mb-1">
            <Layers className="h-4 w-4" />
            <span className="text-sm font-medium">Multi-page</span>
          </div>
          <p className="text-xs text-muted-foreground">
            Audit multiple pages on the same site. Uses sitemap.xml to discover URLs.
          </p>
        </button>
        <button
          type="button"
          onClick={() => setMode("competitor_comparison")}
          className={`rounded-md border px-3 py-3 text-left transition-colors ${
            mode === "competitor_comparison"
              ? "border-primary bg-primary/5"
              : "border-border hover:bg-muted/40"
          }`}
        >
          <div className="flex items-center gap-2 mb-1">
            <Users className="h-4 w-4" />
            <span className="text-sm font-medium">Competitor</span>
          </div>
          <p className="text-xs text-muted-foreground">
            Compare your site side-by-side with up to {maxCompetitors || "N"} competitors.
          </p>
        </button>
      </div>

      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="font-heading text-base">
            {mode === "multi_page" ? "New multi-page audit" : "New competitor comparison"}
          </CardTitle>
          {usage && (
            <p className="text-xs text-muted-foreground">
              Plan: <span className="font-mono">{usage.plan}</span> ·{" "}
              Used {usage.site_audits_used}/{usage.site_audits_limit} site audits this month
            </p>
          )}
        </CardHeader>
        <CardContent>
          {mode === "multi_page" ? (
            <form onSubmit={handleSubmitMultiPage} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="name">Name</Label>
                <Input
                  id="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Q2 site audit"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="seed">Starting URL</Label>
                <div className="relative">
                  <Globe className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    id="seed"
                    type="url"
                    value={seedUrl}
                    onChange={(e) => setSeedUrl(e.target.value)}
                    placeholder="https://example.com"
                    className="pl-9 font-mono text-sm"
                    required
                  />
                </div>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="pages">Number of pages ({maxPages})</Label>
                <input
                  id="pages"
                  type="range"
                  min={1}
                  max={maxPagesAllowed || 20}
                  value={maxPages}
                  onChange={(e) => setMaxPages(Number(e.target.value))}
                  className="w-full"
                />
                <p className="text-xs text-muted-foreground">
                  Up to {maxPagesAllowed} pages on your plan. More pages = longer audit and higher cost.
                </p>
              </div>
              <Button type="submit" className="w-full gap-2" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" /> Starting…
                  </>
                ) : (
                  <>
                    <Layers className="h-4 w-4" /> Start multi-page audit
                  </>
                )}
              </Button>
            </form>
          ) : (
            <form onSubmit={handleSubmitCompetitor} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="name">Name</Label>
                <Input
                  id="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Me vs. top 3"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="primary">Your URL</Label>
                <div className="relative">
                  <Globe className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    id="primary"
                    type="url"
                    value={primaryUrl}
                    onChange={(e) => setPrimaryUrl(e.target.value)}
                    placeholder="https://yoursite.com"
                    className="pl-9 font-mono text-sm"
                    required
                  />
                </div>
              </div>
              <div className="space-y-1.5">
                <Label>Competitors (up to {maxCompetitors})</Label>
                {competitors.map((c, i) => (
                  <div key={i} className="flex gap-2">
                    <div className="relative flex-1">
                      <Globe className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                      <Input
                        type="url"
                        value={c}
                        onChange={(e) => {
                          const next = [...competitors];
                          next[i] = e.target.value;
                          setCompetitors(next);
                        }}
                        placeholder={`https://competitor-${i + 1}.com`}
                        className="pl-9 font-mono text-sm"
                      />
                    </div>
                    {competitors.length > 1 && (
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        className="h-9 w-9"
                        onClick={() =>
                          setCompetitors(competitors.filter((_, idx) => idx !== i))
                        }
                      >
                        <X className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </div>
                ))}
                {competitors.length < maxCompetitors && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="gap-2"
                    onClick={() => setCompetitors([...competitors, ""])}
                  >
                    <Plus className="h-3.5 w-3.5" /> Add competitor
                  </Button>
                )}
              </div>
              <Button type="submit" className="w-full gap-2" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" /> Starting…
                  </>
                ) : (
                  <>
                    <Users className="h-4 w-4" /> Start comparison
                  </>
                )}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
