"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Download, FileSpreadsheet, Loader2, UploadCloud, Wand2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { api } from "@/lib/api";
import type { CargoItem, Container, PackingSettings } from "@/types/domain";

type FormValues = {
  name: string;
  container_code: string;
  allow_rotation: boolean;
  allow_stacking: boolean;
  allow_parallel: boolean;
  max_parallel_count: number;
  safety_margin_mm: number;
  priority_mode: string;
};

type SavedPreference = Partial<FormValues> & {
  container_codes?: string[];
  basic_open?: boolean;
};

const preferenceKey = "packing:new:last-preference";

const sampleItems: CargoItem[] = [
  { sku: "SKU001", name: "蓝牙音箱外箱", length: 600, width: 400, height: 350, weight: 18, quantity: 24, can_rotate: true, stackable: true, priority: 5, color: "#2563eb" },
  { sku: "SKU002", name: "显示器纸箱", length: 720, width: 180, height: 520, weight: 12, quantity: 36, can_rotate: true, stackable: true, priority: 4, color: "#16a34a" },
  { sku: "SKU003", name: "易碎设备箱", length: 900, width: 600, height: 500, weight: 48, quantity: 8, can_rotate: false, stackable: false, priority: 8, color: "#dc2626" }
];

function defaultName() {
  return `装箱方案-${new Date().toLocaleDateString()}`;
}

function buildDefaults(settings?: PackingSettings): FormValues {
  return {
    name: defaultName(),
    container_code: settings?.default_container_codes?.[0] ?? "40HQ",
    allow_rotation: settings?.allow_rotation ?? true,
    allow_stacking: settings?.allow_stacking ?? true,
    allow_parallel: settings?.allow_parallel ?? true,
    max_parallel_count: settings?.max_parallel_count ?? 2,
    safety_margin_mm: settings?.safety_margin_mm ?? 75,
    priority_mode: settings?.priority_mode ?? "priority"
  };
}

