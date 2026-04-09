"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { PLANS } from "@/lib/constants";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function BillingPage() {
  const { getToken } = useAuth();
  const [usage, setUsage] = useState<any>(null);

  useEffect(() => {
    async function fetchUsage() {
      const token = await getToken();
      if (token) {
        const data = await api.getUsage(token);
        setUsage(data);
      }
    }
    fetchUsage();
  }, [getToken]);

  async function handleUpgrade(plan: string) {
    const token = await getToken();
    if (!token) return;
    const { checkout_url } = await api.createCheckout(token, plan);
    window.location.href = checkout_url;
  }

  async function handleManageBilling() {
    const token = await getToken();
    if (!token) return;
    const res = await api.fetch<{ portal_url: string }>("/api/v1/billing/portal", {
      method: "POST",
      token,
    });
    window.location.href = res.portal_url;
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Billing & Plan</h1>

      {usage && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              Current Plan
              <Badge>{usage.plan.toUpperCase()}</Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-sm text-gray-600">
                Audits used this month: <strong>{usage.audits_used}</strong>
                {usage.audits_limit && <> / {usage.audits_limit}</>}
              </p>
            </div>
            {usage.plan !== "free" && (
              <Button variant="outline" onClick={handleManageBilling}>
                Manage Subscription
              </Button>
            )}
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-4">
        {(Object.entries(PLANS) as [string, any][]).map(([key, plan]) => (
          <Card key={key} className={usage?.plan === key ? "border-blue-500 border-2" : ""}>
            <CardHeader>
              <CardTitle>{plan.name}</CardTitle>
              <p className="text-2xl font-bold">
                {plan.currencySymbol}{plan.price}
                <span className="text-sm text-gray-500">/mo</span>
              </p>
            </CardHeader>
            <CardContent>
              <ul className="space-y-1 text-sm text-gray-600 mb-4">
                {plan.features.map((f: { label: string; soon?: boolean }) => (
                  <li key={f.label} className={f.soon ? "opacity-60" : undefined}>
                    &#10003; {f.label}
                    {f.soon && <span className="ml-1 text-xs uppercase">(soon)</span>}
                  </li>
                ))}
              </ul>
              {usage?.plan === key ? (
                <Button variant="outline" className="w-full" disabled>Current Plan</Button>
              ) : key !== "free" ? (
                <Button className="w-full" onClick={() => handleUpgrade(key)}>
                  {usage?.plan === "free" ? "Upgrade" : "Switch"} to {plan.name}
                </Button>
              ) : null}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
