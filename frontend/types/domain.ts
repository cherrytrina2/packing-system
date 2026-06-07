export type CargoItem = {
  id?: string;
  plan_id?: string;
  sku: string;
  name: string;
  length: number;
  width: number;
  height: number;
  weight: number;
  quantity: number;
  can_rotate: boolean;
  stackable: boolean;
  priority: number;
  color: string;
};

export type Container = {
  id: string;
  code: string;
  name: string;
  length: number;
  width: number;
  height: number;
  max_weight: number;
  tare_weight: number;
  outer_length: number;
  outer_width: number;
  outer_height: number;
  limit_length_remark: string;
  limit_width_remark: string;
  limit_height_remark: string;
  remark: string;
  is_active: boolean;
};

export type PackingSettings = {
  id: string;
  default_container_codes: string[];
  container_priority: string[];
  allow_rotation: boolean;
  allow_stacking: boolean;
  allow_parallel: boolean;
  max_parallel_count: number;
  safety_margin_mm: number;
  priority_mode: "priority" | "length" | "weight" | "volume";
  collapse_basic_info: boolean;
};

export type Placement = {
  id?: string;
  plan_id?: string;
  cargo_item_id?: string | null;
  instance_id: string;
  sku: string;
  x: number;
  y: number;
  z: number;
  width: number;
  height: number;
  depth: number;
  weight: number;
  rotation: number;
  locked: boolean;
  step: number;
  color: string;
  notes: string;
};

export type PackingPlan = {
  id: string;
  name: string;
  status: string;
  utilization: number;
  total_weight: number;
  version: number;
  meta: {
    warnings?: string[];
    unplaced?: string[];
    remainingVolumeCbm?: number;
    strategy?: string;
    loads?: ContainerLoad[];
    operatorOptions?: Record<string, unknown>;
  };
  created_at: string;
  updated_at: string;
  container: Container;
  cargo_items: CargoItem[];
  placements: Placement[];
};

export type ContainerLoad = {
  key: string;
  code: string;
  name: string;
  length: number;
  width: number;
  height: number;
  maxWeight: number;
  totalWeight: number;
  utilization: number;
  placementIds: string[];
};

export type DashboardStats = {
  total_plans: number;
  today_plans: number;
  average_utilization: number;
  container_stats: Array<{ code: string; count: number }>;
  recent_plans: Array<{
    id: string;
    name: string;
    container: string;
    utilization: number;
    totalWeight: number;
    createdAt: string;
  }>;
};

export type UploadPreview = {
  upload_id?: string | null;
  items: CargoItem[];
  errors: string[];
  columns: string[];
};
