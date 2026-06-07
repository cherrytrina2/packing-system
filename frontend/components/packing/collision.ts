import type { Container, Placement } from "@/types/domain";

export function snapToGrid(value: number, grid = 50) {
  return Math.round(value / grid) * grid;
}

export function clampPlacement(p: Placement, container: Container): Placement {
  return {
    ...p,
    x: Math.min(Math.max(0, p.x), Math.max(0, container.length - p.width)),
    y: Math.min(Math.max(0, p.y), Math.max(0, container.width - p.depth)),
    z: Math.min(Math.max(0, p.z), Math.max(0, container.height - p.height))
  };
}

export function intersects(a: Placement, b: Placement) {
  return !(
    a.x + a.width <= b.x ||
    b.x + b.width <= a.x ||
    a.y + a.depth <= b.y ||
    b.y + b.depth <= a.y ||
    a.z + a.height <= b.z ||
    b.z + b.height <= a.z
  );
}

export function hasCollision(target: Placement, placements: Placement[]) {
  return placements.some((item) => item.instance_id !== target.instance_id && intersects(item, target));
}
