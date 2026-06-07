from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations
from math import isclose

import numpy as np

try:
    from ortools.sat.python import cp_model
except (ImportError, OSError):
    cp_model = None

from app.schemas.domain import CargoItemCreate, ContainerBase, PackingResult, PlacementCreate

EPSILON = 1e-6
SNAP_DISTANCE = 35.0
SUPPORT_RATIO = 0.72


@dataclass(frozen=True)
class PackingOptions:
    allow_rotation: bool = True
    allow_stacking: bool = True
    allow_parallel: bool = True
    max_parallel_count: int = 2
    safety_margin_mm: float = 75.0
    priority_mode: str = "priority"


@dataclass(frozen=True)
class BoxInstance:
    instance_id: str
    sku: str
    name: str
    length: float
    width: float
    height: float
    weight: float
    can_rotate: bool
    stackable: bool
    priority: int
    color: str
    cargo_item_id: str | None = None

    @property
    def volume(self) -> float:
        return self.length * self.width * self.height


@dataclass(frozen=True)
class Candidate:
    x: float
    y: float
    z: float
    length: float
    width: float
    height: float
    rotation: int
    score: tuple[float, float, float, float]


@dataclass(frozen=True)
class FreeSpace:
    x: float
    y: float
    z: float
    length: float
    width: float
    height: float

    @property
    def floor_area(self) -> float:
        return self.length * self.width

    @property
    def volume(self) -> float:
        return self.length * self.width * self.height


def expand_items(items: list[CargoItemCreate], options: PackingOptions | None = None) -> list[BoxInstance]:
    options = options or PackingOptions()
    instances: list[BoxInstance] = []
    for item in items:
        for idx in range(item.quantity):
            instances.append(
                BoxInstance(
                    instance_id=f"{item.sku}-{idx + 1:03d}",
                    sku=item.sku,
                    name=item.name,
                    length=item.length + options.safety_margin_mm,
                    width=item.width + options.safety_margin_mm,
                    height=item.height + options.safety_margin_mm,
                    weight=item.weight,
                    can_rotate=item.can_rotate and options.allow_rotation,
                    stackable=item.stackable and options.allow_stacking,
                    priority=item.priority,
                    color=item.color,
                )
            )
    return instances


def possible_orientations(box: BoxInstance) -> list[tuple[float, float, float, int]]:
    dims = (box.length, box.width, box.height)
    if not box.can_rotate:
        return [(box.length, box.width, box.height, 0)]
    unique = []
    for idx, values in enumerate(dict.fromkeys(permutations(dims, 3))):
        unique.append((values[0], values[1], values[2], idx * 90))
    return unique


def overlaps(a: PlacementCreate, x: float, y: float, z: float, length: float, width: float, height: float) -> bool:
    return not (
        x + length <= a.x + EPSILON
        or a.x + a.width <= x + EPSILON
        or y + width <= a.y + EPSILON
        or a.y + a.depth <= y + EPSILON
        or z + height <= a.z + EPSILON
        or a.z + a.height <= z + EPSILON
    )


def footprint_overlap_area(a: PlacementCreate, x: float, y: float, length: float, width: float) -> float:
    ox = max(0.0, min(a.x + a.width, x + length) - max(a.x, x))
    oy = max(0.0, min(a.y + a.depth, y + width) - max(a.y, y))
    return ox * oy


def supported_enough(
    placed: list[PlacementCreate],
    x: float,
    y: float,
    z: float,
    length: float,
    width: float,
    allow_stacking: bool = True,
) -> bool:
    if isclose(z, 0.0, abs_tol=EPSILON):
        return True
    if not allow_stacking:
        return False
    support_area = 0.0
    for p in placed:
        top = p.z + p.height
        if isclose(top, z, abs_tol=EPSILON):
            support_area += footprint_overlap_area(p, x, y, length, width)
    return support_area / max(length * width, EPSILON) >= SUPPORT_RATIO


def snap(value: float, anchors: list[float]) -> float:
    for anchor in anchors:
        if abs(value - anchor) <= SNAP_DISTANCE:
            return anchor
    return value


def normalize_point(point: tuple[float, float, float], placed: list[PlacementCreate]) -> tuple[float, float, float]:
    xs = [0.0]
    ys = [0.0]
    zs = [0.0]
    for p in placed:
        xs.extend([p.x, p.x + p.width])
        ys.extend([p.y, p.y + p.depth])
        zs.extend([p.z, p.z + p.height])
    return (snap(point[0], xs), snap(point[1], ys), snap(point[2], zs))


