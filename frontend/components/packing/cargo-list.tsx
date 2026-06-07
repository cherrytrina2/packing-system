"use client";

import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Input } from "@/components/ui/input";
import type { CargoItem, Placement } from "@/types/domain";
import { usePackingStore } from "@/store/packing-store";

export function CargoList({ items, placements }: { items: CargoItem[]; placements: Placement[] }) {
  const [query, setQuery] = useState("");
  const select = usePackingStore((state) => state.select);
  const loadedCount = useMemo(() => {
    const map = new Map<string, number>();
    for (const p of placements) map.set(p.sku, (map.get(p.sku) ?? 0) + 1);
    return map;
  }, [placements]);
  const filtered = items.filter((item) => `${item.sku} ${item.name}`.toLowerCase().includes(query.toLowerCase()));

  return (
    <div className="flex h-full flex-col rounded-lg border bg-card">
      <div className="border-b p-3">
        <div className="mb-2 text-sm font-semibold">货物列表</div>
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input className="pl-9" placeholder="搜索 SKU / 名称" value={query} onChange={(event) => setQuery(event.target.value)} />
        </div>
      </div>
      <div className="flex-1 overflow-auto p-2">
        {filtered.map((item) => {
          const loaded = loadedCount.get(item.sku) ?? 0;
          return (
            <button
              key={item.sku}
              type="button"
              onClick={() => {
                const first = placements.find((p) => p.sku === item.sku);
                select(first?.instance_id);
              }}
              className="mb-2 w-full rounded-md border p-3 text-left transition hover:bg-muted"
            >
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <span className="h-3 w-3 rounded" style={{ background: item.color }} />
                  <span className="text-sm font-semibold">{item.sku}</span>
                </div>
                <span className="text-xs text-muted-foreground">{loaded}/{item.quantity}</span>
              </div>
              <div className="mt-1 text-xs text-muted-foreground">{item.length} x {item.width} x {item.height} mm</div>
              <div className="mt-1 text-xs text-muted-foreground">{item.weight} kg · 优先级 {item.priority}</div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
