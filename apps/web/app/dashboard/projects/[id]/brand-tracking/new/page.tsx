"use client";

import { useAuth } from "@clerk/nextjs";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, ApiError } from "@/lib/api-client";
import type { Usage, TrackingFrequency, TrackingPlatform } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ArrowLeft, Loader2, Plus, X, Radar, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";

const PLATFORM_OPTIONS: { value: TrackingPlatform; label: string; blurb: string }[] = [
  { value: "claude", label: "Claude", blurb: "Anthropic with web search" },
  { value: "openai", label: "ChatGPT", blurb: "GPT-4o mini with web search" },
  { value: "gemini", label: "Gemini", blurb: "Google Search grounding" },
];

export default function NewBrandTrackerPage() {
  const { getToken } = useAuth();
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;

  const [usage, setUsage] = useState<Usage | null>(null);
  const [usageLoading, setUsageLoading] = useState(true);
  const [usageError, setUsageError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSuggesting, setIsSuggesting] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [suggestLang, setSuggestLang] = useState<"bg" | "en">("bg");

  const [brandName, setBrandName] = useState("");
  const [competitors, setCompetitors] = useState<string[]>([""]);
  const [prompts, setPrompts] = useState<string[]>([""]);
  const [platforms, setPlatforms] = useState<TrackingPlatform[]>(["claude"]);
  const [frequency, setFrequency] = useState<TrackingFrequency>("weekly");

  useEffect(() => {
    async function load() {
      try {
        setUsageLoading(true);
        setUsageError(null);
        const token = await getToken();
        if (!token) {
          setUsageError("Not authenticated");
          return;
        }
        const u = await api.getUsage(token);
        setUsage(u);
        // Default frequency to the first allowed
        if (u.tracker_allowed_frequencies.length > 0) {
          setFrequency(u.tracker_allowed_frequencies[0] as TrackingFrequency);
        }
      } catch (e) {
        console.error("Failed to load usage:", e);
        setUsageError(e instanceof Error ? e.message : "Failed to load usage");
      } finally {
        setUsageLoading(false);
      }
    }
    load();
  }, [getToken]);

  function togglePlatform(p: TrackingPlatform) {
    setPlatforms((prev) =>
      prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p],
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const cleanedPrompts = prompts.map((p) => p.trim()).filter(Boolean);
    const cleanedCompetitors = competitors.map((c) => c.trim()).filter(Boolean);

    if (cleanedPrompts.length === 0) {
      toast.error("Add at least one prompt");
      return;
    }
    if (platforms.length === 0) {
      toast.error("Select at least one platform");
      return;
    }

    setIsSubmitting(true);
    try {
      const token = await getToken();
      if (!token) return;
      const tracker = await api.createBrandTracker(token, projectId, {
        brand_name: brandName,
        competitors: cleanedCompetitors,
        prompts: cleanedPrompts,
        platforms,
        frequency,
        enabled: true,
      });
      toast.success("Tracker created");
      router.push(`/dashboard/projects/${projectId}/brand-tracking/${tracker.id}`);
    } catch (err: unknown) {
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
      setIsSubmitting(false);
    }
  }

  const maxPrompts = usage?.tracker_max_prompts ?? 0;
  const maxPlatforms = usage?.tracker_max_platforms ?? 0;
  const allowedFreqs = usage?.tracker_allowed_frequencies ?? [];
  const planAllowsTracking = (usage?.trackers_limit ?? 0) > 0;

  if (usageLoading) {
    return (
      <div className="mx-auto max-w-lg flex items-center justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (usageError) {
    return (
      <div className="mx-auto max-w-lg space-y-4 animate-fade-up">
        <Link
          href={`/dashboard/projects/${projectId}/brand-tracking`}
          className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back
        </Link>
        <Card>
          <CardHeader>
            <CardTitle className="font-heading text-base">Unable to load</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-sm text-muted-foreground">{usageError}</p>
            <Button size="sm" onClick={() => window.location.reload()}>
              Retry
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (usage && !planAllowsTracking) {
    return (
      <div className="mx-auto max-w-lg space-y-4 animate-fade-up">
        <Link
          href={`/dashboard/projects/${projectId}/brand-tracking`}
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
              Brand tracking is available on Starter (5 prompts, weekly), Pro (15 prompts,
              daily) and Agency (30 prompts, daily).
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
        href={`/dashboard/projects/${projectId}/brand-tracking`}
        className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back
      </Link>

      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="font-heading text-base">New brand tracker</CardTitle>
          {usage && (
            <p className="text-xs text-muted-foreground">
              Plan: <span className="font-mono">{usage.plan}</span> · Used{" "}
              {usage.trackers_used}/{usage.trackers_limit} trackers · up to {maxPrompts} prompts
            </p>
          )}
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-5">
            {/* Brand name */}
            <div className="space-y-1.5">
              <Label htmlFor="brand">Brand name</Label>
              <Input
                id="brand"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                placeholder="Econt"
                required
                maxLength={255}
              />
              <p className="text-xs text-muted-foreground">
                Exact spelling the AI should look for. Matching is case-insensitive.
              </p>
            </div>

            {/* Competitors */}
            <div className="space-y-1.5">
              <Label>Competitors (optional)</Label>
              {competitors.map((c, i) => (
                <div key={i} className="flex gap-2">
                  <Input
                    value={c}
                    onChange={(e) => {
                      const next = [...competitors];
                      next[i] = e.target.value;
                      setCompetitors(next);
                    }}
                    placeholder={`Competitor ${i + 1}`}
                    maxLength={255}
                  />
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
              {competitors.length < 10 && (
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

            {/* Prompts */}
            <div className="space-y-1.5">
              <Label>Prompts (up to {maxPrompts})</Label>
              {prompts.map((p, i) => (
                <div key={i} className="flex gap-2">
                  <Input
                    value={p}
                    onChange={(e) => {
                      const next = [...prompts];
                      next[i] = e.target.value;
                      setPrompts(next);
                    }}
                    placeholder="What are the best courier services in Bulgaria?"
                    maxLength={500}
                    required={i === 0}
                  />
                  {prompts.length > 1 && (
                    <Button
                      type="button"
                      variant="outline"
                      size="icon"
                      className="h-9 w-9"
                      onClick={() =>
                        setPrompts(prompts.filter((_, idx) => idx !== i))
                      }
                    >
                      <X className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>
              ))}
              {prompts.length < maxPrompts && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="gap-2"
                  onClick={() => setPrompts([...prompts, ""])}
                >
                  <Plus className="h-3.5 w-3.5" /> Add prompt
                </Button>
              )}
              <p className="text-xs text-muted-foreground">
                Each prompt gets run on every selected platform. Good prompts sound like real
                user questions: &ldquo;best CRM for small teams&rdquo;, not &ldquo;Econt reviews&rdquo;.
              </p>

              {/* Prompt suggestion UI */}
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="gap-2"
                  disabled={brandName.length < 2 || isSuggesting}
                  onClick={async () => {
                    setIsSuggesting(true);
                    setSuggestions([]);
                    try {
                      const token = await getToken();
                      if (!token) return;
                      const result = await api.suggestPrompts(
                        token,
                        brandName,
                        prompts.filter(Boolean),
                        suggestLang,
                      );
                      setSuggestions(result);
                    } catch {
                      toast.error("Failed to generate suggestions");
                    } finally {
                      setIsSuggesting(false);
                    }
                  }}
                >
                  {isSuggesting ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5" />
                  )}
                  {suggestLang === "bg" ? "Предложи промптове" : "Suggest prompts"}
                </Button>
                <button
                  type="button"
                  onClick={() => setSuggestLang(suggestLang === "bg" ? "en" : "bg")}
                  className="text-[11px] text-muted-foreground hover:text-foreground transition-colors"
                >
                  {suggestLang === "bg" ? "In English" : "На български"}
                </button>
              </div>

              {suggestions.length > 0 && (
                <div className="space-y-1 rounded-md border border-primary/20 bg-primary/[0.02] p-2">
                  <p className="text-[11px] font-medium text-muted-foreground uppercase tracking-wide mb-1">
                    {suggestLang === "bg" ? "Предложения" : "Suggestions"}
                  </p>
                  {suggestions.map((s, i) => (
                    <div key={i} className="flex items-center justify-between gap-2">
                      <span className="text-xs text-foreground/80 truncate">{s}</span>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="h-6 px-2 text-[10px] shrink-0"
                        disabled={prompts.length >= maxPrompts}
                        onClick={() => {
                          if (prompts.length < maxPrompts) {
                            const hasEmpty = prompts.some((p) => !p.trim());
                            if (hasEmpty) {
                              const idx = prompts.findIndex((p) => !p.trim());
                              const next = [...prompts];
                              next[idx] = s;
                              setPrompts(next);
                            } else {
                              setPrompts([...prompts, s]);
                            }
                            setSuggestions(suggestions.filter((_, idx) => idx !== i));
                          }
                        }}
                      >
                        {suggestLang === "bg" ? "Добави" : "Add"}
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Platforms */}
            <div className="space-y-1.5">
              <Label>AI platforms (up to {maxPlatforms})</Label>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                {PLATFORM_OPTIONS.map((opt) => {
                  const selected = platforms.includes(opt.value);
                  const disabled =
                    !selected && platforms.length >= maxPlatforms;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      disabled={disabled}
                      onClick={() => togglePlatform(opt.value)}
                      className={cn(
                        "rounded-md border px-3 py-2 text-left transition-colors",
                        selected
                          ? "border-primary bg-primary/5"
                          : "border-border hover:bg-muted/40",
                        disabled && "opacity-50 cursor-not-allowed",
                      )}
                    >
                      <div className="text-sm font-medium">{opt.label}</div>
                      <div className="text-[10px] text-muted-foreground">{opt.blurb}</div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Frequency */}
            <div className="space-y-1.5">
              <Label>Frequency</Label>
              <div className="grid grid-cols-2 gap-2">
                {(["weekly", "daily"] as TrackingFrequency[]).map((freq) => {
                  const allowed = allowedFreqs.includes(freq);
                  return (
                    <button
                      key={freq}
                      type="button"
                      disabled={!allowed}
                      onClick={() => setFrequency(freq)}
                      className={cn(
                        "rounded-md border px-3 py-2 text-left transition-colors capitalize",
                        frequency === freq
                          ? "border-primary bg-primary/5"
                          : "border-border hover:bg-muted/40",
                        !allowed && "opacity-50 cursor-not-allowed",
                      )}
                    >
                      <div className="text-sm font-medium">{freq}</div>
                      <div className="text-[10px] text-muted-foreground">
                        {freq === "weekly"
                          ? "Runs once every 7 days"
                          : "Runs every 24 hours"}
                      </div>
                    </button>
                  );
                })}
              </div>
              {!allowedFreqs.includes("daily") && (
                <p className="text-xs text-muted-foreground">
                  Daily frequency requires Pro or Agency.
                </p>
              )}
            </div>

            <Button type="submit" className="w-full gap-2" disabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Creating…
                </>
              ) : (
                <>
                  <Radar className="h-4 w-4" /> Create tracker
                </>
              )}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