def point_inside_container(point: tuple[float, float, float], container: ContainerBase) -> bool:
    x, y, z = point
    return x <= container.length + EPSILON and y <= container.width + EPSILON and z <= container.height + EPSILON


def collect_points(placed: list[PlacementCreate], container: ContainerBase) -> list[tuple[float, float, float]]:
    points = {(0.0, 0.0, 0.0)}
    for p in placed:
        points.add((p.x + p.width, p.y, p.z))
        points.add((p.x, p.y + p.depth, p.z))
        points.add((p.x, p.y, p.z + p.height))
        points.add((p.x + p.width, p.y + p.depth, p.z))
        points.add((p.x + p.width, p.y, p.z + p.height))
        points.add((p.x, p.y + p.depth, p.z + p.height))
    normalized = [normalize_point(p, placed) for p in points]
    return sorted({p for p in normalized if point_inside_container(p, container)}, key=lambda p: (p[2], p[0], p[1]))


def preselect_feasible_with_ortools(instances: list[BoxInstance], container: ContainerBase) -> tuple[set[str], list[str]]:
    """Use OR-Tools as a fast payload/volume feasibility guard before geometric placement."""
    if not instances:
        return set(), []
    if cp_model is None:
        return {b.instance_id for b in instances}, []
    scale = 1000
    model = cp_model.CpModel()
    variables = {b.instance_id: model.NewBoolVar(b.instance_id) for b in instances}
    model.Add(
        sum(int(b.weight * scale) * variables[b.instance_id] for b in instances)
        <= int(container.max_weight * scale)
    )
    capacity_volume = int(container.length * container.width * container.height)
    model.Add(sum(int(b.volume) * variables[b.instance_id] for b in instances) <= capacity_volume)
    model.Maximize(
        sum((int(b.volume / 1000) + b.priority * 10_000) * variables[b.instance_id] for b in instances)
    )
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 0.25
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {b.instance_id for b in instances}, []
    selected = {b.instance_id for b in instances if solver.Value(variables[b.instance_id]) == 1}
    omitted = [b.instance_id for b in instances if b.instance_id not in selected]
    return selected, omitted


def find_candidate(
    box: BoxInstance,
    placed: list[PlacementCreate],
    container: ContainerBase,
    current_weight: float,
    options: PackingOptions | None = None,
) -> Candidate | None:
    options = options or PackingOptions()
    if current_weight + box.weight > container.max_weight + EPSILON:
        return None

    best: Candidate | None = None
    for point in collect_points(placed, container):
        for length, width, height, rotation in possible_orientations(box):
            x, y, z = point
            if not options.allow_parallel and y > EPSILON:
                continue
            if x + length > container.length + EPSILON:
                continue
            if y + width > container.width + EPSILON:
                continue
            if z + height > container.height + EPSILON:
                continue
            if not supported_enough(placed, x, y, z, length, width, options.allow_stacking):
                continue
            if any(overlaps(p, x, y, z, length, width, height) for p in placed):
                continue

            score = (z, x, y, container.length - (x + length))
            candidate = Candidate(x, y, z, length, width, height, rotation, score)
            if best is None or candidate.score < best.score:
                best = candidate
    return best


def find_laff_candidate(
    box: BoxInstance,
    placed: list[PlacementCreate],
    free_spaces: list[FreeSpace],
    container: ContainerBase,
    current_weight: float,
    options: PackingOptions | None = None,
) -> tuple[Candidate, FreeSpace] | None:
    """Largest Area Fit First placement over a maintained list of free cuboids."""
    options = options or PackingOptions()
    if current_weight + box.weight > container.max_weight + EPSILON:
        return None

    best: tuple[Candidate, FreeSpace] | None = None
    for space in sorted(free_spaces, key=lambda s: (s.z, -s.floor_area, s.x, s.y)):
        for length, width, height, rotation in possible_orientations(box):
            if not options.allow_parallel and space.y > EPSILON:
                continue
            if length > space.length + EPSILON or width > space.width + EPSILON or height > space.height + EPSILON:
                continue

            x, y, z = space.x, space.y, space.z
            if x + length > container.length + EPSILON:
                continue
            if y + width > container.width + EPSILON:
                continue
            if z + height > container.height + EPSILON:
                continue
            if not supported_enough(placed, x, y, z, length, width, options.allow_stacking):
                continue
            if exceeds_parallel_limit(placed, x, y, z, length, width, height, options):
                continue
            if any(overlaps(p, x, y, z, length, width, height) for p in placed):
                continue

            leftover_volume = space.volume - (length * width * height)
            width_gap = space.width - width
            length_gap = space.length - length
            height_gap = space.height - height
            score = (
                z,
                -space.floor_area,
                -length * width,
                leftover_volume + width_gap * 3 + length_gap + height_gap,
            )
            candidate = Candidate(x, y, z, length, width, height, rotation, score)
            if best is None or candidate.score < best[0].score:
                best = (candidate, space)
    return best


