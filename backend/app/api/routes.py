from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.models.domain import CargoItem, Container, PackingPlan, PackingSettings, Placement, PlanStatus
from app.schemas.domain import (
    ContainerCreate,
    ContainerUpdate,
    DashboardStats,
    PackingGenerateRequest,
    PackingPlanRead,
    PackingSettingsRead,
    PackingSettingsUpdate,
    PlacementCreate,
    PlacementMoveRequest,
    PlacementUpdate,
    UploadPreview,
)
from app.services.container_catalog import CONTAINER_CATALOG, catalog_values
from app.services.excel_service import build_template, export_plan_workbook, parse_excel
from app.services.packing_algorithm import BoxInstance, PackingOptions, find_candidate, generate_mixed_packing_plan, validate_manual_move
from app.services.pdf_service import export_plan_pdf

router = APIRouter()


def load_plan_or_404(db: Session, plan_id: str) -> PackingPlan:
    plan = db.scalar(
        select(PackingPlan)
        .where(PackingPlan.id == plan_id)
        .options(
            selectinload(PackingPlan.container),
            selectinload(PackingPlan.cargo_items),
            selectinload(PackingPlan.placements),
        )
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="Packing plan not found")
    return plan


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "time": datetime.now(timezone.utc).isoformat()}


@router.get("/containers")
def list_containers(db: Session = Depends(get_db)):
    containers = db.scalars(select(Container).where(Container.is_active == True).order_by(Container.code)).all()  # noqa: E712
    return containers


@router.get("/admin/containers")
def admin_list_containers(db: Session = Depends(get_db)):
    return db.scalars(select(Container).order_by(Container.code)).all()


