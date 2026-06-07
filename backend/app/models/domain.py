from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Enum as SqlEnum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def uid() -> str:
    return uuid4().hex


class PlanStatus(str, Enum):
    draft = "draft"
    generated = "generated"
    adjusted = "adjusted"
    exported = "exported"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120), default="Demo Operator")
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(40), default="operator")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    plans: Mapped[list["PackingPlan"]] = relationship(back_populates="owner")


class Container(Base):
    __tablename__ = "containers"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    length: Mapped[float] = mapped_column(Float)
    width: Mapped[float] = mapped_column(Float)
    height: Mapped[float] = mapped_column(Float)
    max_weight: Mapped[float] = mapped_column(Float)
    tare_weight: Mapped[float] = mapped_column(Float, default=0)
    outer_length: Mapped[float] = mapped_column(Float, default=0)
    outer_width: Mapped[float] = mapped_column(Float, default=0)
    outer_height: Mapped[float] = mapped_column(Float, default=0)
    limit_length_remark: Mapped[str] = mapped_column(Text, default="")
    limit_width_remark: Mapped[str] = mapped_column(Text, default="")
    limit_height_remark: Mapped[str] = mapped_column(Text, default="")
    remark: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    plans: Mapped[list["PackingPlan"]] = relationship(back_populates="container")


class PackingSettings(Base):
    __tablename__ = "packing_settings"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default="default")
    default_container_codes: Mapped[list[str]] = mapped_column(JSON, default=list)
    container_priority: Mapped[list[str]] = mapped_column(JSON, default=list)
    allow_rotation: Mapped[bool] = mapped_column(Boolean, default=True)
    allow_stacking: Mapped[bool] = mapped_column(Boolean, default=True)
    allow_parallel: Mapped[bool] = mapped_column(Boolean, default=True)
    max_parallel_count: Mapped[int] = mapped_column(Integer, default=2)
    safety_margin_mm: Mapped[float] = mapped_column(Float, default=75)
    priority_mode: Mapped[str] = mapped_column(String(40), default="priority")
    collapse_basic_info: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PackingPlan(Base):
    __tablename__ = "packing_plans"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(180), index=True)
    status: Mapped[PlanStatus] = mapped_column(SqlEnum(PlanStatus), default=PlanStatus.draft)
    container_id: Mapped[str] = mapped_column(ForeignKey("containers.id"))
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    utilization: Mapped[float] = mapped_column(Float, default=0)
    total_weight: Mapped[float] = mapped_column(Float, default=0)
    version: Mapped[int] = mapped_column(Integer, default=1)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    owner: Mapped[User | None] = relationship(back_populates="plans")
    container: Mapped[Container] = relationship(back_populates="plans")
    cargo_items: Mapped[list["CargoItem"]] = relationship(back_populates="plan", cascade="all, delete-orphan")
    placements: Mapped[list["Placement"]] = relationship(back_populates="plan", cascade="all, delete-orphan")


class CargoItem(Base):
    __tablename__ = "cargo_items"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    plan_id: Mapped[str] = mapped_column(ForeignKey("packing_plans.id"), index=True)
    sku: Mapped[str] = mapped_column(String(120), index=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    length: Mapped[float] = mapped_column(Float)
    width: Mapped[float] = mapped_column(Float)
    height: Mapped[float] = mapped_column(Float)
    weight: Mapped[float] = mapped_column(Float)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    can_rotate: Mapped[bool] = mapped_column(Boolean, default=True)
    stackable: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[int] = mapped_column(Integer, default=1)
    color: Mapped[str] = mapped_column(String(20), default="#3b82f6")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    plan: Mapped[PackingPlan] = relationship(back_populates="cargo_items")


class Placement(Base):
    __tablename__ = "placements"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    plan_id: Mapped[str] = mapped_column(ForeignKey("packing_plans.id"), index=True)
    cargo_item_id: Mapped[str | None] = mapped_column(ForeignKey("cargo_items.id"), nullable=True)
    instance_id: Mapped[str] = mapped_column(String(160), index=True)
    sku: Mapped[str] = mapped_column(String(120), index=True)
    x: Mapped[float] = mapped_column(Float)
    y: Mapped[float] = mapped_column(Float)
    z: Mapped[float] = mapped_column(Float)
    width: Mapped[float] = mapped_column(Float)
    height: Mapped[float] = mapped_column(Float)
    depth: Mapped[float] = mapped_column(Float)
    weight: Mapped[float] = mapped_column(Float, default=0)
    rotation: Mapped[int] = mapped_column(Integer, default=0)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    step: Mapped[int] = mapped_column(Integer, default=1)
    color: Mapped[str] = mapped_column(String(20), default="#3b82f6")
    notes: Mapped[str] = mapped_column(Text, default="")

    plan: Mapped[PackingPlan] = relationship(back_populates="placements")
