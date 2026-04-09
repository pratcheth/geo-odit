"use client";

import { useAuth } from "@clerk/nextjs";
import { api } from "@/lib/api-client";
import { PLANS } from "@/lib/constants";
import { Button } from "@/components/ui/button";
import {
  Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";

interface UpgradeModalProps {
  open: boolean;
  onClose: () => void;
}

export function UpgradeModal({ open, onClose }: UpgradeModalProps) {
  const { getToken } = useAuth();

  async function handleUpgrade(plan: string) {
    const token = await getToken();
    if (!token) return;
    const { checkout_url } = await api.createCheckout(token, plan);
    window.location.href = checkout_url;
  }

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Upgrade Your Plan</DialogTitle>
          <DialogDescription>
            You have reached your monthly audit limit. Upgrade to continue.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4 md:grid-cols-3 pt-4">
          {(["starter", "pro", "agency"] as const).map((plan) => (
            <div key={plan} className="rounded-lg border p-4 space-y-3">
              <h3 className="font-semibold">{PLANS[plan].name}</h3>
              <p className="text-2xl font-bold">
                {PLANS[plan].currencySymbol}{PLANS[plan].price}
                <span className="text-sm text-gray-500">/mo</span>
              </p>
              <ul className="space-y-1 text-sm text-gray-600">
                {PLANS[plan].features.map((f) => (
                  <li key={f.label} className={f.soon ? "opacity-60" : undefined}>
                    &#10003; {f.label}
                    {f.soon && <span className="ml-1 text-xs uppercase">(soon)</span>}
                  </li>
                ))}
              </ul>
              <Button className="w-full" onClick={() => handleUpgrade(plan)}>
                Choose {PLANS[plan].name}
              </Button>
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}
