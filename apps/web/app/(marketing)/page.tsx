import Link from "next/link";
import { Button } from "@/components/ui/button";

const features = [
  {
    title: "GEO Audit",
    description: "Analyze your website's readiness for AI search engines like ChatGPT, Claude, Perplexity, and Google AI Overviews.",
    icon: "&#128269;",
  },
  {
    title: "Citability Scoring",
    description: "Measure how likely AI engines are to cite your content. Optimize passage length for maximum citation potential.",
    icon: "&#128200;",
  },
  {
    title: "AI Crawler Analysis",
    description: "Check which AI crawlers can access your content. Manage robots.txt for 14+ AI bots.",
    icon: "&#129302;",
  },
  {
    title: "Action Plans",
    description: "Get prioritized recommendations to improve your GEO score and increase AI visibility.",
    icon: "&#128640;",
  },
];

export default function LandingPage() {
  return (
    <div>
      {/* Hero */}
      <section className="mx-auto max-w-6xl px-4 py-24 text-center">
        <h1 className="text-5xl font-bold tracking-tight mb-6">
          Optimize Your Website for{" "}
          <span className="text-blue-600">AI Search Engines</span>
        </h1>
        <p className="mx-auto max-w-2xl text-xl text-gray-600 mb-8">
          The first platform to audit, monitor, and optimize your content for ChatGPT, Claude,
          Perplexity, Gemini, and Google AI Overviews. Get found by AI.
        </p>
        <div className="flex gap-4 justify-center">
          <Link href="/sign-up">
            <Button size="lg" className="text-lg px-8">Start Free Audit</Button>
          </Link>
          <Link href="/pricing">
            <Button size="lg" variant="outline" className="text-lg px-8">View Pricing</Button>
          </Link>
        </div>
      </section>

      {/* Features */}
      <section className="bg-gray-50 py-20">
        <div className="mx-auto max-w-6xl px-4">
          <h2 className="text-3xl font-bold text-center mb-12">
            Everything you need for GEO
          </h2>
          <div className="grid gap-8 md:grid-cols-2 lg:grid-cols-4">
            {features.map((feature) => (
              <div key={feature.title} className="rounded-lg border bg-white p-6">
                <div className="text-3xl mb-3" dangerouslySetInnerHTML={{ __html: feature.icon }} />
                <h3 className="font-semibold text-lg mb-2">{feature.title}</h3>
                <p className="text-sm text-gray-600">{feature.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-20 text-center">
        <div className="mx-auto max-w-2xl px-4">
          <h2 className="text-3xl font-bold mb-4">Ready to get found by AI?</h2>
          <p className="text-gray-600 mb-8">
            Start with 3 free audits per month. No credit card required.
          </p>
          <Link href="/sign-up">
            <Button size="lg" className="text-lg px-8">Get Started Free</Button>
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t py-8 text-center text-sm text-gray-500">
        <p>&copy; {new Date().getFullYear()} GEO-SEO Platform. All rights reserved.</p>
      </footer>
    </div>
  );
}