def get_packing_settings(db: Session) -> PackingSettings:
    settings = db.get(PackingSettings, "default")
    if settings is None:
        codes = [container.code for container in catalog_values()]
        settings = PackingSettings(
            id="default",
            default_container_codes=codes,
            container_priority=codes,
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("/admin/packing-settings", response_model=PackingSettingsRead)
def read_packing_settings(db: Session = Depends(get_db)):
    return get_packing_settings(db)


@router.patch("/admin/packing-settings", response_model=PackingSettingsRead)
def update_packing_settings(payload: PackingSettingsUpdate, db: Session = Depends(get_db)):
    settings = get_packing_settings(db)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(settings, key, value)
    db.commit()
    db.refresh(settings)
    return settings


@router.post("/admin/containers")
def create_container(payload: ContainerCreate, db: Session = Depends(get_db)):
    exists = db.scalar(select(Container).where(Container.code == payload.code))
    if exists:
        raise HTTPException(status_code=409, detail="Container code already exists")
    container = Container(**payload.model_dump())
    db.add(container)
    db.commit()
    db.refresh(container)
    return container


@router.patch("/admin/containers/{container_id}")
def update_container(container_id: str, payload: ContainerUpdate, db: Session = Depends(get_db)):
    container = db.get(Container, container_id)
    if container is None:
        raise HTTPException(status_code=404, detail="Container config not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(container, key, value)
    db.commit()
    db.refresh(container)
    return container


@router.delete("/admin/containers/{container_id}")
def delete_container(container_id: str, db: Session = Depends(get_db)):
    container = db.get(Container, container_id)
    if container is None:
        raise HTTPException(status_code=404, detail="Container config not found")
    container.is_active = False
    db.commit()
    return {"ok": True}


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(db: Session = Depends(get_db)):
    total_plans = db.scalar(select(func.count(PackingPlan.id))) or 0
    today = datetime.utcnow().date()
    today_plans = db.scalar(select(func.count(PackingPlan.id)).where(func.date(PackingPlan.created_at) == today.isoformat())) or 0
    avg = db.scalar(select(func.avg(PackingPlan.utilization))) or 0
    rows = db.execute(
        select(Container.code, func.count(PackingPlan.id))
        .join(PackingPlan, PackingPlan.container_id == Container.id, isouter=True)
        .group_by(Container.code)
    ).all()
    recent = db.scalars(select(PackingPlan).options(selectinload(PackingPlan.container)).order_by(PackingPlan.created_at.desc()).limit(6)).all()
    return DashboardStats(
        total_plans=total_plans,
        today_plans=today_plans,
        average_utilization=round(float(avg), 2),
        container_stats=[{"code": code, "count": count} for code, count in rows],
        recent_plans=[
            {
                "id": p.id,
                "name": p.name,
                "container": p.container.code,
                "utilization": p.utilization,
                "totalWeight": p.total_weight,
                "createdAt": p.created_at.isoformat(),
            }
            for p in recent
        ],
    )


@router.post("/upload")
async def upload_excel(file: UploadFile = File(...)):
    settings = get_settings()
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Only Excel files are supported")
    upload_id = uuid4().hex
    target = settings.upload_dir / f"{upload_id}-{file.filename}"
    target.write_bytes(await file.read())
    items, errors, columns = parse_excel(target)
    return {"upload_id": upload_id, "items": items, "errors": errors, "columns": columns}


@router.get("/upload/template")
def download_template():
    return Response(
        content=build_template(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="cargo-template.xlsx"'},
    )


@router.post("/packing/generate", response_model=PackingPlanRead)
def generate_plan(payload: PackingGenerateRequest, db: Session = Depends(get_db)):
    app_settings = get_packing_settings(db)
    selected_codes = payload.container_codes or app_settings.default_container_codes or [payload.container_code]
    priority = app_settings.container_priority or selected_codes
    selected_codes = sorted(selected_codes, key=lambda code: priority.index(code) if code in priority else len(priority))
    containers = db.scalars(select(Container).where(Container.code.in_(selected_codes))).all()
    containers_by_code = {container.code: container for container in containers}
    ordered_containers = [containers_by_code[code] for code in selected_codes if code in containers_by_code]
    if not ordered_containers:
        raise HTTPException(status_code=404, detail="Container type not found")
    container = ordered_containers[0]

    plan = PackingPlan(
        name=payload.name,
        status=PlanStatus.generated,
        container_id=container.id,
        meta={"strategy": payload.strategy, "warnings": [], "unplaced": []},
    )
    db.add(plan)
    db.flush()

    cargo_rows: list[CargoItem] = []
    for item in payload.items:
        row = CargoItem(plan_id=plan.id, **item.model_dump())
        cargo_rows.append(row)
        db.add(row)
    db.flush()

    options = PackingOptions(
        allow_rotation=payload.allow_rotation,
        allow_stacking=payload.allow_stacking,
        allow_parallel=payload.allow_parallel,
        max_parallel_count=payload.max_parallel_count,
        safety_margin_mm=payload.safety_margin_mm,
        priority_mode=payload.priority_mode,
    )
    source_path = _find_upload_path(payload.upload_id) if payload.upload_id else None
    result = generate_mixed_packing_plan(payload.items, ordered_containers, payload.strategy, options)
    cargo_by_sku = {c.sku: c.id for c in cargo_rows}
    for placement in result.placements:
        db.add(
            Placement(
                plan_id=plan.id,
                cargo_item_id=cargo_by_sku.get(placement.sku),
                **placement.model_dump(exclude={"cargo_item_id"}),
            )
        )
    plan.utilization = result.utilization
    plan.total_weight = result.total_weight
    plan.meta = {
        "strategy": payload.strategy,
        "warnings": result.warnings,
        "unplaced": [],
        "remainingVolumeCbm": result.remaining_volume,
        "loads": result.loads,
        "uploadSourcePath": str(source_path) if source_path else "",
        "algorithm": "LAFF",
        "operatorOptions": {
            "containerCodes": selected_codes,
            "allowRotation": payload.allow_rotation,
            "allowStacking": payload.allow_stacking,
            "allowParallel": payload.allow_parallel,
            "maxParallelCount": payload.max_parallel_count,
            "safetyMarginMm": payload.safety_margin_mm,
            "priorityMode": payload.priority_mode,
        },
    }
    db.commit()
    return load_plan_or_404(db, plan.id)


@router.get("/packing/{plan_id}", response_model=PackingPlanRead)
def get_plan(plan_id: str, db: Session = Depends(get_db)):
    return load_plan_or_404(db, plan_id)


@router.get("/packing", response_model=list[PackingPlanRead])
def list_plans(db: Session = Depends(get_db), limit: int = Query(default=20, ge=1, le=100)):
    return db.scalars(
        select(PackingPlan)
        .options(
            selectinload(PackingPlan.container),
            selectinload(PackingPlan.cargo_items),
            selectinload(PackingPlan.placements),
        )
        .order_by(PackingPlan.created_at.desc())
        .limit(limit)
    ).all()


@router.patch("/packing/{plan_id}/update", response_model=PackingPlanRead)
def update_placement(plan_id: str, update: PlacementUpdate, db: Session = Depends(get_db)):
    plan = load_plan_or_404(db, plan_id)
    target = next((p for p in plan.placements if p.instance_id == update.instance_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Placement not found")
    target_load_key = _load_key_from_notes(target.notes)
    active_container = _container_for_load(plan, target_load_key) or plan.container
    others = [
        PlacementCreate(
            cargo_item_id=p.cargo_item_id,
            instance_id=p.instance_id,
            sku=p.sku,
            x=p.x,
            y=p.y,
            z=p.z,
            width=p.width,
            height=p.height,
            depth=p.depth,
            weight=p.weight,
            rotation=p.rotation,
            locked=p.locked,
            step=p.step,
            color=p.color,
            notes=p.notes,
        )
        for p in plan.placements
        if p.instance_id != update.instance_id and _load_key_from_notes(p.notes) == target_load_key
    ]
    candidate = PlacementCreate(
        cargo_item_id=target.cargo_item_id,
        instance_id=target.instance_id,
        sku=target.sku,
        x=update.x,
        y=update.y,
        z=update.z,
        width=target.width,
        height=target.height,
        depth=target.depth,
        weight=target.weight,
        rotation=update.rotation,
        locked=update.locked,
        step=target.step,
        color=target.color,
        notes=target.notes,
    )
    issues = validate_manual_move(candidate, others, active_container)
    if issues:
        raise HTTPException(status_code=409, detail=issues)
    target.x = update.x
    target.y = update.y
    target.z = update.z
    target.rotation = update.rotation
    target.locked = update.locked
    plan.status = PlanStatus.adjusted
    plan.version += 1
    db.commit()
    return load_plan_or_404(db, plan_id)


@router.patch("/packing/{plan_id}/move-load", response_model=PackingPlanRead)
def move_placement_to_load(plan_id: str, payload: PlacementMoveRequest, db: Session = Depends(get_db)):
    plan = load_plan_or_404(db, plan_id)
    target = next((p for p in plan.placements if p.instance_id == payload.instance_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Placement not found")

    loads = list(plan.meta.get("loads", []))
    source_key = _load_key_from_notes(target.notes)
    target_load = None
    if payload.create_new_load:
        if not payload.target_container_code:
            raise HTTPException(status_code=400, detail="Target container type is required")
        container = db.scalar(select(Container).where(Container.code == payload.target_container_code))
        if container is None:
            raise HTTPException(status_code=404, detail="Target container type not found")
        next_no = _next_load_number(loads, container.code)
        target_load = {
            "key": f"{container.code}-{next_no}",
            "code": container.code,
            "name": container.name,
            "length": container.length,
            "width": container.width,
            "height": container.height,
            "maxWeight": container.max_weight,
            "totalWeight": 0.0,
            "utilization": 0.0,
            "placementIds": [],
        }
        loads.append(target_load)
    else:
        target_load = next((load for load in loads if load.get("key") == payload.target_load_key), None)
        if target_load is None:
            raise HTTPException(status_code=404, detail="Target load not found")

    target_container = Container(
        code=target_load["code"],
        name=target_load["name"],
        length=target_load["length"],
        width=target_load["width"],
        height=target_load["height"],
        max_weight=target_load["maxWeight"],
    )
    others = [
        PlacementCreate(
            cargo_item_id=p.cargo_item_id,
            instance_id=p.instance_id,
            sku=p.sku,
            x=p.x,
            y=p.y,
            z=p.z,
            width=p.width,
            height=p.height,
            depth=p.depth,
            weight=p.weight,
            rotation=p.rotation,
            locked=p.locked,
            step=p.step,
            color=p.color,
            notes=p.notes,
        )
        for p in plan.placements
        if p.instance_id != target.instance_id and _load_key_from_notes(p.notes) == target_load["key"]
    ]
    current_weight = sum(p.weight for p in others)
    item = next((cargo for cargo in plan.cargo_items if cargo.id == target.cargo_item_id), None)
    box = BoxInstance(
        instance_id=target.instance_id,
        sku=target.sku,
        name=item.name if item else target.sku,
        length=item.length if item else target.width,
        width=item.width if item else target.depth,
        height=item.height if item else target.height,
        weight=target.weight,
        can_rotate=item.can_rotate if item else True,
        stackable=item.stackable if item else True,
        priority=item.priority if item else 1,
        color=target.color,
        cargo_item_id=target.cargo_item_id,
    )
    candidate = find_candidate(box, others, target_container, current_weight, PackingOptions())
    if candidate is None:
        raise HTTPException(status_code=409, detail="Target load has no legal position for this cargo")

    target.x = round(candidate.x, 2)
    target.y = round(candidate.y, 2)
    target.z = round(candidate.z, 2)
    target.width = round(candidate.length, 2)
    target.depth = round(candidate.width, 2)
    target.height = round(candidate.height, 2)
    target.rotation = candidate.rotation
    target.notes = _replace_load_key(target.notes, target_load["key"])
    plan.meta = _rebuild_load_meta(plan, loads)
    plan.status = PlanStatus.adjusted
    plan.version += 1
    db.commit()
    return load_plan_or_404(db, plan_id)


def _load_key_from_notes(notes: str) -> str:
    marker = "load="
    return notes.split(marker, 1)[1].strip() if marker in notes else ""


def _replace_load_key(notes: str, load_key: str) -> str:
    marker = "load="
    if marker in notes:
        return f"{notes.split(marker, 1)[0]}{marker}{load_key}"
    return f"{notes} | {marker}{load_key}"


def _next_load_number(loads: list[dict], code: str) -> int:
    numbers = []
    prefix = f"{code}-"
    for load in loads:
        key = str(load.get("key", ""))
        if key.startswith(prefix):
            tail = key.split("-", 1)[1]
            if tail.isdigit():
                numbers.append(int(tail))
    return (max(numbers) if numbers else 0) + 1


def _rebuild_load_meta(plan: PackingPlan, loads: list[dict]) -> dict:
    load_by_key = {load["key"]: {**load, "placementIds": [], "totalWeight": 0.0, "utilization": 0.0} for load in loads}
    used_volume = {key: 0.0 for key in load_by_key}
    for placement in plan.placements:
        key = _load_key_from_notes(placement.notes)
        if key not in load_by_key:
            continue
        load_by_key[key]["placementIds"].append(placement.instance_id)
        load_by_key[key]["totalWeight"] += placement.weight
        used_volume[key] += placement.width * placement.depth * placement.height
    rebuilt = []
    for key, load in load_by_key.items():
        if not load["placementIds"]:
            continue
        capacity = max(float(load["length"]) * float(load["width"]) * float(load["height"]), 1.0)
        load["totalWeight"] = round(load["totalWeight"], 2)
        load["utilization"] = round(used_volume[key] / capacity * 100, 2)
        rebuilt.append(load)
    total_capacity = sum(float(load["length"]) * float(load["width"]) * float(load["height"]) for load in rebuilt) or 1.0
    total_used = sum(p.width * p.depth * p.height for p in plan.placements)
    meta = dict(plan.meta or {})
    meta["loads"] = rebuilt
    meta["remainingVolumeCbm"] = round(max(total_capacity - total_used, 0) / 1_000_000_000, 3)
    return meta


def _container_for_load(plan: PackingPlan, load_key: str):
    for load in plan.meta.get("loads", []):
        if load.get("key") == load_key:
            return Container(
                code=load["code"],
                name=load["name"],
                length=load["length"],
                width=load["width"],
                height=load["height"],
                max_weight=load["maxWeight"],
            )
    return None


@router.get("/packing/{plan_id}/export")
def export_plan(plan_id: str, format: str = Query(default="excel", pattern="^(excel|pdf)$"), db: Session = Depends(get_db)):
    settings = get_settings()
    plan = load_plan_or_404(db, plan_id)
    suffix = "xlsx" if format == "excel" else "pdf"
    export_path = Path(settings.export_dir) / f"{plan.name}-{plan.id}.{suffix}"
    if format == "excel":
        load_codes = {load.get("code") for load in plan.meta.get("loads", []) if load.get("code")}
        load_codes.add(plan.container.code)
        container_configs = db.scalars(select(Container).where(Container.code.in_(load_codes))).all()
        export_plan_workbook(plan, export_path, container_configs)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        export_plan_pdf(plan, export_path)
        media = "application/pdf"
    plan.status = PlanStatus.exported
    db.commit()
    return FileResponse(export_path, media_type=media, filename=export_path.name)


def _find_upload_path(upload_id: str | None) -> Path | None:
    if not upload_id:
        return None
    for path in get_settings().upload_dir.glob(f"{upload_id}-*.xls*"):
        return path
    return None


def seed_containers(db: Session):
    _ensure_container_columns()
    _repair_container_codes(db)
    for container in catalog_values():
        exists = db.scalar(select(Container).where(Container.code == container.code))
        if exists is None:
            db.add(Container(**container.model_dump()))
        else:
            for key, value in container.model_dump().items():
                current = getattr(exists, key)
                if current in (None, "") and value not in (None, ""):
                    setattr(exists, key, value)
    db.commit()
    get_packing_settings(db)


def _repair_container_codes(db: Session):
    aliases = {
        "710\u00b0\u00e5": "710\u677f",
        "880\u00b0\u00e5": "880\u677f",
        "710\u00e6\u009d\u00bf": "710\u677f",
        "880\u00e6\u009d\u00bf": "880\u677f",
    }
    for bad_code, good_code in aliases.items():
        bad = db.scalar(select(Container).where(Container.code == bad_code))
        if bad is None:
            continue
        good = db.scalar(select(Container).where(Container.code == good_code))
        source = CONTAINER_CATALOG[good_code]
        if good is None:
            for key, value in source.model_dump().items():
                setattr(bad, key, value)
        else:
            bad.is_active = False


def _ensure_container_columns():
    from app.core.database import engine

    if not engine.url.get_backend_name().startswith("sqlite"):
        return
    columns = {
        "outer_length": "FLOAT DEFAULT 0",
        "outer_width": "FLOAT DEFAULT 0",
        "outer_height": "FLOAT DEFAULT 0",
        "limit_length_remark": "TEXT DEFAULT ''",
        "limit_width_remark": "TEXT DEFAULT ''",
        "limit_height_remark": "TEXT DEFAULT ''",
        "remark": "TEXT DEFAULT ''",
        "is_active": "BOOLEAN DEFAULT 1",
    }
    with engine.begin() as conn:
        existing = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(containers)").fetchall()}
        for name, ddl in columns.items():
            if name not in existing:
                conn.exec_driver_sql(f"ALTER TABLE containers ADD COLUMN {name} {ddl}")
