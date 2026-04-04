import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ArrowRight, Zap, BarChart3, Brain, Globe } from "lucide-react";

function DemoScoreRing({
  score,
  label,
  color,
}: {
  score: number;
  label: string;
  color: string;
}) {
  const circumference = 2 * Math.PI * 40;
  const offset = circumference - (score / 100) * circumference;
  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative h-24 w-24">
        <svg className="h-24 w-24 -rotate-90" viewBox="0 0 100 100">
          <circle
            cx="50"
            cy="50"
            r="40"
            fill="none"
            stroke="oklch(1 0 0 / 6%)"
            strokeWidth="7"
          />
          <circle
            cx="50"
            cy="50"
            r="40"
            fill="none"
            stroke={color}
            strokeWidth="7"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-mono text-2xl font-bold" style={{ color }}>
            {score}
          </span>
        </div>
      </div>
      <span className="text-xs text-muted-foreground">{label}</span>
    </div>
  );
}

const FEATURES = [
  {
    icon: Brain,
    title: "AI Agent Analysis",
    desc: "5 specialized Claude agents analyze your page across citability, brand signals, E-E-A-T, technical quality, and schema markup.",
  },
  {
    icon: BarChart3,
    title: "Industry Benchmarks",
    desc: "Every score is contextualized against your business type — SaaS, ecommerce, publisher, local business, or agency.",
  },
  {
    icon: Globe,
    title: "Platform Readiness",
    desc: "Know exactly how ready your content is for ChatGPT, Perplexity, Google AIO, Gemini, and Bing Copilot.",
  },
];

export default function LandingPage() {
  return (
    <div className="dot-grid">
      {/* Hero */}
      <section className="mx-auto max-w-6xl px-6 pt-24 pb-20 text-center">
        <Badge variant="outline" className="mb-6 font-mono text-xs">
          Powered by Claude Sonnet 4.6
        </Badge>
        <h1 className="font-heading text-5xl font-semibold tracking-tight leading-tight md:text-6xl lg:text-7xl">
          How does AI search
          <br />
          <span className="text-primary">see your website?</span>
        </h1>
        <p className="mx-auto mt-6 max-w-2xl text-lg text-muted-foreground leading-relaxed">
          GEO Audit analyzes your pages with 5 specialized AI agents and tells
          you exactly why — or why not — ChatGPT, Perplexity, and Google AIO
          cite your content.
        </p>
        <div className="mt-8 flex items-center justify-center gap-3">
          <Link href="/sign-up">
            <Button size="lg" className="gap-2 px-6">
              <Zap className="h-4 w-4" />
              Start auditing free
            </Button>
          </Link>
          <Link href="/pricing">
            <Button variant="ghost" size="lg" className="gap-2">
              View pricing <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </section>

      {/* Demo scores */}
      <section className="mx-auto max-w-6xl px-6 pb-24">
        <div className="rounded-xl border border-border bg-card p-8">
          <p className="mb-2 font-mono text-xs text-muted-foreground text-center uppercase tracking-widest">
            Sample audit — example.com/blog/ai-seo
          </p>
          <div className="flex flex-wrap justify-center gap-8 mt-6">
            <DemoScoreRing
              score={78}
              label="GEO Score"
              color="oklch(0.65 0.19 264)"
            />
            <DemoScoreRing
              score={82}
              label="Citability"
              color="oklch(0.78 0.18 162)"
            />
            <DemoScoreRing
              score={65}
              label="Brand"
              color="oklch(0.82 0.17 85)"
            />
            <DemoScoreRing
              score={71}
              label="E-E-A-T"
              color="oklch(0.78 0.18 162)"
            />
            <DemoScoreRing
              score={88}
              label="Technical"
              color="oklch(0.78 0.18 162)"
            />
            <DemoScoreRing
              score={45}
              label="Schema"
              color="oklch(0.65 0.22 27)"
            />
            <DemoScoreRing
              score={69}
              label="Platform"
              color="oklch(0.82 0.17 85)"
            />
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="mx-auto max-w-6xl px-6 pb-24">
        <h2 className="font-heading text-3xl font-semibold tracking-tight text-center mb-12">
          Built for the AI search era
        </h2>
        <div className="grid gap-4 md:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="rounded-lg border border-border bg-card p-6"
            >
              <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-md bg-primary/10">
                <Icon className="h-5 w-5 text-primary" />
              </div>
              <h3 className="font-heading font-semibold mb-2">{title}</h3>
              <p className="text-sm text-muted-foreground leading-relaxed">
                {desc}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* CTA */}
      <section className="mx-auto max-w-6xl px-6 pb-24">
        <div className="rounded-xl border border-primary/20 bg-primary/5 p-12 text-center">
          <h2 className="font-heading text-3xl font-semibold tracking-tight mb-3">
            Ready to see how AI sees you?
          </h2>
          <p className="text-muted-foreground mb-6">
            Free plan includes 3 audits per month. No credit card required.
          </p>
          <Link href="/sign-up">
            <Button size="lg" className="gap-2 px-8">
              <Zap className="h-4 w-4" />
              Get started free
            </Button>
          </Link>
        </div>
      </section>
    </div>
  );
}
