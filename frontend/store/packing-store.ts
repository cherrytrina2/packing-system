import { create } from "zustand";
import type { PackingPlan, Placement } from "@/types/domain";

type PackingState = {
  plan?: PackingPlan;
  selectedInstanceId?: string;
  animationStep: number;
  isAnimating: boolean;
  localPlacements: Placement[];
  setPlan: (plan: PackingPlan) => void;
  select: (id?: string) => void;
  updateLocalPlacement: (placement: Placement) => void;
  setAnimationStep: (step: number) => void;
  setAnimating: (value: boolean) => void;
  resetAnimation: () => void;
};

export const usePackingStore = create<PackingState>((set) => ({
  animationStep: 9999,
  isAnimating: false,
  localPlacements: [],
  setPlan: (plan) => set({ plan, localPlacements: plan.placements, animationStep: plan.placements.length }),
  select: (id) => set({ selectedInstanceId: id }),
  updateLocalPlacement: (placement) =>
    set((state) => ({
      localPlacements: state.localPlacements.map((item) => (item.instance_id === placement.instance_id ? placement : item))
    })),
  setAnimationStep: (step) => set({ animationStep: step }),
  setAnimating: (value) => set({ isAnimating: value }),
  resetAnimation: () => set((state) => ({ animationStep: state.localPlacements.length, isAnimating: false }))
}));
