import type {
  Project,
  Audit,
  AuditDetail,
  Usage,
  CheckoutResponse,
  BrandingSettings,
  SiteAudit,
  SiteAuditDetail,
  BrandTracker,
  BrandTrackerCreate,
  BrandTrackerUpdate,
  BrandTrackingSnapshot,
  BrandTrackingSnapshotDetail,
  BrandTrackingTrend,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface FetchOptions extends RequestInit {
  token?: string;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  async fetch<T>(path: string, options: FetchOptions = {}): Promise<T> {
    const { token, ...fetchOptions } = options;

    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(options.headers as Record<string, string>),
    };

    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(`${this.baseUrl}${path}`, {
      ...fetchOptions,
      headers,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Request failed" }));
      const detail = error.detail;
      const message =
        typeof detail === "string"
          ? detail
          : Array.isArray(detail) && detail[0]?.msg
            ? detail[0].msg
            : `HTTP ${response.status}`;
      throw new ApiError(message, response.status);
    }

    if (response.status === 204) return undefined as T;
    return response.json();
  }

  // Projects
  async getProjects(token: string) {
    return this.fetch<Project[]>("/api/v1/projects", { token });
  }

  async createProject(token: string, data: { name: string; domain: string }) {
    return this.fetch<Project>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify(data),
      token,
    });
  }

  async getProject(token: string, id: string) {
    return this.fetch<Project>(`/api/v1/projects/${id}`, { token });
  }

  async deleteProject(token: string, id: string) {
    return this.fetch<void>(`/api/v1/projects/${id}`, { method: "DELETE", token });
  }

  // Audits
  async createAudit(token: string, projectId: string, url: string) {
    return this.fetch<Audit>(`/api/v1/projects/${projectId}/audits`, {
      method: "POST",
      body: JSON.stringify({ url }),
      token,
    });
  }

  async getProjectAudits(token: string, projectId: string) {
    return this.fetch<Audit[]>(`/api/v1/projects/${projectId}/audits`, { token });
  }

  async getAudit(token: string, projectId: string, auditId: string) {
    return this.fetch<AuditDetail>(`/api/v1/projects/${projectId}/audits/${auditId}`, { token });
  }

  async downloadReport(token: string, projectId: string, auditId: string): Promise<Blob> {
    const response = await fetch(
      `${this.baseUrl}/api/v1/projects/${projectId}/audits/${auditId}/report`,
      {
        headers: { Authorization: `Bearer ${token}` },
      }
    );
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Request failed" }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }
    return response.blob();
  }

  async regenerateReport(token: string, projectId: string, auditId: string) {
    return this.fetch<{ status: string; pdf_path: string }>(
      `/api/v1/projects/${projectId}/audits/${auditId}/report/regenerate`,
      { method: "POST", token }
    );
  }

  async getRecentAudits(token: string) {
    return this.fetch<Audit[]>("/api/v1/audits/recent", { token });
  }

  async retryAudit(token: string, auditId: string) {
    return this.fetch<Audit>(`/api/v1/audits/${auditId}/retry`, {
      method: "POST",
      token,
    });
  }

  // Site audits (multi-page + competitor comparison)
  async createMultiPageAudit(
    token: string,
    projectId: string,
    data: { name: string; seed_url: string; max_pages: number },
  ) {
    return this.fetch<SiteAudit>(`/api/v1/projects/${projectId}/site-audits`, {
      method: "POST",
      body: JSON.stringify(data),
      token,
    });
  }

  async createCompetitorComparison(
    token: string,
    projectId: string,
    data: { name: string; primary_url: string; competitor_urls: string[] },
  ) {
    return this.fetch<SiteAudit>(
      `/api/v1/projects/${projectId}/competitor-comparisons`,
      {
        method: "POST",
        body: JSON.stringify(data),
        token,
      },
    );
  }

  async getProjectSiteAudits(token: string, projectId: string) {
    return this.fetch<SiteAudit[]>(
      `/api/v1/projects/${projectId}/site-audits`,
      { token },
    );
  }

  async getSiteAudit(token: string, siteAuditId: string) {
    return this.fetch<SiteAuditDetail>(`/api/v1/site-audits/${siteAuditId}`, {
      token,
    });
  }

  // Brand tracking
  async createBrandTracker(
    token: string,
    projectId: string,
    data: BrandTrackerCreate,
  ) {
    return this.fetch<BrandTracker>(
      `/api/v1/projects/${projectId}/brand-trackers`,
      { method: "POST", body: JSON.stringify(data), token },
    );
  }

  async getProjectBrandTrackers(token: string, projectId: string) {
    return this.fetch<BrandTracker[]>(
      `/api/v1/projects/${projectId}/brand-trackers`,
      { token },
    );
  }

  async getBrandTracker(token: string, trackerId: string) {
    return this.fetch<BrandTracker>(
      `/api/v1/brand-trackers/${trackerId}`,
      { token },
    );
  }

  async updateBrandTracker(
    token: string,
    trackerId: string,
    data: BrandTrackerUpdate,
  ) {
    return this.fetch<BrandTracker>(
      `/api/v1/brand-trackers/${trackerId}`,
      { method: "PATCH", body: JSON.stringify(data), token },
    );
  }

  async deleteBrandTracker(token: string, trackerId: string) {
    return this.fetch<void>(
      `/api/v1/brand-trackers/${trackerId}`,
      { method: "DELETE", token },
    );
  }

  async runBrandTrackerNow(token: string, trackerId: string) {
    return this.fetch<{ status: string }>(
      `/api/v1/brand-trackers/${trackerId}/run-now`,
      { method: "POST", token },
    );
  }

  async getBrandTrackerSnapshots(
    token: string,
    trackerId: string,
    opts: { limit?: number; offset?: number } = {},
  ) {
    const params = new URLSearchParams();
    if (opts.limit !== undefined) params.set("limit", String(opts.limit));
    if (opts.offset !== undefined) params.set("offset", String(opts.offset));
    const qs = params.toString() ? `?${params}` : "";
    return this.fetch<BrandTrackingSnapshot[]>(
      `/api/v1/brand-trackers/${trackerId}/snapshots${qs}`,
      { token },
    );
  }

  async getBrandTrackerSnapshotDetail(
    token: string,
    trackerId: string,
    snapshotId: string,
  ) {
    return this.fetch<BrandTrackingSnapshotDetail>(
      `/api/v1/brand-trackers/${trackerId}/snapshots/${snapshotId}`,
      { token },
    );
  }

  async getBrandTrackerTrend(
    token: string,
    trackerId: string,
    limit = 30,
  ) {
    return this.fetch<BrandTrackingTrend>(
      `/api/v1/brand-trackers/${trackerId}/trend?limit=${limit}`,
      { token },
    );
  }

  async downloadBrandSnapshotReport(
    token: string,
    trackerId: string,
    snapshotId: string,
  ): Promise<Blob> {
    const response = await fetch(
      `${this.baseUrl}/api/v1/brand-trackers/${trackerId}/snapshots/${snapshotId}/report`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Request failed" }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }
    return response.blob();
  }

  // Billing
  async getUsage(token: string) {
    return this.fetch<Usage>("/api/v1/billing/usage", { token });
  }

  async createCheckout(token: string, plan: string) {
    return this.fetch<CheckoutResponse>("/api/v1/billing/checkout-session", {
      method: "POST",
      body: JSON.stringify({ plan }),
      token,
    });
  }

  // Prompt suggestions
  async suggestPrompts(
    token: string,
    brandName: string,
    existingPrompts: string[],
    language: string = "bg",
  ): Promise<string[]> {
    const data = await this.fetch<{ suggestions: string[] }>(
      "/api/v1/brand-trackers/suggest-prompts",
      {
        method: "POST",
        body: JSON.stringify({
          brand_name: brandName,
          existing_prompts: existingPrompts,
          language,
        }),
        token,
      },
    );
    return data.suggestions;
  }

  // Branding
  async getBranding(token: string) {
    return this.fetch<BrandingSettings>("/api/v1/branding", { token });
  }

  async updateBranding(token: string, data: Partial<BrandingSettings>) {
    return this.fetch<BrandingSettings>("/api/v1/branding", {
      method: "PUT",
      body: JSON.stringify(data),
      token,
    });
  }

  async uploadLogo(token: string, file: File) {
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch(`${this.baseUrl}/api/v1/branding/logo`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Upload failed" }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }
    return response.json() as Promise<{ logo_path: string }>;
  }
}

export const api = new ApiClient(API_URL);
