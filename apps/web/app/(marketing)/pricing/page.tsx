import Link from "next/link";
import { auth } from "@clerk/nextjs/server";
import { PLANS } from "@/lib/constants";
import { Button } from "@/components/ui/button";
import { Check } from "lucide-react";

export default async function PricingPage() {
  const { userId } = await auth();

  return (
    <div className="dot-grid min-h-screen">
      <div className="mx-auto max-w-5xl px-6 py-24">
        <div className="text-center mb-16">
          <h1 className="font-heading text-4xl font-semibold tracking-tight">
            Simple pricing
          </h1>
          <p className="mt-3 text-muted-foreground">
            Start free. Scale when you need to.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {(Object.entries(PLANS) as [string, (typeof PLANS)[keyof typeof PLANS]][]).map(
            ([key, plan]) => {
              const isFeatured = key === "pro";
              return (
                <div
                  key={key}
                  className={`rounded-xl border p-6 flex flex-col ${
                    isFeatured
                      ? "border-primary/40 bg-primary/5"
                      : "border-border bg-card"
                  }`}
                >
                  {isFeatured && (
                    <span className="mb-4 self-start rounded-full bg-primary/10 px-3 py-0.5 text-xs font-medium text-primary">
                      Popular
                    </span>
                  )}
                  <h2 className="font-heading text-lg font-semibold">
                    {plan.name}
                  </h2>
                  <div className="mt-2 mb-6">
                    {plan.price === 0 ? (
                      <span className="font-mono text-3xl font-bold">Free</span>
                    ) : (
                      <>
                        <span className="font-mono text-3xl font-bold">
                          ${plan.price}
                        </span>
                        <span className="text-sm text-muted-foreground">
                          /month
                        </span>
                      </>
                    )}
                  </div>
                  <ul className="space-y-2 flex-1 mb-6">
                    {plan.features.map((f) => (
                      <li key={f} className="flex items-start gap-2 text-sm">
                        <Check className="h-4 w-4 shrink-0 text-geo-success mt-0.5" />
                        <span className="text-muted-foreground">{f}</span>
                      </li>
                    ))}
                  </ul>
                  {userId ? (
                    <Link href="/dashboard/settings/billing">
                      <Button
                        className="w-full"
                        variant={isFeatured ? "default" : "outline"}
                      >
                        {key === "free" ? "Current plan" : `Upgrade to ${plan.name}`}
                      </Button>
                    </Link>
                  ) : (
                    <Link href="/sign-up">
                      <Button
                        className="w-full"
                        variant={isFeatured ? "default" : "outline"}
                      >
                        {key === "free" ? "Start free" : `Get ${plan.name}`}
                      </Button>
                    </Link>
                  )}
                </div>
              );
            }
          )}
        </div>
      </div>
    </div>
  );
}
