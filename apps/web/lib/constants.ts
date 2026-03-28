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
  excellent: { min: 80, color: "#22c55e", label: "Excellent" },
  good: { min: 60, color: "#84cc16", label: "Good" },
  fair: { min: 40, color: "#eab308", label: "Fair" },
  poor: { min: 20, color: "#f97316", label: "Poor" },
  critical: { min: 0, color: "#ef4444", label: "Critical" },
} as const;

export function getScoreColor(score: number) {
  if (score >= 80) return GEO_SCORE_COLORS.excellent;
  if (score >= 60) return GEO_SCORE_COLORS.good;
  if (score >= 40) return GEO_SCORE_COLORS.fair;
  if (score >= 20) return GEO_SCORE_COLORS.poor;
  return GEO_SCORE_COLORS.critical;
}
