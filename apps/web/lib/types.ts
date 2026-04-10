export interface Project {
  id: string;
  name: string;
  domain: string;
  created_at: string;
  updated_at: string;
}

export interface Audit {
  id: string;
  project_id: string;
  url: string;
  status: "pending" | "running" | "completed" | "failed";
  geo_score: number | null;
  citability_score: number | null;
  brand_score: number | null;
  eeat_score: number | null;
  technical_score: number | null;
  schema_score: number | null;
  platform_score: number | null;
  business_type: string | null;
  platform_breakdown: Record<string, number> | null;
  score_breakdown: Record<string, Record<string, unknown>> | null;
  benchmark_context: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
  pdf_path: string | null;
  failed_agents: FailedAgent[] | null;
}

export interface FailedAgent {
  agent: string;
  dimension: string;
  error: string;
}

export interface AuditDetail extends Audit {
  results: Record<string, unknown> | null;
}

// Child audit role within a SiteAudit — matches AuditRole enum on the backend.
export type AuditRole = "single" | "primary" | "page" | "competitor";

export interface AuditWithRole extends Audit {
  role: AuditRole;
  site_audit_id: string | null;
}

export type SiteAuditType = "multi_page" | "competitor_comparison";

export interface SiteAuditAggregateScores {
  successful_children: number;
  total_children: number;
  geo_score?: number;
  citability_score?: number;
  brand_score?: number;
  eeat_score?: number;
  technical_score?: number;
  schema_score?: number;
  platform_score?: number;
}

export interface SiteAudit {
  id: string;
  project_id: string;
  name: string;
  audit_type: SiteAuditType;
  seed_url: string;
  status: "pending" | "running" | "completed" | "failed";
  max_pages: number;
  aggregate_scores: SiteAuditAggregateScores | null;
  pdf_path: string | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface SiteAuditDetail extends SiteAudit {
  audits: AuditWithRole[];
}

export interface Usage {
  plan: string;
  audits_used: number;
  audits_limit: number | null;
  can_run_audit: boolean;
  site_audits_used: number;
  site_audits_limit: number;
  site_audit_max_pages: number;
  site_audit_max_competitors: number;
  trackers_used: number;
  trackers_limit: number;
  tracker_max_prompts: number;
  tracker_max_platforms: number;
  tracker_allowed_frequencies: string[];
}

// ── Brand tracking ─────────────────────────────────────────────────────

export type TrackingFrequency = "weekly" | "daily";
export type TrackingPlatform = "perplexity" | "claude" | "openai" | "gemini";
export type TrackerSnapshotStatus = "pending" | "running" | "completed" | "failed";

export interface BrandTracker {
  id: string;
  project_id: string;
  brand_name: string;
  competitors: string[];
  prompts: string[];
  platforms: string[];
  frequency: string;
  enabled: boolean;
  next_run_at: string | null;
  last_run_at: string | null;
  created_at: string;
}

export interface PlatformBreakdown {
  queries: number;
  mentioned: number;
  sov: number;
}

export interface AiSummary {
  executive_summary?: string;
  recommendations?: string[];
}

export interface SnapshotResults {
  by_platform?: Record<string, PlatformBreakdown>;
  competitor_sov?: Record<string, number>;
  ai_summary?: AiSummary;
}

export interface BrandTrackingSnapshot {
  id: string;
  tracker_id: string;
  captured_at: string;
  status: TrackerSnapshotStatus;
  share_of_voice: number | null;
  citation_rate: number | null;
  avg_position: number | null;
  sentiment_score: number | null;
  total_queries: number;
  successful_queries: number;
  cost_usd: number;
  results: SnapshotResults | null;
  error_message: string | null;
}

export interface BrandMention {
  id: string;
  prompt: string;
  platform: string;
  was_mentioned: boolean;
  position: number | null;
  citation_url: string | null;
  sentiment: number | null;
  competitors_mentioned: string[];
  raw_response_excerpt: string | null;
  mention_summary: string | null;
  api_cost_usd: number;
  error: string | null;
}

export interface BrandTrackingSnapshotDetail extends BrandTrackingSnapshot {
  mentions: BrandMention[];
}

export interface TrendPoint {
  captured_at: string;
  share_of_voice: number | null;
  citation_rate: number | null;
  sentiment_score: number | null;
}

export interface BrandTrackingTrend {
  tracker_id: string;
  points: TrendPoint[];
}

export interface BrandTrackerCreate {
  brand_name: string;
  competitors: string[];
  prompts: string[];
  platforms: TrackingPlatform[];
  frequency: TrackingFrequency;
  enabled: boolean;
}

export interface BrandTrackerUpdate {
  brand_name?: string;
  competitors?: string[];
  prompts?: string[];
  platforms?: TrackingPlatform[];
  frequency?: TrackingFrequency;
  enabled?: boolean;
}

export interface CheckoutResponse {
  checkout_url: string;
}

export interface BrandingSettings {
  company_name: string | null;
  logo_path: string | null;
  primary_color: string | null;
  footer_text: string | null;
}
