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
}

export interface AuditDetail extends Audit {
  results: Record<string, unknown> | null;
}

export interface Usage {
  plan: string;
  audits_used: number;
  audits_limit: number | null;
  can_run_audit: boolean;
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
