import type { CargoItem, Container, DashboardStats, PackingPlan, PackingSettings, Placement, UploadPreview } from "@/types/domain";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {})
    }
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(formatApiError(payload.detail, response.statusText));
  }
  return response.json() as Promise<T>;
}

function formatApiError(detail: unknown, fallback: string): string {
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const record = item as { loc?: unknown[]; msg?: string; type?: string };
          const field = Array.isArray(record.loc) ? record.loc.join(".") : "";
          return [field, record.msg || record.type].filter(Boolean).join(": ");
        }
        return String(item);
      })
      .join(" / ");
  }
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") return JSON.stringify(detail);
  return fallback;
}

export const api = {
  dashboard: () => request<DashboardStats>("/dashboard"),
  containers: () => request<Container[]>("/containers"),
  adminContainers: () => request<Container[]>("/admin/containers"),
  packingSettings: () => request<PackingSettings>("/admin/packing-settings"),
  updatePackingSettings: (payload: Partial<PackingSettings>) =>
    request<PackingSettings>("/admin/packing-settings", { method: "PATCH", body: JSON.stringify(payload) }),
  updateContainer: (id: string, payload: Partial<Container>) =>
    request<Container>(`/admin/containers/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  createContainer: (payload: Omit<Container, "id">) =>
    request<Container>("/admin/containers", { method: "POST", body: JSON.stringify(payload) }),
  plans: () => request<PackingPlan[]>("/packing"),
  plan: (id: string) => request<PackingPlan>(`/packing/${id}`),
  upload: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(`${API_BASE}/upload`, { method: "POST", body: form });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(formatApiError(payload.detail, "Upload failed"));
    }
    return response.json() as Promise<UploadPreview>;
  },
  generate: (payload: {
    name: string;
    container_code: string;
    container_codes?: string[];
    upload_id?: string;
    items: CargoItem[];
    strategy?: string;
    allow_rotation?: boolean;
    allow_stacking?: boolean;
    allow_parallel?: boolean;
    max_parallel_count?: number;
    safety_margin_mm?: number;
    priority_mode?: string;
  }) =>
    request<PackingPlan>("/packing/generate", { method: "POST", body: JSON.stringify(payload) }),
  updatePlacement: (planId: string, placement: Pick<Placement, "instance_id" | "x" | "y" | "z" | "rotation" | "locked">) =>
    request<PackingPlan>(`/packing/${planId}/update`, { method: "PATCH", body: JSON.stringify(placement) }),
  movePlacement: (
    planId: string,
    payload: { instance_id: string; target_load_key?: string; target_container_code?: string; create_new_load?: boolean }
  ) => request<PackingPlan>(`/packing/${planId}/move-load`, { method: "PATCH", body: JSON.stringify(payload) }),
  exportUrl: (planId: string, format: "excel" | "pdf") => `${API_BASE}/packing/${planId}/export?format=${format}`,
  templateUrl: () => `${API_BASE}/upload/template`
};
