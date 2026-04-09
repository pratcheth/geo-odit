// Feature entries with `soon: true` are rendered with a "Coming Soon" badge
// and visual distinction. Only mark features as non-soon when they actually
// ship in the current build — charging for vapor is a legal/retention bomb.
export type PlanFeature = { label: string; soon?: boolean };

export const PLANS = {
  free: {
    name: "Free",
    price: 0,
    currency: "EUR",
    currencySymbol: "€",
    auditsPerMonth: 3,
    projects: 1,
    features: [
      { label: "3 audits / month" },
      { label: "1 project" },
      { label: "30-day history" },
      { label: "PDF reports (watermarked)" },
    ] as PlanFeature[],
  },
  starter: {
    name: "Starter",
    price: 19,
    currency: "EUR",
    currencySymbol: "€",
    auditsPerMonth: 30,
    projects: 5,
    features: [
      { label: "30 audits / month" },
      { label: "5 projects" },
      { label: "90-day history" },
      { label: "PDF reports (no watermark)" },
      { label: "Bulgarian / Cyrillic support" },
      { label: "5 brand-tracking prompts, weekly", soon: true },
    ] as PlanFeature[],
  },
  pro: {
    name: "Pro",
    price: 49,
    currency: "EUR",
    currencySymbol: "€",
    auditsPerMonth: -1,
    projects: 20,
    features: [
      { label: "Up to 50 audits / day" },
      { label: "20 projects" },
      { label: "1-year history" },
      { label: "PDF reports (no watermark)" },
      { label: "Multi-page site audits (2/month, up to 20 pages)" },
      { label: "Competitor comparison (up to 2 competitors)" },
      { label: "15 brand-tracking prompts, daily", soon: true },
      { label: "Email + Slack alerts", soon: true },
      { label: "Content optimizer", soon: true },
      { label: "API access", soon: true },
    ] as PlanFeature[],
  },
  agency: {
    name: "Agency",
    price: 149,
    currency: "EUR",
    currencySymbol: "€",
    auditsPerMonth: -1,
    projects: 100,
    features: [
      { label: "Everything in Pro" },
      { label: "Up to 50 audits / day" },
      { label: "100 projects" },
      { label: "2-year history" },
      { label: "White-label PDF reports" },
      { label: "Per-project branding overrides" },
      { label: "Multi-page site audits (4/month, up to 50 pages)" },
      { label: "Competitor comparison (up to 4 competitors)" },
      { label: "30 brand-tracking prompts, daily", soon: true },
      { label: "Client portal", soon: true },
      { label: "Team seats", soon: true },
      { label: "Priority support", soon: true },
    ] as PlanFeature[],
  },
} as const;

export const PLANS_BETA_NOTICE =
  "Beta pricing — early adopters lock in these rates forever. Features marked Soon ship over the next 8 weeks.";

export const GEO_SCORE_COLORS = {
  excellent: { min: 75, color: "oklch(0.78 0.18 162)", label: "Excellent" },
  good: { min: 50, color: "oklch(0.82 0.17 85)", label: "Good" },
  fair: { min: 25, color: "oklch(0.72 0.17 35)", label: "Needs Work" },
  poor: { min: 0, color: "oklch(0.65 0.22 27)", label: "Poor" },
} as const;

export const AUDIT_STATUS_VARIANTS: Record<string, string> = {
  completed: "text-geo-success border-geo-success/30 bg-geo-success/10",
  running: "text-primary border-primary/30 bg-primary/10",
  pending: "text-geo-warning border-geo-warning/30 bg-geo-warning/10",
  failed: "text-destructive border-destructive/30 bg-destructive/10",
};

export const SEVERITY_ORDER: Record<string, number> = {
  CRITICAL: 0,
  HIGH: 1,
  MEDIUM: 2,
  LOW: 3,
};

export const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "bg-red-500/10 text-red-400 border-red-500/20",
  HIGH: "bg-orange-500/10 text-orange-400 border-orange-500/20",
  MEDIUM: "bg-yellow-500/10 text-yellow-400 border-yellow-500/20",
  LOW: "bg-muted text-muted-foreground border-border",
};

export const PLATFORM_LABELS: Record<string, string> = {
  chatgpt: "ChatGPT",
  perplexity: "Perplexity",
  google_aio: "Google AI Overviews",
  gemini: "Gemini",
  bing_copilot: "Bing Copilot",
  claude: "Claude",
};

export function getScoreColor(score: number) {
  if (score >= 75) return GEO_SCORE_COLORS.excellent;
  if (score >= 50) return GEO_SCORE_COLORS.good;
  if (score >= 25) return GEO_SCORE_COLORS.fair;
  return GEO_SCORE_COLORS.poor;
}
