"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";

export default function BrandingSettingsPage() {
  const { getToken } = useAuth();
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const [companyName, setCompanyName] = useState("");
  const [primaryColor, setPrimaryColor] = useState("#2563eb");
  const [footerText, setFooterText] = useState("");
  const [logoPath, setLogoPath] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const token = await getToken();
        if (!token) return;
        const data = await api.getBranding(token);
        setCompanyName(data.company_name || "");
        setPrimaryColor(data.primary_color || "#2563eb");
        setFooterText(data.footer_text || "");
        setLogoPath(data.logo_path);
      } catch (e: any) {
        if (e.message?.includes("403")) {
          setError("White-label branding is only available on the Agency plan.");
        } else {
          setError("Failed to load branding settings.");
        }
      } finally {
        setIsLoading(false);
      }
    }
    load();
  }, [getToken]);

  async function handleSave() {
    setIsSaving(true);
    setError(null);
    setSuccess(false);
    try {
      const token = await getToken();
      if (!token) return;
      await api.updateBranding(token, {
        company_name: companyName || null,
        primary_color: primaryColor || null,
        footer_text: footerText || null,
      });
      setSuccess(true);
      setTimeout(() => setSuccess(false), 3000);
    } catch (e: any) {
      setError(e.message || "Failed to save.");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleLogoUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const token = await getToken();
      if (!token) return;
      const result = await api.uploadLogo(token, file);
      setLogoPath(result.logo_path);
    } catch (err: any) {
      setError(err.message || "Logo upload failed.");
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-7 w-48" />
        <Skeleton className="h-64 rounded-xl" />
      </div>
    );
  }

  if (error && error.includes("Agency")) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Report Branding</h1>
        <Card>
          <CardContent className="py-12 text-center">
            <p className="text-muted-foreground">{error}</p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Report Branding</h1>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">White-Label Settings</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="logo">Logo (PNG or JPG, max 2MB)</Label>
            <Input id="logo" type="file" accept="image/png,image/jpeg" onChange={handleLogoUpload} />
            {logoPath && (
              <p className="text-xs text-muted-foreground">Current: {logoPath}</p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="company-name">Company Name</Label>
            <Input
              id="company-name"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              placeholder="Your Agency Name"
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="primary-color">Primary Color</Label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={primaryColor}
                onChange={(e) => setPrimaryColor(e.target.value)}
                className="h-9 w-9 rounded border cursor-pointer"
              />
              <Input
                id="primary-color"
                value={primaryColor}
                onChange={(e) => setPrimaryColor(e.target.value)}
                placeholder="#2563eb"
                className="w-28"
              />
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="footer-text">Footer Text</Label>
            <Input
              id="footer-text"
              value={footerText}
              onChange={(e) => setFooterText(e.target.value)}
              placeholder="Powered by Your Agency"
            />
          </div>

          {error && !error.includes("Agency") && (
            <p className="text-sm text-destructive">{error}</p>
          )}
          {success && (
            <p className="text-sm text-green-500">Settings saved successfully.</p>
          )}

          <Button onClick={handleSave} disabled={isSaving}>
            {isSaving ? "Saving..." : "Save Branding"}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
