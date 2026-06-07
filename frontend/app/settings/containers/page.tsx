"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Save } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { api } from "@/lib/api";
import type { Container, PackingSettings } from "@/types/domain";

const numericFields: Array<keyof Container> = [
  "length",
  "width",
  "height",
  "outer_length",
  "outer_width",
  "outer_height",
  "tare_weight",
  "max_weight"
];

const defaultSettings: PackingSettings = {
  id: "default",
  default_container_codes: [],
  container_priority: [],
  allow_rotation: true,
  allow_stacking: true,
  allow_parallel: true,
  max_parallel_count: 2,
  safety_margin_mm: 75,
  priority_mode: "priority",
  collapse_basic_info: true
};

export default function ContainerSettingsPage() {
  const queryClient = useQueryClient();
  const { data: containers = [], isLoading } = useQuery({ queryKey: ["admin-containers"], queryFn: api.adminContainers });
  const { data: remoteSettings } = useQuery({ queryKey: ["packing-settings"], queryFn: api.packingSettings });
  const [settings, setSettings] = useState<PackingSettings>(defaultSettings);

  useEffect(() => {
    if (remoteSettings) {
      setSettings(remoteSettings);
    }
  }, [remoteSettings]);

  useEffect(() => {
    if (!remoteSettings && containers.length) {
      const codes = containers.filter((container) => container.is_active).map((container) => container.code);
      setSettings((current) => ({
        ...current,
        default_container_codes: current.default_container_codes.length ? current.default_container_codes : codes,
        container_priority: current.container_priority.length ? current.container_priority : codes
      }));
    }
  }, [containers, remoteSettings]);

  const containerMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<Container> }) => api.updateContainer(id, payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-containers"] })
  });
  const settingsMutation = useMutation({
    mutationFn: api.updatePackingSettings,
    onSuccess: (value) => {
      setSettings(value);
      queryClient.invalidateQueries({ queryKey: ["packing-settings"] });
    }
  });

  const priorityContainers = useMemo(() => {
    const byCode = new Map(containers.map((container) => [container.code, container]));
    const ordered = settings.container_priority.map((code) => byCode.get(code)).filter(Boolean) as Container[];
    const rest = containers.filter((container) => !settings.container_priority.includes(container.code));
    return [...ordered, ...rest];
  }, [containers, settings.container_priority]);

  const toggleDefaultContainer = (code: string) => {
    setSettings((current) => {
      const selected = current.default_container_codes.includes(code)
        ? current.default_container_codes.filter((item) => item !== code)
        : [...current.default_container_codes, code];
      return { ...current, default_container_codes: selected.length ? selected : current.default_container_codes };
    });
  };

  const movePriority = (code: string, direction: -1 | 1) => {
    setSettings((current) => {
      const allCodes = priorityContainers.map((container) => container.code);
      const priority = current.container_priority.length ? [...current.container_priority] : allCodes;
      const index = priority.indexOf(code);
      const nextIndex = index + direction;
      if (index < 0 || nextIndex < 0 || nextIndex >= priority.length) return current;
      [priority[index], priority[nextIndex]] = [priority[nextIndex], priority[index]];
      return { ...current, container_priority: priority };
    });
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">箱型与装箱配置</h1>
        <p className="mt-1 text-sm text-muted-foreground">维护箱型尺寸、默认勾选箱型、箱型优先级和 LAFF 算法默认参数。</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>装箱默认配置</CardTitle>
          <Button size="sm" disabled={settingsMutation.isPending} onClick={() => settingsMutation.mutate(settings)}>
            <Save className="h-3 w-3" />
            保存配置
          </Button>
        </CardHeader>
        <CardContent className="grid gap-4 xl:grid-cols-[1.2fr_0.8fr]">
          <div className="space-y-3">
            <div>
              <div className="text-sm font-medium">默认勾选箱型</div>
              <div className="mt-2 grid gap-2 md:grid-cols-3">
                {containers.filter((container) => container.is_active).map((container) => (
                  <label key={container.code} className="flex items-center gap-2 rounded-md border p-2 text-sm">
                    <input
                      type="checkbox"
                      checked={settings.default_container_codes.includes(container.code)}
                      onChange={() => toggleDefaultContainer(container.code)}
                    />
                    <span>{container.code}</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
              <label className="flex items-center gap-2 rounded-md border p-2 text-sm">
                <input
                  type="checkbox"
                  checked={settings.allow_rotation}
                  onChange={(event) => setSettings((current) => ({ ...current, allow_rotation: event.target.checked }))}
                />
                允许旋转
              </label>
              <label className="flex items-center gap-2 rounded-md border p-2 text-sm">
                <input
                  type="checkbox"
                  checked={settings.allow_stacking}
                  onChange={(event) => setSettings((current) => ({ ...current, allow_stacking: event.target.checked }))}
                />
                允许叠放
              </label>
              <label className="flex items-center gap-2 rounded-md border p-2 text-sm">
                <input
                  type="checkbox"
                  checked={settings.allow_parallel}
                  onChange={(event) => setSettings((current) => ({ ...current, allow_parallel: event.target.checked }))}
                />
                允许并排
              </label>
              <label className="flex items-center gap-2 rounded-md border p-2 text-sm">
                <input
                  type="checkbox"
                  checked={settings.collapse_basic_info}
                  onChange={(event) => setSettings((current) => ({ ...current, collapse_basic_info: event.target.checked }))}
                />
                新建页默认折叠
              </label>
            </div>

            <div className="grid gap-3 md:grid-cols-3">
              <label className="space-y-1 text-sm">
                <span className="font-medium">默认并排数量</span>
                <Input
                  type="number"
                  min={1}
                  max={8}
                  value={settings.max_parallel_count}
                  onChange={(event) => setSettings((current) => ({ ...current, max_parallel_count: Number(event.target.value) }))}
                />
              </label>
              <label className="space-y-1 text-sm">
                <span className="font-medium">安全余量 mm</span>
                <Input
                  type="number"
                  min={0}
                  max={300}
                  value={settings.safety_margin_mm}
                  onChange={(event) => setSettings((current) => ({ ...current, safety_margin_mm: Number(event.target.value) }))}
                />
              </label>
              <label className="space-y-1 text-sm">
                <span className="font-medium">排序策略</span>
                <Select
                  value={settings.priority_mode}
                  onChange={(event) => setSettings((current) => ({ ...current, priority_mode: event.target.value as PackingSettings["priority_mode"] }))}
                >
                  <option value="priority">优先级 + 底面积</option>
                  <option value="length">长度优先</option>
                  <option value="weight">重量优先</option>
                  <option value="volume">体积优先</option>
                </Select>
              </label>
            </div>
          </div>

          <div>
            <div className="text-sm font-medium">箱型优先级</div>
            <div className="mt-2 max-h-72 overflow-auto rounded-md border">
              {priorityContainers.map((container, index) => (
                <div key={container.code} className="flex items-center justify-between border-b px-3 py-2 text-sm last:border-b-0">
                  <div>
                    <span className="mr-2 text-xs text-muted-foreground">{index + 1}</span>
                    <span className="font-medium">{container.code}</span>
                    <span className="ml-2 text-xs text-muted-foreground">{container.name}</span>
                  </div>
                  <div className="flex gap-1">
                    <Button type="button" size="icon" variant="ghost" onClick={() => movePriority(container.code, -1)}>
                      <ArrowUp className="h-4 w-4" />
                    </Button>
                    <Button type="button" size="icon" variant="ghost" onClick={() => movePriority(container.code, 1)}>
                      <ArrowDown className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>后台箱型参数</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="text-sm text-muted-foreground">正在加载箱型配置...</div>
          ) : (
            <div className="overflow-auto rounded-md border">
              <table className="min-w-[1900px] text-sm">
                <thead className="bg-muted text-xs text-muted-foreground">
                  <tr>
                    <th className="px-2 py-2 text-left">箱型</th>
                    <th className="px-2 py-2 text-left">名称</th>
                    <th className="px-2 py-2">限制L</th>
                    <th className="px-2 py-2">限制W</th>
                    <th className="px-2 py-2">限制H</th>
                    <th className="px-2 py-2">外L</th>
                    <th className="px-2 py-2">外W</th>
                    <th className="px-2 py-2">外H</th>
                    <th className="px-2 py-2">自重KG</th>
                    <th className="px-2 py-2">载重KG</th>
                    <th className="px-2 py-2 text-left">限长备注</th>
                    <th className="px-2 py-2 text-left">限宽备注</th>
                    <th className="px-2 py-2 text-left">限高备注</th>
                    <th className="px-2 py-2 text-left">模板备注</th>
                    <th className="px-2 py-2">启用</th>
                    <th className="px-2 py-2">操作</th>
                  </tr>
                </thead>
                <tbody>
                  {containers.map((container) => (
                    <ContainerRow key={container.id} container={container} saving={containerMutation.isPending} onSave={(payload) => containerMutation.mutate({ id: container.id, payload })} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function ContainerRow({
  container,
  saving,
  onSave
}: {
  container: Container;
  saving: boolean;
  onSave: (payload: Partial<Container>) => void;
}) {
  const payload: Partial<Container> = {};

  const set = (key: keyof Container, value: string | boolean) => {
    if (numericFields.includes(key)) {
      payload[key] = Number(value) as never;
    } else {
      payload[key] = value as never;
    }
  };

  return (
    <tr className="border-t align-top">
      <td className="px-2 py-2 font-semibold">{container.code}</td>
      <td className="px-2 py-2"><Editable defaultValue={container.name} onChange={(value) => set("name", value)} /></td>
      <td className="px-2 py-2"><Editable type="number" defaultValue={container.length} onChange={(value) => set("length", value)} /></td>
      <td className="px-2 py-2"><Editable type="number" defaultValue={container.width} onChange={(value) => set("width", value)} /></td>
      <td className="px-2 py-2"><Editable type="number" defaultValue={container.height} onChange={(value) => set("height", value)} /></td>
      <td className="px-2 py-2"><Editable type="number" defaultValue={container.outer_length} onChange={(value) => set("outer_length", value)} /></td>
      <td className="px-2 py-2"><Editable type="number" defaultValue={container.outer_width} onChange={(value) => set("outer_width", value)} /></td>
      <td className="px-2 py-2"><Editable type="number" defaultValue={container.outer_height} onChange={(value) => set("outer_height", value)} /></td>
      <td className="px-2 py-2"><Editable type="number" defaultValue={container.tare_weight} onChange={(value) => set("tare_weight", value)} /></td>
      <td className="px-2 py-2"><Editable type="number" defaultValue={container.max_weight} onChange={(value) => set("max_weight", value)} /></td>
      <td className="px-2 py-2"><Editable defaultValue={container.limit_length_remark} onChange={(value) => set("limit_length_remark", value)} wide /></td>
      <td className="px-2 py-2"><Editable defaultValue={container.limit_width_remark} onChange={(value) => set("limit_width_remark", value)} wide /></td>
      <td className="px-2 py-2"><Editable defaultValue={container.limit_height_remark} onChange={(value) => set("limit_height_remark", value)} wide /></td>
      <td className="px-2 py-2"><Editable defaultValue={container.remark} onChange={(value) => set("remark", value)} wide /></td>
      <td className="px-2 py-2 text-center">
        <input type="checkbox" defaultChecked={container.is_active} onChange={(event) => set("is_active", event.target.checked)} />
      </td>
      <td className="px-2 py-2">
        <Button size="sm" disabled={saving} onClick={() => onSave(payload)}>
          <Save className="h-3 w-3" />
          保存
        </Button>
      </td>
    </tr>
  );
}

function Editable({
  defaultValue,
  type = "text",
  wide = false,
  onChange
}: {
  defaultValue: string | number;
  type?: string;
  wide?: boolean;
  onChange: (value: string) => void;
}) {
  return <Input className={wide ? "min-w-72" : "w-28"} type={type} defaultValue={defaultValue} onChange={(event) => onChange(event.target.value)} />;
}