def update_laff_spaces(
    spaces: list[FreeSpace],
    used_space: FreeSpace,
    placed_box: BoxInstance,
    candidate: Candidate,
    options: PackingOptions,
    container: ContainerBase,
    placements: list[PlacementCreate],
) -> list[FreeSpace]:
    next_spaces = [space for space in spaces if space != used_space]
    x, y, z = candidate.x, candidate.y, candidate.z
    length, width, height = candidate.length, candidate.width, candidate.height

    residuals = [
        FreeSpace(x + length, y, z, used_space.length - length, used_space.width, used_space.height),
        FreeSpace(x, y + width, z, length, used_space.width - width, used_space.height),
    ]
    if options.allow_stacking and placed_box.stackable:
        residuals.append(FreeSpace(x, y, z + height, length, width, container.height - (z + height)))

    for space in residuals:
        if space.length <= EPSILON or space.width <= EPSILON or space.height <= EPSILON:
            continue
        if space.x + space.length > container.length + EPSILON:
            continue
        if space.y + space.width > container.width + EPSILON:
            continue
        if space.z + space.height > container.height + EPSILON:
            continue
        if any(
            _space_intersects_placement(space, p)
            for p in placements
        ):
            continue
        next_spaces.append(space)
    return prune_laff_spaces(next_spaces)


def exceeds_parallel_limit(
    placed: list[PlacementCreate],
    x: float,
    y: float,
    z: float,
    length: float,
    width: float,
    height: float,
    options: PackingOptions,
) -> bool:
    max_parallel = options.max_parallel_count if options.allow_parallel else 1
    if max_parallel <= 1:
        return y > EPSILON
    lanes = [(y, y + width)]
    for p in placed:
        same_length_bay = not (x + length <= p.x + EPSILON or p.x + p.width <= x + EPSILON)
        same_height_layer = not (z + height <= p.z + EPSILON or p.z + p.height <= z + EPSILON)
        if same_length_bay and same_height_layer:
            lanes.append((p.y, p.y + p.depth))
    return _merged_lane_count(lanes) > max_parallel


def _merged_lane_count(lanes: list[tuple[float, float]]) -> int:
    merged: list[tuple[float, float]] = []
    for start, end in sorted(lanes):
        if not merged or start >= merged[-1][1] - EPSILON:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    return len(merged)


def _space_intersects_placement(space: FreeSpace, placement: PlacementCreate) -> bool:
    return not (
        space.x + space.length <= placement.x + EPSILON
        or placement.x + placement.width <= space.x + EPSILON
        or space.y + space.width <= placement.y + EPSILON
        or placement.y + placement.depth <= space.y + EPSILON
        or space.z + space.height <= placement.z + EPSILON
        or placement.z + placement.height <= space.z + EPSILON
    )


