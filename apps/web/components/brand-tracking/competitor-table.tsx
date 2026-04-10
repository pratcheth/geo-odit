"use client";

import { cn } from "@/lib/utils";
import { PLATFORM_LABELS } from "@/lib/constants";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { PlatformBreakdown } from "@/lib/types";

function sovColor(sov: number): string {
  if (sov >= 60) return "text-green-600 dark:text-green-400";
  if (sov >= 30) return "text-amber-600 dark:text-amber-400";
  return "text-red-600 dark:text-red-400";
}

interface CompetitorTableProps {
  brandName: string;
  brandSov: number;
  competitorSov: Record<string, number>;
  byPlatform: Record<string, PlatformBreakdown>;
}

export function CompetitorTable({
  brandName,
  brandSov,
  competitorSov,
  byPlatform,
}: CompetitorTableProps) {
  const platforms = Object.keys(byPlatform);
  const competitors = Object.entries(competitorSov)
    .sort(([, a], [, b]) => b - a)
    .slice(0, 10);

  if (competitors.length === 0) return null;

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="text-xs">Brand</TableHead>
          <TableHead className="text-xs text-right">Overall SoV</TableHead>
          {platforms.map((p) => (
            <TableHead key={p} className="text-xs text-right">
              {PLATFORM_LABELS[p] ?? p}
            </TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {/* Brand's own row — highlighted */}
        <TableRow className="bg-primary/[0.04] font-medium">
          <TableCell className="text-xs">{brandName}</TableCell>
          <TableCell className={cn("text-xs text-right font-mono tabular-nums", sovColor(brandSov))}>
            {brandSov.toFixed(0)}%
          </TableCell>
          {platforms.map((p) => {
            const sov = byPlatform[p]?.sov ?? 0;
            return (
              <TableCell key={p} className={cn("text-xs text-right font-mono tabular-nums", sovColor(sov))}>
                {sov.toFixed(0)}%
              </TableCell>
            );
          })}
        </TableRow>
        {/* Competitor rows */}
        {competitors.map(([name, sov]) => (
          <TableRow key={name}>
            <TableCell className="text-xs text-muted-foreground">{name}</TableCell>
            <TableCell className={cn("text-xs text-right font-mono tabular-nums", sovColor(sov))}>
              {sov.toFixed(0)}%
            </TableCell>
            {platforms.map((p) => (
              <TableCell key={p} className="text-xs text-right font-mono tabular-nums text-muted-foreground">
                —
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
