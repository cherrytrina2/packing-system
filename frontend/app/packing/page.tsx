"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, FileText } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/utils";

export default function PlansPage() {
  const { data, isLoading } = useQuery({ queryKey: ["plans"], queryFn: api.plans });

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">历史方案</h1>
        <p className="mt-1 text-sm text-muted-foreground">复制、复核和导出已生成的装箱结果。</p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>方案列表</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {isLoading && <div className="text-sm text-muted-foreground">正在加载...</div>}
          {data?.map((plan) => (
            <Link key={plan.id} href={`/packing/${plan.id}`} className="grid gap-3 rounded-md border p-3 hover:bg-muted md:grid-cols-[1.4fr_0.8fr_0.7fr_0.4fr] md:items-center">
              <div className="flex items-center gap-3">
                <div className="grid h-9 w-9 place-items-center rounded bg-primary/10 text-primary">
                  <FileText className="h-4 w-4" />
                </div>
                <div>
                  <div className="text-sm font-medium">{plan.name}</div>
                  <div className="text-xs text-muted-foreground">版本 {plan.version} · {new Date(plan.created_at).toLocaleString()}</div>
                </div>
              </div>
              <Badge className="w-fit bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200">{plan.container.code}</Badge>
              <div className="text-sm">
                装载率 <span className="font-semibold">{formatNumber(plan.utilization)}%</span>
              </div>
              <ArrowRight className="h-4 w-4 justify-self-end text-muted-foreground" />
            </Link>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
