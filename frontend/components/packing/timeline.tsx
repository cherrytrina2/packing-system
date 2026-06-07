"use client";

import type { Placement } from "@/types/domain";
import { cn } from "@/lib/utils";

export function PackingTimeline({
  placements,
  currentStep,
  onStep
}: {
  placements: Placement[];
  currentStep: number;
  onStep: (step: number) => void;
}) {
  return (
    <div className="rounded-lg border bg-card p-3">
      <div className="mb-3 flex items-center justify-between">
        <div className="text-sm font-semibold">装箱步骤时间轴</div>
        <div className="text-xs text-muted-foreground">{Math.min(currentStep, placements.length)} / {placements.length}</div>
      </div>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {placements.map((placement) => (
          <button
            type="button"
            key={placement.instance_id}
            onClick={() => onStep(placement.step)}
            className={cn(
              "min-w-28 rounded-md border p-2 text-left text-xs transition",
              placement.step <= currentStep ? "bg-primary text-primary-foreground" : "bg-background text-muted-foreground hover:bg-muted"
            )}
          >
            <div className="font-semibold">#{placement.step} {placement.sku}</div>
            <div className="mt-1 opacity-80">{placement.instance_id}</div>
          </button>
        ))}
      </div>
    </div>
  );
}