def prune_laff_spaces(spaces: list[FreeSpace]) -> list[FreeSpace]:
    unique: list[FreeSpace] = []
    seen: set[tuple[int, int, int, int, int, int]] = set()
    for space in spaces:
        key = (
            round(space.x),
            round(space.y),
            round(space.z),
            round(space.length),
            round(space.width),
            round(space.height),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(space)

    pruned: list[FreeSpace] = []
    for idx, space in enumerate(unique):
        contained = False
        for other_idx, other in enumerate(unique):
            if idx == other_idx:
                continue
            if _space_contains(other, space):
                contained = True
                break
        if not contained:
            pruned.append(space)
    return sorted(pruned, key=lambda s: (s.z, -s.floor_area, s.x, s.y))[:120]


def _space_contains(outer: FreeSpace, inner: FreeSpace) -> bool:
    return (
        outer.x <= inner.x + EPSILON
        and outer.y <= inner.y + EPSILON
        and outer.z <= inner.z + EPSILON
        and outer.x + outer.length >= inner.x + inner.length - EPSILON
        and outer.y + outer.width >= inner.y + inner.width - EPSILON
        and outer.z + outer.height >= inner.z + inner.height - EPSILON
    )


def generate_packing_plan(
    items: list[CargoItemCreate],
    container: ContainerBase,
    strategy: str = "laff",
    options: PackingOptions | None = None,
) -> PackingResult:
    options = options or PackingOptions()
    instances = expand_items(items, options)
    selected, ortools_omitted = preselect_feasible_with_ortools(instances, container)
    queue = [b for b in instances if b.instance_id in selected]
    queue = sort_queue(queue, options.priority_mode)

    placements: list[PlacementCreate] = []
    unplaced = list(ortools_omitted)
    warnings: list[str] = []
    total_weight = 0.0

    if strategy in {"genetic", "annealing"}:
        warnings.append(f"{strategy} optimizer is reserved; MVP used LAFF heuristic.")

    free_spaces = [FreeSpace(0, 0, 0, container.length, container.width, container.height)]
    for box in queue:
        match = find_laff_candidate(box, placements, free_spaces, container, total_weight, options)
        if match is None:
            unplaced.append(box.instance_id)
            continue
        candidate, used_space = match
        total_weight += box.weight
        placement = PlacementCreate(
            cargo_item_id=box.cargo_item_id,
            instance_id=box.instance_id,
            sku=box.sku,
            x=round(candidate.x, 2),
            y=round(candidate.y, 2),
            z=round(candidate.z, 2),
            width=round(candidate.length, 2),
            depth=round(candidate.width, 2),
            height=round(candidate.height, 2),
            weight=box.weight,
            rotation=candidate.rotation,
            step=len(placements) + 1,
            color=box.color,
            notes=box.name,
        )
        placements.append(placement)
        free_spaces = update_laff_spaces(free_spaces, used_space, box, candidate, options, container, placements)

    used_volume = np.sum([p.width * p.depth * p.height for p in placements], dtype=np.float64)
    container_volume = container.length * container.width * container.height
    utilization = float(used_volume / container_volume * 100) if container_volume else 0.0
    remaining_volume = float(max(container_volume - used_volume, 0.0))

    if total_weight > container.max_weight:
        warnings.append("Container payload exceeded.")
    if unplaced:
        warnings.append(f"{len(unplaced)} cargo instances could not be placed.")

    return PackingResult(
        placements=placements,
        utilization=round(utilization, 2),
        total_weight=round(total_weight, 2),
        remaining_volume=round(remaining_volume / 1_000_000_000, 3),
        warnings=warnings,
        unplaced=unplaced,
    )


def sort_queue(queue: list[BoxInstance], mode: str) -> list[BoxInstance]:
    if mode == "length":
        return sorted(queue, key=lambda b: (-b.length, -b.volume, b.sku))
    if mode == "weight":
        return sorted(queue, key=lambda b: (-b.weight, -b.volume, b.sku))
    if mode == "volume":
        return sorted(queue, key=lambda b: (-b.volume, -b.weight, b.sku))
    return sorted(queue, key=lambda b: (-b.priority, -max(b.length * b.width, b.length * b.height, b.width * b.height), -b.volume, -b.weight, b.sku))


def pack_instances_into_container(
    instances: list[BoxInstance],
    container: ContainerBase,
    options: PackingOptions,
    load_key: str,
    start_step: int,
) -> tuple[list[PlacementCreate], list[BoxInstance], dict]:
    queue = sort_queue(instances[:], options.priority_mode)
    placements: list[PlacementCreate] = []
    unplaced: list[BoxInstance] = []
    total_weight = 0.0
    free_spaces = [FreeSpace(0, 0, 0, container.length, container.width, container.height)]

    for box in queue:
        match = find_laff_candidate(box, placements, free_spaces, container, total_weight, options)
        if match is None:
            unplaced.append(box)
            continue
        candidate, used_space = match
        total_weight += box.weight
        placement = PlacementCreate(
            cargo_item_id=box.cargo_item_id,
            instance_id=box.instance_id,
            sku=box.sku,
            x=round(candidate.x, 2),
            y=round(candidate.y, 2),
            z=round(candidate.z, 2),
            width=round(candidate.length, 2),
            depth=round(candidate.width, 2),
            height=round(candidate.height, 2),
            weight=box.weight,
            rotation=candidate.rotation,
            step=start_step + len(placements),
            color=box.color,
            notes=f"{box.name} | load={load_key}",
        )
        placements.append(placement)
        free_spaces = update_laff_spaces(free_spaces, used_space, box, candidate, options, container, placements)

    used_volume = float(np.sum([p.width * p.depth * p.height for p in placements], dtype=np.float64))
    container_volume = container.length * container.width * container.height
    load = {
        "key": load_key,
        "code": container.code,
        "name": container.name,
        "length": container.length,
        "width": container.width,
        "height": container.height,
        "maxWeight": container.max_weight,
        "totalWeight": round(total_weight, 2),
        "utilization": round(used_volume / container_volume * 100, 2) if container_volume else 0,
        "placementIds": [p.instance_id for p in placements],
    }
    return placements, unplaced, load


def generate_mixed_packing_plan(
    items: list[CargoItemCreate],
    containers: list[ContainerBase],
    strategy: str = "laff",
    options: PackingOptions | None = None,
) -> PackingResult:
    options = options or PackingOptions()
    if not containers:
        raise ValueError("At least one container type is required.")
    remaining = expand_items(items, options)
    warnings: list[str] = []
    placements: list[PlacementCreate] = []
    loads: list[dict] = []
    load_round = 1

    if strategy in {"genetic", "annealing"}:
        warnings.append(f"{strategy} optimizer is reserved; MVP used LAFF heuristic.")

    max_loads = max(20, min(len(remaining), 80))
    while remaining and load_round <= max_loads:
        best_pack = None
        for container_index, container in enumerate(containers):
            load_key = f"{container.code}-{load_round}"
            placed, unplaced, load = pack_instances_into_container(
                remaining,
                container,
                options,
                load_key,
                len(placements) + 1,
            )
            fits_all = len(unplaced) == 0
            score = (fits_all, len(placed), -container_index, load["utilization"], -load["totalWeight"])
            if best_pack is None or score > best_pack[0]:
                best_pack = (score, placed, unplaced, load)
        if best_pack is None or not best_pack[1]:
            break
        _, placed, unplaced, load = best_pack
        placements.extend(placed)
        loads.append(load)
        remaining = unplaced
        load_round += 1

    total_weight = round(sum(p.weight for p in placements), 2)
    total_capacity = sum(load["length"] * load["width"] * load["height"] for load in loads) or containers[0].length * containers[0].width * containers[0].height
    used_volume = float(np.sum([p.width * p.depth * p.height for p in placements], dtype=np.float64))
    if remaining:
        warnings.append(f"{len(remaining)} cargo instances could not be placed.")
    if len(loads) > 1:
        warnings.append("Selected mixed container loading; use load selector in 3D view.")
    warnings.append("Algorithm: LAFF (Largest Area Fit First) with boundary, collision, rotation, support and payload checks.")
    return PackingResult(
        placements=placements,
        utilization=round(used_volume / total_capacity * 100, 2) if total_capacity else 0,
        total_weight=total_weight,
        remaining_volume=round(max(total_capacity - used_volume, 0) / 1_000_000_000, 3),
        warnings=warnings,
        unplaced=[b.instance_id for b in remaining],
        loads=loads,
    )


def validate_manual_move(
    target: PlacementCreate,
    others: list[PlacementCreate],
    container: ContainerBase,
) -> list[str]:
    issues: list[str] = []
    if target.x < 0 or target.y < 0 or target.z < 0:
        issues.append("Position cannot be negative.")
    if target.x + target.width > container.length:
        issues.append("Cargo exceeds container length.")
    if target.y + target.depth > container.width:
        issues.append("Cargo exceeds container width.")
    if target.z + target.height > container.height:
        issues.append("Cargo exceeds container height.")
    if any(overlaps(p, target.x, target.y, target.z, target.width, target.depth, target.height) for p in others):
        issues.append("Collision detected with another cargo box.")
    if not supported_enough(others, target.x, target.y, target.z, target.width, target.depth):
        issues.append("Cargo is not sufficiently supported for stacking.")
    return issues
