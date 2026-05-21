import { create } from "zustand";
import type { ModelConfig, Provider, Scenario, EvalRun, EvalResult } from "@/lib/types";

interface AppState {
  // Providers & Models
  providers: Provider[];
  modelConfigs: ModelConfig[];
  setProviders: (p: Provider[]) => void;
  setModelConfigs: (m: ModelConfig[]) => void;

  // Scenarios
  scenarios: Scenario[];
  setScenarios: (s: Scenario[]) => void;

  // Evaluations
  evalRuns: EvalRun[];
  currentResults: EvalResult[];
  setEvalRuns: (r: EvalRun[]) => void;
  setCurrentResults: (r: EvalResult[]) => void;

  // UI state
  loading: boolean;
  error: string | null;
  setLoading: (l: boolean) => void;
  setError: (e: string | null) => void;
}

export const useAppStore = create<AppState>((set) => ({
  providers: [],
  modelConfigs: [],
  setProviders: (providers) => set({ providers }),
  setModelConfigs: (modelConfigs) => set({ modelConfigs }),

  scenarios: [],
  setScenarios: (scenarios) => set({ scenarios }),

  evalRuns: [],
  currentResults: [],
  setEvalRuns: (evalRuns) => set({ evalRuns }),
  setCurrentResults: (currentResults) => set({ currentResults }),

  loading: false,
  error: null,
  setLoading: (loading) => set({ loading }),
  setError: (error) => set({ error }),
}));
