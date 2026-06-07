"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Boxes, Gauge, PackageCheck, Truck } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/utils";

export default function DashboardPage() {
  const { data, isLoading } = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });

  if (isLoading) {
    return <div className="text-sm text-muted-foreground">正在读取装箱工作台...</div>;
  }

  const stats = [
    { label: "总方案数", value: data?.total_plans ?? 0, icon: Boxes },
    { label: "今日装箱", value: data?.today_plans ?? 0, icon: Truck },
    { label: "平均装载率", value: `${formatNumber(data?.average_utilization ?? 0)}%`, icon: Gauge },
    { label: "柜型覆盖", value: data?.container_stats.length ?? 0, icon: PackageCheck }
  ];

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 rounded-lg border bg-card/80 p-5 shadow-soft backdrop-blur md:flex-row md:items-center">
        <div>
          <h1 className="text-2xl font-semibold">装箱运营 Dashboard</h1>
          <p className="mt-1 text-sm text-muted-foreground">查看方案产出、柜型分布和最近需要复核的装载结果。</p>
        </div>
        <Link href="/packing/new">
          <Button>
            新建装箱
            <ArrowRight className="h-4 w-4" />
          </Button>
        </Link>
      </section>

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {stats.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.label}>
              <CardContent className="flex items-center justify-between">
                <div>
                  <div className="text-xs text-muted-foreground">{item.label}</div>
                  <div className="mt-2 text-2xl font-semibold">{item.value}</div>
                </div>
                <div className="grid h-10 w-10 place-items-center rounded bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" />
                </div>
              </CardContent>
            </Card>
          );
        })}
      </section>

      <section className="grid gap-4 xl:grid-cols-[1.2fr_0.8fr]">
        <Card>
          <CardHeader>
            <CardTitle>最近方案</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {(data?.recent_plans ?? []).length === 0 && <div className="text-sm text-muted-foreground">暂无方案，先创建一个装箱任务。</div>}
            {data?.recent_plans.map((plan) => (
              <Link key={plan.id} href={`/packing/${plan.id}`} className="grid grid-cols-[1fr_auto] items-center rounded-md border p-3 hover:bg-muted">
                <div>
                  <div className="text-sm font-medium">{plan.name}</div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    {plan.container} · {formatNumber(plan.totalWeight)} kg
                  </div>
                </div>
                <div className="text-right text-sm font-semibold">{formatNumber(plan.utilization)}%</div>
              </Link>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>柜型统计</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data?.container_stats.map((row) => (
              <div key={row.code} className="flex items-center gap-3">
                <div className="w-16 text-sm font-medium">{row.code}</div>
                <div className="h-2 flex-1 overflow-hidden rounded bg-muted">
                  <div className="h-full rounded bg-primary" style={{ width: `${Math.max(8, row.count * 18)}%` }} />
                </div>
                <div className="w-8 text-right text-sm text-muted-foreground">{row.count}</div>
              </div>
            ))}
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