function readSavedPreference(): SavedPreference | null {
  try {
    const raw = window.localStorage.getItem(preferenceKey);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function sortContainers(containers: Container[], settings?: PackingSettings) {
  const priority = settings?.container_priority ?? [];
  return [...containers].sort((a, b) => {
    const ai = priority.includes(a.code) ? priority.indexOf(a.code) : priority.length;
    const bi = priority.includes(b.code) ? priority.indexOf(b.code) : priority.length;
    return ai - bi || a.code.localeCompare(b.code);
  });
}

export default function NewPackingPage() {
  const router = useRouter();
  const [items, setItems] = useState<CargoItem[]>(sampleItems);
  const [errors, setErrors] = useState<string[]>([]);
  const [uploadId, setUploadId] = useState<string>();
  const [isGenerating, setIsGenerating] = useState(false);
  const [containerCodes, setContainerCodes] = useState<string[]>([]);
  const [basicOpen, setBasicOpen] = useState(false);
  const [initialized, setInitialized] = useState(false);

  const { data: containers = [] } = useQuery({ queryKey: ["containers"], queryFn: api.containers });
  const { data: settings } = useQuery({ queryKey: ["packing-settings"], queryFn: api.packingSettings });
  const { register, handleSubmit, setValue, reset, watch } = useForm<FormValues>({
    defaultValues: buildDefaults()
  });
  const values = watch();

  const orderedContainers = useMemo(() => sortContainers(containers, settings), [containers, settings]);

  useEffect(() => {
    if (!settings || !containers.length || initialized) return;
    const saved = readSavedPreference();
    const base = buildDefaults(settings);
    reset(base);

    const available = new Set(containers.map((container) => container.code));
    const configuredCodes = settings.default_container_codes.length ? settings.default_container_codes : orderedContainers.map((container) => container.code);
    const nextCodes = configuredCodes.filter((code) => available.has(code));
    setContainerCodes(nextCodes.length ? nextCodes : orderedContainers.slice(0, 1).map((container) => container.code));
    setBasicOpen(saved?.basic_open ?? !settings.collapse_basic_info);
    setInitialized(true);
  }, [containers, initialized, orderedContainers, reset, settings]);

  const uploadMutation = useMutation({
    mutationFn: api.upload,
    onSuccess: (preview) => {
      setItems(preview.items);
      setErrors(preview.errors);
      setUploadId(preview.upload_id ?? undefined);
    },
    onError: (err) => setErrors([err.message])
  });

  const generateMutation = useMutation({
    mutationFn: api.generate,
    onSuccess: (plan) => router.push(`/packing/${plan.id}`),
    onError: () => setIsGenerating(false)
  });

  const totals = useMemo(() => {
    return items.reduce(
      (acc, item) => {
        acc.quantity += item.quantity;
        acc.weight += item.weight * item.quantity;
        acc.cbm += (item.length * item.width * item.height * item.quantity) / 1_000_000_000;
        return acc;
      },
      { quantity: 0, weight: 0, cbm: 0 }
    );
  }, [items]);

  const preferenceSummary = [
    containerCodes.join(" / ") || "未选择箱型",
    values.allow_rotation ? "可旋转" : "不可旋转",
    values.allow_stacking ? "可叠放" : "不可叠放",
    values.allow_parallel ? `并排 ${values.max_parallel_count || 1} 个` : "不并排",
    `余量 ${values.safety_margin_mm || 0}mm`
  ].join(" · ");

  const savePreference = (nextValues: FormValues, open = basicOpen) => {
    window.localStorage.setItem(
      preferenceKey,
      JSON.stringify({
        ...nextValues,
        container_codes: containerCodes,
        basic_open: open
      })
    );
  };

  const setOpen = (open: boolean) => {
    setBasicOpen(open);
    savePreference(values, open);
  };

  const onFile = (file?: File) => {
    if (!file) return;
    const planName = file.name.replace(/\.(xlsx|xls)$/i, "");
    setValue("name", planName, { shouldDirty: true });
    setErrors([]);
    uploadMutation.mutate(file);
  };

  const onSubmit = (formValues: FormValues) => {
    const selected = containerCodes.length ? containerCodes : [formValues.container_code];
    savePreference(formValues);
    setIsGenerating(true);
    generateMutation.mutate({
      ...formValues,
      container_code: selected[0] ?? formValues.container_code,
      container_codes: selected,
      upload_id: uploadId,
      max_parallel_count: Number(formValues.max_parallel_count),
      safety_margin_mm: Number(formValues.safety_margin_mm),
      items,
      strategy: "laff"
    });
  };

  const toggleContainer = (code: string) => {
    setContainerCodes((current) => {
      if (current.includes(code)) {
        const next = current.filter((item) => item !== code);
        return next.length ? next : current;
      }
      return [...current, code];
    });
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="grid gap-4 xl:grid-cols-[0.78fr_1.22fr]">
      <section className="space-y-4">
        <div>
          <h1 className="text-2xl font-semibold">新建装箱</h1>
          <p className="mt-1 text-sm text-muted-foreground">上传装箱明细，系统会按 LAFF 规则生成可调整的 3D 装载方案。</p>
        </div>

        <Card>
          <CardHeader className="items-center">
            <div>
              <CardTitle>基础信息</CardTitle>
              <div className="mt-1 text-xs text-muted-foreground">{preferenceSummary}</div>
            </div>
            <Button type="button" variant="ghost" size="sm" onClick={() => setOpen(!basicOpen)}>
              {basicOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              {basicOpen ? "收起" : "展开"}
            </Button>
          </CardHeader>
          {basicOpen && (
            <CardContent className="grid gap-3">
              <label className="space-y-1 text-sm">
                <span className="font-medium">方案名称</span>
                <Input {...register("name", { required: true })} />
              </label>
              <div className="space-y-2 text-sm">
                <span className="font-medium">可用箱型，可混选</span>
                <div className="grid grid-cols-2 gap-2">
                  {orderedContainers.map((container) => (
                    <label key={container.code} className="flex items-center gap-2 rounded-md border p-2">
                      <input type="checkbox" checked={containerCodes.includes(container.code)} onChange={() => toggleContainer(container.code)} />
                      <span>{container.code}</span>
                    </label>
                  ))}
                </div>
                <div className="text-xs text-muted-foreground">选择顺序来自后台箱型优先级，LAFF 会优先尝试靠前箱型。</div>
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                <label className="flex items-center gap-2 rounded-md border p-2 text-sm">
                  <input type="checkbox" {...register("allow_rotation")} />
                  允许旋转
                </label>
                <label className="flex items-center gap-2 rounded-md border p-2 text-sm">
                  <input type="checkbox" {...register("allow_stacking")} />
                  允许叠放
                </label>
                <label className="flex items-center gap-2 rounded-md border p-2 text-sm">
                  <input type="checkbox" {...register("allow_parallel")} />
                  允许并排
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">并排数量</span>
                  <Input type="number" min={1} max={8} {...register("max_parallel_count", { valueAsNumber: true })} />
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">安全余量 mm</span>
                  <Input type="number" min={0} max={300} {...register("safety_margin_mm", { valueAsNumber: true })} />
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">排序策略</span>
                  <Select {...register("priority_mode")}>
                    <option value="priority">优先级 + 底面积</option>
                    <option value="length">长度优先</option>
                    <option value="weight">重量优先</option>
                    <option value="volume">体积优先</option>
                  </Select>
                </label>
              </div>
            </CardContent>
          )}
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Excel 导入</CardTitle>
            <a href={api.templateUrl()} className="inline-flex items-center gap-2 text-sm text-primary">
              <Download className="h-4 w-4" />
              下载模板
            </a>
          </CardHeader>
          <CardContent>
            <label
              className="flex min-h-36 cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed bg-muted/40 p-5 text-center transition hover:bg-muted"
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => {
                event.preventDefault();
                onFile(event.dataTransfer.files?.[0]);
              }}
            >
              <UploadCloud className="h-9 w-9 text-primary" />
              <span className="mt-3 text-sm font-medium">拖拽 Excel 到这里，或点击选择文件</span>
              <span className="mt-1 text-xs text-muted-foreground">支持 SKU、名称、长宽高、重量、数量字段自动识别</span>
              <input type="file" accept=".xlsx,.xls" className="hidden" onChange={(event) => onFile(event.target.files?.[0])} />
            </label>
            {uploadMutation.isPending && <div className="mt-3 text-sm text-muted-foreground">正在解析 Excel...</div>}
            {errors.length > 0 && (
              <div className="mt-3 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-200">
                {errors.slice(0, 4).map((error) => (
                  <div key={error}>{error}</div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </section>

      <section className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle>货物预览</CardTitle>
            <div className="text-xs text-muted-foreground">
              {totals.quantity} 件 · {totals.weight.toFixed(1)} kg · {totals.cbm.toFixed(2)} CBM
            </div>
          </CardHeader>
          <CardContent>
            <div className="max-h-[560px] overflow-auto rounded-md border">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-muted text-xs text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 text-left">货物名称</th>
                    <th className="px-3 py-2 text-left">尺寸 mm</th>
                    <th className="px-3 py-2 text-right">重量</th>
                    <th className="px-3 py-2 text-right">数量</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr key={item.sku} className="border-t">
                      <td className="px-3 py-2">
                        <div className="flex items-center gap-2">
                          <span className="h-3 w-3 rounded" style={{ background: item.color }} />
                          <span className="font-medium">{item.name}</span>
                        </div>
                        <div className="text-xs text-muted-foreground">{item.sku}</div>
                      </td>
                      <td className="px-3 py-2 text-muted-foreground">{item.length} x {item.width} x {item.height}</td>
                      <td className="px-3 py-2 text-right">{item.weight}</td>
                      <td className="px-3 py-2 text-right">{item.quantity}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setItems(sampleItems)}>
                <FileSpreadsheet className="h-4 w-4" />
                示例数据
              </Button>
              <Button type="submit" disabled={items.length === 0 || isGenerating || generateMutation.isPending}>
                {isGenerating || generateMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Wand2 className="h-4 w-4" />}
                {isGenerating || generateMutation.isPending ? "正在生成方案..." : "自动装箱"}
              </Button>
            </div>
            {(isGenerating || generateMutation.isPending) && (
              <div className="mt-3 rounded-md border border-blue-200 bg-blue-50 p-3 text-sm text-blue-700 dark:border-blue-900 dark:bg-blue-950/30 dark:text-blue-200">
                正在计算装箱方案，完成后会自动跳转到 3D 预览页。
              </div>
            )}
            {generateMutation.error && <div className="mt-3 text-sm text-red-600">{generateMutation.error.message}</div>}
          </CardContent>
        </Card>
      </section>
    </form>
  );
}
