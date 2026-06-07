"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileDown, Play, RefreshCcw, RotateCcw, Save, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { CargoList } from "@/components/packing/cargo-list";
import { PackingScene } from "@/components/packing/packing-scene";
import { StatsPanel } from "@/components/packing/stats-panel";
import { PackingTimeline } from "@/components/packing/timeline";
import { api } from "@/lib/api";
import { usePackingStore } from "@/store/packing-store";
import type { Container, ContainerLoad, Placement } from "@/types/domain";

export default function PackingDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const queryClient = useQueryClient();
  const [toast, setToast] = useState<string>();
  const [selectedLoadKey, setSelectedLoadKey] = useState<string>();
  const [interactionMode, setInteractionMode] = useState<"orbit" | "drag">("orbit");
  const { data, isLoading, refetch } = useQuery({ queryKey: ["plan", id], queryFn: () => api.plan(id), enabled: Boolean(id) });
  const { data: containers = [] } = useQuery({ queryKey: ["containers"], queryFn: api.containers });
  const {
    setPlan,
    localPlacements,
    animationStep,
    setAnimationStep,
    setAnimating,
    isAnimating,
    resetAnimation,
    selectedInstanceId,
    select,
    updateLocalPlacement
  } = usePackingStore();

  useEffect(() => {
    if (data) {
      setPlan(data);
      setSelectedLoadKey((current) => current ?? data.meta.loads?.[0]?.key);
    }
  }, [data, setPlan]);

  useEffect(() => {
    if (!isAnimating || !data) return;
    setAnimationStep(0);
    let step = 0;
    const timer = window.setInterval(() => {
      step += 1;
      setAnimationStep(step);
      if (step >= data.placements.length) {
        window.clearInterval(timer);
        setAnimating(false);
      }
    }, 180);
    return () => window.clearInterval(timer);
  }, [isAnimating, data, setAnimationStep, setAnimating]);

  const updateMutation = useMutation({
    mutationFn: (placement: Placement) =>
      api.updatePlacement(id, {
        instance_id: placement.instance_id,
        x: placement.x,
        y: placement.y,
        z: placement.z,
        rotation: placement.rotation,
        locked: placement.locked
      }),
    onSuccess: (plan) => {
      setToast("位置已保存");
      setPlan(plan);
      queryClient.setQueryData(["plan", id], plan);
    },
    onError: (err) => {
      setToast(err.message);
      refetch();
    }
  });

  const moveMutation = useMutation({
    mutationFn: (payload: { instance_id: string; target_load_key?: string; target_container_code?: string; create_new_load?: boolean }) =>
      api.movePlacement(id, payload),
    onSuccess: (plan) => {
      setToast("货物已转移到目标箱");
      setPlan(plan);
      queryClient.setQueryData(["plan", id], plan);
      const movedLoad = plan.meta.loads?.find((load) => load.placementIds.includes(moveMutation.variables?.instance_id ?? ""));
      if (movedLoad) setSelectedLoadKey(movedLoad.key);
    },
    onError: (err) => {
      setToast(err.message);
      refetch();
    }
  });

  const loads = data?.meta.loads ?? [];
  const selectedLoad = loads.find((load) => load.key === selectedLoadKey) ?? loads[0];
  const sortedPlacements = useMemo(() => {
    const all = [...localPlacements].sort((a, b) => a.step - b.step);
    if (!selectedLoad) return all;
    const ids = new Set(selectedLoad.placementIds);
    return all.filter((placement) => ids.has(placement.instance_id));
  }, [localPlacements, selectedLoad]);

  if (isLoading || !data) {
    return <div className="text-sm text-muted-foreground">姝ｅ湪鎵撳紑 3D 瑁呯鏂规...</div>;
  }

  const activeContainer = selectedLoad
    ? {
        id: selectedLoad.key,
        code: selectedLoad.code,
        name: selectedLoad.name,
        length: selectedLoad.length,
        width: selectedLoad.width,
        height: selectedLoad.height,
        max_weight: selectedLoad.maxWeight,
        tare_weight: 0,
        outer_length: selectedLoad.length,
        outer_width: selectedLoad.width,
        outer_height: selectedLoad.height,
        limit_length_remark: "",
        limit_width_remark: "",
        limit_height_remark: "",
        remark: "",
        is_active: true
      }
    : data.container;

  return (
    <div className="space-y-4">
      <div className="flex flex-col justify-between gap-3 rounded-lg border bg-card p-3 shadow-soft xl:flex-row xl:items-center">
        <div>
          <h1 className="text-xl font-semibold">{data.name}</h1>
          <div className="mt-1 text-xs text-muted-foreground">
            {data.container.code} · 版本 {data.version} · {data.status}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {loads.length > 0 && (
            <select
              value={selectedLoad?.key}
              onChange={(event) => setSelectedLoadKey(event.target.value)}
              className="h-10 rounded-md border bg-background px-3 text-sm"
            >
              {loads.map((load) => (
                <option key={load.key} value={load.key}>
                  {load.key} · {load.utilization}%
                </option>
              ))}
            </select>
          )}
          <Button type="button" variant="secondary" onClick={() => refetch()}>
            <RefreshCcw className="h-4 w-4" />
            刷新
          </Button>
          <Link href="/packing/new">
            <Button type="button" variant="secondary">
              <Upload className="h-4 w-4" />
              导入
            </Button>
          </Link>
          <a href={api.exportUrl(data.id, "excel")}>
            <Button type="button" variant="secondary">
              <Download className="h-4 w-4" />
              Excel
            </Button>
          </a>
          <a href={api.exportUrl(data.id, "pdf")}>
            <Button type="button" variant="secondary">
              <FileDown className="h-4 w-4" />
              PDF
            </Button>
          </a>
          <Button type="button" variant="secondary" onClick={resetAnimation}>
            <RotateCcw className="h-4 w-4" />
            全部显示
          </Button>
          <Button type="button" variant={interactionMode === "orbit" ? "primary" : "secondary"} onClick={() => setInteractionMode("orbit")}>
            旋转视角
          </Button>
          <Button type="button" variant={interactionMode === "drag" ? "primary" : "secondary"} onClick={() => setInteractionMode("drag")}>
            拖拽箱子
          </Button>
          <Button type="button" onClick={() => setAnimating(true)}>
            <Play className="h-4 w-4" />
            播放动画
          </Button>
          <Button type="button" variant="secondary" disabled={updateMutation.isPending}>
            <Save className="h-4 w-4" />
            保存方案
          </Button>
        </div>
      </div>

      {toast && (
        <button type="button" onClick={() => setToast(undefined)} className="w-full rounded-md border bg-card p-2 text-left text-sm text-muted-foreground">
          {toast}
        </button>
      )}

      <div className="grid min-h-[640px] gap-4 xl:grid-cols-[280px_minmax(0,1fr)_320px]">
        <CargoList items={data.cargo_items} placements={sortedPlacements} />
        <div className="space-y-3">
          <PackingScene
            container={activeContainer}
            placements={sortedPlacements}
            animationStep={animationStep}
            interactionMode={interactionMode}
            onCommit={(placement) => updateMutation.mutate(placement)}
          />
          <PackingTimeline placements={sortedPlacements} currentStep={animationStep} onStep={setAnimationStep} />
        </div>
        <div className="space-y-3">
          <StatsPanel plan={{ ...data, container: activeContainer, placements: sortedPlacements, utilization: selectedLoad?.utilization ?? data.utilization, total_weight: selectedLoad?.totalWeight ?? data.total_weight }} />
          <PlacementEditor
            placements={localPlacements}
            visiblePlacements={sortedPlacements}
            loads={loads}
            containers={containers}
            selectedInstanceId={selectedInstanceId}
            onSelect={select}
            onLocalChange={updateLocalPlacement}
            onSave={(placement) => updateMutation.mutate(placement)}
            onMove={(payload) => moveMutation.mutate(payload)}
          />
        </div>
      </div>
    </div>
  );
}

