import Link from "next/link";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";

export default function NotFound() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background dot-grid">
      <div className="text-center space-y-4 max-w-md px-6">
        <p className="font-mono text-6xl font-bold text-muted-foreground/20">404</p>
        <h2 className="font-heading text-xl font-semibold">Page not found</h2>
        <p className="text-sm text-muted-foreground">The page you&apos;re looking for doesn&apos;t exist or has been moved.</p>
        <Link href="/dashboard">
          <Button size="sm" className="gap-2">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to dashboard
          </Button>
        </Link>
      </div>
    </div>
  );
}
