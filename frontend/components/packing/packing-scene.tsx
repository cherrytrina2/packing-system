"use client";

import { Edges, Grid, Html, OrbitControls } from "@react-three/drei";
import { Canvas, ThreeEvent } from "@react-three/fiber";
import { useMemo, useRef, useState } from "react";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import type { Container, Placement } from "@/types/domain";
import { clampPlacement, hasCollision, snapToGrid } from "@/components/packing/collision";
import { usePackingStore } from "@/store/packing-store";

const SCALE = 1000;

function isOpenFrame(code: string) {
  return code.includes("FR") || code.includes("板");
}

function getViewScale(container: Container, placements: Placement[]) {
  const maxX = Math.max(container.length, ...placements.map((p) => p.x + p.width));
  const maxY = Math.max(container.width, ...placements.map((p) => p.y + p.depth));
  const maxZ = Math.max(container.height, ...placements.map((p) => p.z + p.height));
  return Math.min(1, 9000 / Math.max(maxX, maxY, maxZ, 1));
}

function toScene(value: number, viewScale: number) {
  return (value * viewScale) / SCALE;
}

function ContainerFrame({ container, viewScale }: { container: Container; viewScale: number }) {
  const length = toScene(container.length, viewScale);
  const width = toScene(container.width, viewScale);
  const height = toScene(container.height, viewScale);
  const open = isOpenFrame(container.code);
  const beam = 0.045;
  const railColor = open ? "#f59e0b" : "#0284c7";

  const rails = [
    { pos: [length / 2, beam / 2, 0], args: [length, beam, beam] },
    { pos: [length / 2, beam / 2, width], args: [length, beam, beam] },
    { pos: [0, beam / 2, width / 2], args: [beam, beam, width] },
    { pos: [length, beam / 2, width / 2], args: [beam, beam, width] },
    { pos: [0, height / 2, 0], args: [beam, height, beam] },
    { pos: [length, height / 2, 0], args: [beam, height, beam] },
    { pos: [0, height / 2, width], args: [beam, height, beam] },
    { pos: [length, height / 2, width], args: [beam, height, beam] },
    { pos: [length / 2, height, 0], args: [length, beam, beam] },
    { pos: [length / 2, height, width], args: [length, beam, beam] },
    { pos: [0, height, width / 2], args: [beam, beam, width] },
    { pos: [length, height, width / 2], args: [beam, beam, width] }
  ] as const;

  return (
    <group>
      <mesh position={[length / 2, 0.02, width / 2]} receiveShadow>
        <boxGeometry args={[length, 0.04, width]} />
        <meshStandardMaterial color={open ? "#fef3c7" : "#e0f2fe"} transparent opacity={0.82} />
      </mesh>
      {!open && (
        <mesh position={[length / 2, height / 2, width / 2]}>
          <boxGeometry args={[length, height, width]} />
          <meshStandardMaterial color="#e2e8f0" transparent opacity={0.12} />
          <Edges color="#64748b" />
        </mesh>
      )}
      {rails.map((rail, index) => (
        <mesh key={index} position={rail.pos as [number, number, number]}>
          <boxGeometry args={rail.args as [number, number, number]} />
          <meshStandardMaterial color={railColor} roughness={0.45} />
        </mesh>
      ))}
      <Html position={[0, height + 0.28, 0]} distanceFactor={8}>
        <div className="pointer-events-none select-none whitespace-nowrap rounded bg-slate-950/90 px-2 py-1 text-[10px] font-semibold text-white shadow">
          {container.code} {Math.round(container.length)} x {Math.round(container.width)} x {Math.round(container.height)}mm
        </div>
      </Html>
    </group>
  );
}

