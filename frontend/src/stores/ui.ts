import { create } from 'zustand';

interface UiState {
  selectedNodeId?: string;
  setSelectedNodeId: (id?: string) => void;
}

export const useUiStore = create<UiState>((set) => ({
  selectedNodeId: undefined,
  setSelectedNodeId: (id) => set({ selectedNodeId: id })
}));

