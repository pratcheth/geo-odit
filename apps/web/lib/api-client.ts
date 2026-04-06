import type { Project, Audit, AuditDetail, Usage, CheckoutResponse, BrandingSettings } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface FetchOptions extends RequestInit {
  token?: string;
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
      throw new Error(error.detail || `HTTP ${response.status}`);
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
