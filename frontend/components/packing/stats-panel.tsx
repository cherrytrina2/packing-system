"use client";

import { AlertTriangle, Box, Gauge, Scale, Warehouse } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { PackingPlan } from "@/types/domain";
import { formatNumber } from "@/lib/utils";

export function StatsPanel({ plan }: { plan: PackingPlan }) {
  const overWeight = plan.total_weight > plan.container.max_weight;
  const stats = [
    { label: "装载率", value: `${formatNumber(plan.utilization)}%`, icon: Gauge },
    { label: "总重量", value: `${formatNumber(plan.total_weight)} kg`, icon: Scale },
    { label: "剩余空间", value: `${formatNumber(plan.meta.remainingVolumeCbm ?? 0, 2)} CBM`, icon: Warehouse },
    { label: "箱体数量", value: plan.placements.length, icon: Box }
  ];
  return (
    <div className="space-y-3">
      <Card>
        <CardHeader>
          <CardTitle>属性与统计</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="rounded-md border bg-muted/40 p-3">
            <div className="text-xs text-muted-foreground">当前柜型</div>
            <div className="mt-1 text-sm font-semibold">{plan.container.code} · {plan.container.name}</div>
            <div className="mt-1 text-xs text-muted-foreground">{plan.container.length} x {plan.container.width} x {plan.container.height} mm</div>
          </div>
          {stats.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.label} className="flex items-center justify-between rounded-md border p-3">
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </div>
                <div className="text-sm font-semibold">{item.value}</div>
              </div>
            );
          })}
          {overWeight && (
            <div className="flex gap-2 rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-200">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              超过最大载重 {formatNumber(plan.container.max_weight)} kg
            </div>
          )}
          {(plan.meta.warnings ?? []).map((warning) => (
            <div key={warning} className="flex gap-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              {warning}
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