function CargoBox({
  placement,
  container,
  placements,
  dragEnabled,
  viewScale,
  onCommit
}: {
  placement: Placement;
  container: Container;
  placements: Placement[];
  dragEnabled: boolean;
  viewScale: number;
  onCommit: (placement: Placement) => void;
}) {
  const { selectedInstanceId, select, updateLocalPlacement } = usePackingStore();
  const [dragging, setDragging] = useState(false);
  const [invalid, setInvalid] = useState(false);
  const latestPlacement = useRef(placement);
  const selected = selectedInstanceId === placement.instance_id;
  const position: [number, number, number] = [
    toScene(placement.x + placement.width / 2, viewScale),
    toScene(placement.z + placement.height / 2, viewScale),
    toScene(placement.y + placement.depth / 2, viewScale)
  ];
  const args: [number, number, number] = [
    toScene(placement.width, viewScale),
    toScene(placement.height, viewScale),
    toScene(placement.depth, viewScale)
  ];

  const move = (event: ThreeEvent<PointerEvent>) => {
    if (!dragging || placement.locked) return;
    event.stopPropagation();
    const hit = new THREE.Vector3();
    const dragPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -position[1]);
    event.ray.intersectPlane(dragPlane, hit);
    const next = clampPlacement(
      {
        ...placement,
        x: snapToGrid((hit.x * SCALE) / viewScale - placement.width / 2),
        y: snapToGrid((hit.z * SCALE) / viewScale - placement.depth / 2)
      },
      container
    );
    const collides = hasCollision(next, placements);
    setInvalid(collides);
    latestPlacement.current = next;
    updateLocalPlacement(next);
  };

  return (
    <mesh
      frustumCulled={false}
      position={position}
      onPointerDown={(event) => {
        if (!dragEnabled) return;
        event.stopPropagation();
        const target = event.target as unknown as { setPointerCapture?: (pointerId: number) => void };
        target.setPointerCapture?.(event.pointerId);
        latestPlacement.current = placement;
        select(placement.instance_id);
        setDragging(true);
      }}
      onPointerMove={move}
      onPointerUp={(event) => {
        if (!dragEnabled) return;
        event.stopPropagation();
        const target = event.target as unknown as { releasePointerCapture?: (pointerId: number) => void };
        target.releasePointerCapture?.(event.pointerId);
        setDragging(false);
        if (!invalid) onCommit(latestPlacement.current);
      }}
      onDoubleClick={(event) => {
        event.stopPropagation();
        select(placement.instance_id);
      }}
      castShadow
      receiveShadow
    >
      <boxGeometry args={args} />
      <meshStandardMaterial color={invalid ? "#ef4444" : placement.color} transparent opacity={selected ? 0.9 : 0.62} depthWrite={false} roughness={0.62} />
      <Edges color={selected ? "#f8fafc" : "#0f172a"} />
      {selected && (
        <Html center distanceFactor={7}>
          <div className="pointer-events-none select-none whitespace-nowrap rounded bg-slate-950/90 px-2 py-1 text-[10px] text-white shadow">
            {placement.instance_id}
          </div>
        </Html>
      )}
    </mesh>
  );
}

function SceneContent({
  container,
  placements,
  onCommit,
  animationStep,
  interactionMode
}: {
  container: Container;
  placements: Placement[];
  onCommit: (placement: Placement) => void;
  animationStep: number;
  interactionMode: "orbit" | "drag";
}) {
  const controls = useRef<OrbitControlsImpl | null>(null);
  const visible = useMemo(() => placements.filter((p) => p.step <= animationStep), [placements, animationStep]);
  const viewScale = useMemo(() => getViewScale(container, placements), [container, placements]);
  const length = toScene(container.length, viewScale);
  const width = toScene(container.width, viewScale);
  const height = toScene(container.height, viewScale);

  return (
    <>
      <ambientLight intensity={0.95} />
      <directionalLight position={[8, 10, 6]} intensity={1.15} castShadow />
      <ContainerFrame container={container} viewScale={viewScale} />
      {visible.map((placement) => (
        <CargoBox
          key={placement.instance_id}
          placement={placement}
          container={container}
          placements={placements}
          dragEnabled={interactionMode === "drag"}
          viewScale={viewScale}
          onCommit={onCommit}
        />
      ))}
      <Grid args={[16, 8]} cellSize={0.5} sectionSize={2} cellColor="#cbd5e1" sectionColor="#2563eb" position={[length / 2, -0.005, width / 2]} />
      <OrbitControls ref={controls} makeDefault enabled={interactionMode === "orbit"} enableDamping target={[length / 2, height / 3, width / 2]} />
    </>
  );
}

export function PackingScene({
  container,
  placements,
  animationStep,
  interactionMode,
  onCommit
}: {
  container: Container;
  placements: Placement[];
  animationStep: number;
  interactionMode: "orbit" | "drag";
  onCommit: (placement: Placement) => void;
}) {
  return (
    <div className="h-[520px] select-none overflow-hidden rounded-lg border bg-white" onMouseDown={(event) => event.preventDefault()}>
      <Canvas shadows camera={{ position: [8, 6, 9], fov: 48 }} gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping }}>
        <color attach="background" args={["#ffffff"]} />
        <SceneContent container={container} placements={placements} onCommit={onCommit} animationStep={animationStep} interactionMode={interactionMode} />
      </Canvas>
    </div>
  );
}
