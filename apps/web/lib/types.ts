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
