export const PLANS = {
  free: {
    name: "Free",
    price: 0,
    auditsPerMonth: 3,
    projects: 1,
    features: ["3 audits/month", "1 project", "30-day history"],
  },
  starter: {
    name: "Starter",
    price: 29,
    auditsPerMonth: 30,
    projects: 5,
    features: [
      "30 audits/month",
      "5 projects",
      "90-day history",
      "PDF reports",
      "Weekly monitoring",
      "Email alerts",
    ],
  },
  pro: {
    name: "Pro",
    price: 79,
    auditsPerMonth: -1,
    projects: 20,
    features: [
      "Unlimited audits",
      "20 projects",
      "1-year history",
      "PDF reports",
      "Daily monitoring",
      "Email + Slack alerts",
      "Content optimizer",
      "API access",
    ],
  },
  agency: {
    name: "Agency",
    price: 199,
    auditsPerMonth: -1,
    projects: 100,
    features: [
      "Everything in Pro",
      "100 projects",
      "2-year history",
      "White-label reports",
      "Client portal",
      "Bulk audits",
      "10 team seats",
      "Dedicated support",
    ],
  },
} as const;

export const GEO_SCORE_COLORS = {
  excellent: { min: 75, color: "oklch(0.78 0.18 162)", label: "Excellent" },
  good: { min: 50, color: "oklch(0.82 0.17 85)", label: "Good" },
  fair: { min: 25, color: "oklch(0.72 0.17 35)", label: "Needs Work" },
  poor: { min: 0, color: "oklch(0.65 0.22 27)", label: "Poor" },
} as const;

export function getScoreColor(score: number) {
  if (score >= 75) return GEO_SCORE_COLORS.excellent;
  if (score >= 50) return GEO_SCORE_COLORS.good;
  if (score >= 25) return GEO_SCORE_COLORS.fair;
  return GEO_SCORE_COLORS.poor;
}
