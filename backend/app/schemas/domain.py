from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class CargoItemBase(BaseModel):
    sku: str
    name: str = ""
    length: float = Field(gt=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    weight: float = Field(ge=0)
    quantity: int = Field(default=1, ge=1)
    can_rotate: bool = True
    stackable: bool = True
    priority: int = Field(default=1, ge=1, le=10)
    color: str = "#3b82f6"


class CargoItemCreate(CargoItemBase):
    pass


class CargoItemRead(CargoItemBase):
    id: str
    plan_id: str

    model_config = {"from_attributes": True}


class ContainerBase(BaseModel):
    code: str
    name: str
    length: float
    width: float
    height: float
    max_weight: float
    tare_weight: float = 0
    outer_length: float = 0
    outer_width: float = 0
    outer_height: float = 0
    limit_length_remark: str = ""
    limit_width_remark: str = ""
    limit_height_remark: str = ""
    remark: str = ""
    is_active: bool = True


class ContainerCreate(ContainerBase):
    pass


class ContainerUpdate(BaseModel):
    name: str | None = None
    length: float | None = None
    width: float | None = None
    height: float | None = None
    max_weight: float | None = None
    tare_weight: float | None = None
    outer_length: float | None = None
    outer_width: float | None = None
    outer_height: float | None = None
    limit_length_remark: str | None = None
    limit_width_remark: str | None = None
    limit_height_remark: str | None = None
    remark: str | None = None
    is_active: bool | None = None


class ContainerRead(ContainerBase):
    id: str

    model_config = {"from_attributes": True}


class PackingSettingsBase(BaseModel):
    default_container_codes: list[str] = Field(default_factory=list)
    container_priority: list[str] = Field(default_factory=list)
    allow_rotation: bool = True
    allow_stacking: bool = True
    allow_parallel: bool = True
    max_parallel_count: int = Field(default=2, ge=1, le=8)
    safety_margin_mm: float = Field(default=75, ge=0, le=300)
    priority_mode: Literal["priority", "length", "weight", "volume"] = "priority"
    collapse_basic_info: bool = True


class PackingSettingsUpdate(BaseModel):
    default_container_codes: list[str] | None = None
    container_priority: list[str] | None = None
    allow_rotation: bool | None = None
    allow_stacking: bool | None = None
    allow_parallel: bool | None = None
    max_parallel_count: int | None = Field(default=None, ge=1, le=8)
    safety_margin_mm: float | None = Field(default=None, ge=0, le=300)
    priority_mode: Literal["priority", "length", "weight", "volume"] | None = None
    collapse_basic_info: bool | None = None


class PackingSettingsRead(PackingSettingsBase):
    id: str

    model_config = {"from_attributes": True}


class PlacementBase(BaseModel):
    instance_id: str
    sku: str
    x: float
    y: float
    z: float
    width: float
    height: float
    depth: float
    weight: float = 0
    rotation: int = 0
    locked: bool = False
    step: int = 1
    color: str = "#3b82f6"
    notes: str = ""


class PlacementCreate(PlacementBase):
    cargo_item_id: str | None = None


class PlacementUpdate(BaseModel):
    instance_id: str
    x: float
    y: float
    z: float
    rotation: int = 0
    locked: bool = False


class PlacementMoveRequest(BaseModel):
    instance_id: str
    target_load_key: str | None = None
    target_container_code: str | None = None
    create_new_load: bool = False


class PlacementRead(PlacementBase):
    id: str
    plan_id: str
    cargo_item_id: str | None = None

    model_config = {"from_attributes": True}


class PackingGenerateRequest(BaseModel):
    name: str = "新装箱方案"
    container_code: str = "40HQ"
    container_codes: list[str] = Field(default_factory=list)
    upload_id: str | None = None
    items: list[CargoItemCreate]
    strategy: Literal["laff", "ffd", "genetic", "annealing"] = "laff"
    allow_rotation: bool = True
    allow_stacking: bool = True
    allow_parallel: bool = True
    max_parallel_count: int = Field(default=2, ge=1, le=8)
    safety_margin_mm: float = Field(default=75, ge=0, le=300)
    priority_mode: Literal["priority", "length", "weight", "volume"] = "priority"


class PackingResult(BaseModel):
    placements: list[PlacementCreate]
    utilization: float
    total_weight: float
    remaining_volume: float
    warnings: list[str] = []
    unplaced: list[str] = []
    loads: list[dict] = []


class PackingPlanRead(BaseModel):
    id: str
    name: str
    status: str
    utilization: float
    total_weight: float
    version: int
    meta: dict
    created_at: datetime
    updated_at: datetime
    container: ContainerRead
    cargo_items: list[CargoItemRead]
    placements: list[PlacementRead]

    model_config = {"from_attributes": True}


class DashboardStats(BaseModel):
    total_plans: int
    today_plans: int
    average_utilization: float
    container_stats: list[dict]
    recent_plans: list[dict]


class UploadPreview(BaseModel):
    upload_id: str | None = None
    items: list[CargoItemCreate]
    errors: list[str]
    columns: list[str]