function PlacementEditor({
  placements,
  visiblePlacements,
  loads,
  containers,
  selectedInstanceId,
  onSelect,
  onLocalChange,
  onSave,
  onMove
}: {
  placements: Placement[];
  visiblePlacements: Placement[];
  loads: ContainerLoad[];
  containers: Container[];
  selectedInstanceId?: string;
  onSelect: (id?: string) => void;
  onLocalChange: (placement: Placement) => void;
  onSave: (placement: Placement) => void;
  onMove: (payload: { instance_id: string; target_load_key?: string; target_container_code?: string; create_new_load?: boolean }) => void;
}) {
  const selected = placements.find((placement) => placement.instance_id === selectedInstanceId) ?? visiblePlacements[0] ?? placements[0];
  const [targetLoadKey, setTargetLoadKey] = useState("");
  const [newContainerCode, setNewContainerCode] = useState("");
  if (!selected) return null;

  const patch = (changes: Partial<Placement>) => {
    onLocalChange({ ...selected, ...changes });
  };

  return (
    <div className="rounded-lg border bg-card p-4">
      <div className="mb-3 text-sm font-semibold">人工修改方案</div>
      <label className="mb-3 block space-y-1 text-sm">
        <span className="text-xs text-muted-foreground">当前货物</span>
        <select
          value={selected.instance_id}
          onChange={(event) => onSelect(event.target.value)}
          className="h-10 w-full rounded-md border bg-background px-3 text-sm"
        >
          {placements.map((placement) => (
            <option key={placement.instance_id} value={placement.instance_id}>
              {placement.step}. {placement.instance_id} · {placement.notes.split("load=")[1] ?? ""}
            </option>
          ))}
        </select>
      </label>

      <div className="mb-3 rounded-md border p-3">
        <div className="mb-2 text-xs font-medium text-muted-foreground">转移到其他箱</div>
        <label className="mb-2 block space-y-1 text-xs text-muted-foreground">
          目标已有箱
          <select
            value={targetLoadKey}
            onChange={(event) => setTargetLoadKey(event.target.value)}
            className="h-9 w-full rounded-md border bg-background px-2 text-sm"
          >
            <option value="">选择已有箱</option>
            {loads.map((load) => (
              <option key={load.key} value={load.key}>
                {load.key} · {load.utilization}%
              </option>
            ))}
          </select>
        </label>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          className="w-full"
          disabled={!targetLoadKey}
          onClick={() => onMove({ instance_id: selected.instance_id, target_load_key: targetLoadKey })}
        >
          转移到选中箱
        </Button>
        <div className="mt-3 grid grid-cols-[1fr_auto] gap-2">
          <select
            value={newContainerCode}
            onChange={(event) => setNewContainerCode(event.target.value)}
            className="h-9 rounded-md border bg-background px-2 text-sm"
          >
            <option value="">新箱型</option>
            {containers.map((container) => (
              <option key={container.code} value={container.code}>
                {container.code}
              </option>
            ))}
          </select>
          <Button
            type="button"
            size="sm"
            disabled={!newContainerCode}
            onClick={() => onMove({ instance_id: selected.instance_id, target_container_code: newContainerCode, create_new_load: true })}
          >
            新开箱
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2">
        <label className="space-y-1 text-xs text-muted-foreground">
          X
          <Input type="number" value={Math.round(selected.x)} onChange={(event) => patch({ x: Number(event.target.value) })} />
        </label>
        <label className="space-y-1 text-xs text-muted-foreground">
          Y
          <Input type="number" value={Math.round(selected.y)} onChange={(event) => patch({ y: Number(event.target.value) })} />
        </label>
        <label className="space-y-1 text-xs text-muted-foreground">
          Z
          <Input type="number" value={Math.round(selected.z)} onChange={(event) => patch({ z: Number(event.target.value) })} />
        </label>
      </div>
      <div className="mt-3 grid grid-cols-2 gap-2">
        <label className="space-y-1 text-xs text-muted-foreground">
          旋转
          <Input type="number" step={90} value={selected.rotation} onChange={(event) => patch({ rotation: Number(event.target.value) })} />
        </label>
        <label className="flex items-end gap-2 rounded-md border p-2 text-sm">
          <input type="checkbox" checked={selected.locked} onChange={(event) => patch({ locked: event.target.checked })} />
          锁定位置
        </label>
      </div>
      <Button type="button" className="mt-3 w-full" onClick={() => onSave(selected)}>
        保存坐标修改
      </Button>
    </div>
  );
}
