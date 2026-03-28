import Link from "next/link";
import { PLANS } from "@/lib/constants";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function PricingPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-20">
      <div className="text-center mb-12">
        <h1 className="text-4xl font-bold mb-4">Simple, transparent pricing</h1>
        <p className="text-xl text-gray-600">
          Start free. Upgrade as you grow.
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
        {(Object.entries(PLANS) as [string, any][]).map(([key, plan]) => (
          <Card key={key} className={key === "pro" ? "border-blue-500 border-2 relative" : ""}>
            {key === "pro" && (
              <Badge className="absolute -top-3 left-1/2 -translate-x-1/2 bg-blue-500">
                Most Popular
              </Badge>
            )}
            <CardHeader>
              <CardTitle>{plan.name}</CardTitle>
              <p className="text-3xl font-bold">
                {plan.price === 0 ? "Free" : `$${plan.price}`}
                {plan.price > 0 && <span className="text-sm text-gray-500 font-normal">/mo</span>}
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              <ul className="space-y-2 text-sm text-gray-600">
                {plan.features.map((f: string) => (
                  <li key={f} className="flex items-start gap-2">
                    <span className="text-green-500 mt-0.5">&#10003;</span>
                    {f}
                  </li>
                ))}
              </ul>
              <Link href="/sign-up" className="block">
                <Button className="w-full" variant={key === "pro" ? "default" : "outline"}>
                  {key === "free" ? "Start Free" : `Choose ${plan.name}`}
                </Button>
              </Link>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
