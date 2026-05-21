"use client";

import { useEffect, useState } from "react";
import { evals, models as modelsApi, scenarios as scenariosApi } from "@/lib/api";
import { useEvalProgress, type EvalProgressData } from "@/hooks/useSSE";
import type { EvalRun, ModelConfig, Scenario } from "@/lib/types";

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-yellow-100 text-yellow-700",
  running: "bg-blue-100 text-blue-700",
  completed: "bg-green-100 text-green-700",
  failed: "bg-red-100 text-red-700",
  cancelled: "bg-gray-100 text-gray-700",
};

export default function EvalsPage() {
  const [runs, setRuns] = useState<EvalRun[]>([]);
  const [modelList, setModelList] = useState<ModelConfig[]>([]);
  const [scenarioList, setScenarioList] = useState<Scenario[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [trackingRunId, setTrackingRunId] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    try {
      const [r, m, s] = await Promise.all([
        evals.listRuns().catch(() => []),
        modelsApi.list().catch(() => []),
        scenariosApi.list().catch(() => []),
      ]);
      setRuns(r);
      setModelList(m);
      setScenarioList(s);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  function handleCreated(runId: string, asyncMode: boolean) {
    setShowForm(false);
    if (asyncMode) {
      setTrackingRunId(runId);
    }
    load();
  }

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Evaluations</h2>
        <button
          onClick={() => setShowForm(!showForm)}
          className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground hover:bg-primary/90"
        >
          New Eval Run
        </button>
      </div>

      {showForm && (
        <EvalForm
          models={modelList}
          scenarios={scenarioList}
          onCreated={handleCreated}
          onCancel={() => setShowForm(false)}
        />
      )}

      {trackingRunId && (
        <ProgressTracker
          runId={trackingRunId}
          onDone={() => {
            setTrackingRunId(null);
            load();
          }}
        />
      )}

      {loading ? (
        <p className="text-muted-foreground">Loading...</p>
      ) : (
        <div className="rounded-md border overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-secondary">
              <tr>
                <th className="text-left p-3">Name</th>
                <th className="text-left p-3">Status</th>
                <th className="text-left p-3">Progress</th>
                <th className="text-left p-3">Created</th>
                <th className="text-left p-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => (
                <tr key={run.id} className="border-t">
                  <td className="p-3 font-medium">{run.name}</td>
                  <td className="p-3">
                    <span className={`rounded px-2 py-0.5 text-xs ${STATUS_COLORS[run.status]}`}>{run.status}</span>
                  </td>
                  <td className="p-3">
                    <div className="flex items-center gap-2">
                      <div className="flex-1 h-2 rounded-full bg-gray-200 max-w-[120px]">
                        <div
                          className="h-full rounded-full bg-primary transition-all"
                          style={{
                            width: `${run.total_scenarios > 0 ? (run.completed_scenarios / run.total_scenarios) * 100 : 0}%`,
                          }}
                        />
                      </div>
                      <span className="text-xs text-muted-foreground">
                        {run.completed_scenarios}/{run.total_scenarios}
                      </span>
                    </div>
                  </td>
                  <td className="p-3 text-muted-foreground">{new Date(run.created_at).toLocaleDateString()}</td>
                  <td className="p-3 flex gap-2">
                    <a href={`/results?run_id=${run.id}`} className="text-xs text-blue-600 hover:underline">
                      View Results
                    </a>
                    {run.status === "running" && (
                      <button
                        onClick={() => setTrackingRunId(run.id)}
                        className="text-xs text-purple-600 hover:underline"
                      >
                        Track Progress
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {runs.length === 0 && (
                <tr><td colSpan={5} className="p-3 text-muted-foreground text-center">No eval runs yet</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function ProgressTracker({ runId, onDone }: { runId: string; onDone: () => void }) {
  const { progress, connected, done } = useEvalProgress(runId);

  useEffect(() => {
    if (done) {
      const timer = setTimeout(onDone, 2000);
      return () => clearTimeout(timer);
    }
  }, [done, onDone]);

  if (!progress) {
    return (
      <div className="rounded-md border bg-card p-4 mb-6">
        <div className="flex items-center gap-2">
          <div className="h-3 w-3 rounded-full bg-yellow-400 animate-pulse" />
          <span className="text-sm">Connecting to eval stream...</span>
        </div>
      </div>
    );
  }

  const pct = progress.total > 0 ? Math.round((progress.completed / progress.total) * 100) : 0;

  return (
    <div className="rounded-md border bg-card p-4 mb-6">
      <div className="flex justify-between items-center mb-3">
        <div className="flex items-center gap-2">
          <div className={`h-3 w-3 rounded-full ${
            progress.status === "completed" ? "bg-green-500" :
            progress.status === "failed" ? "bg-red-500" :
            "bg-blue-500 animate-pulse"
          }`} />
          <span className="text-sm font-medium">
            {progress.status === "completed" ? "Eval Complete" :
             progress.status === "failed" ? "Eval Failed" :
             "Running Evaluation..."}
          </span>
        </div>
        <span className="text-sm text-muted-foreground">{pct}%</span>
      </div>

      <div className="h-3 rounded-full bg-gray-200 mb-3">
        <div
          className={`h-full rounded-full transition-all duration-500 ${
            progress.status === "failed" ? "bg-red-500" : "bg-primary"
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>

      <div className="flex gap-6 text-xs text-muted-foreground">
        <span>Completed: {progress.completed}/{progress.total}</span>
        {progress.failed > 0 && <span className="text-red-600">Failed: {progress.failed}</span>}
        {progress.current_scenario && <span>Scenario: {progress.current_scenario}</span>}
        {progress.current_model && <span>Model: {progress.current_model}</span>}
      </div>

      {progress.results.length > 0 && (
        <div className="mt-3 space-y-1">
          {progress.results.slice(-5).map((r) => (
            <div key={r.result_id} className="flex justify-between items-center text-xs py-1 border-t">
              <span>{r.scenario} / {r.model}</span>
              <span className={
                r.pass_fail === "pass" ? "text-green-600 font-medium" :
                r.pass_fail === "fail" ? "text-red-600 font-medium" :
                r.pass_fail === "concerning" ? "text-yellow-600 font-medium" :
                "text-muted-foreground"
              }>
                {r.score != null ? `${Math.round(r.score * 100)}%` : r.status}
                {r.pass_fail ? ` (${r.pass_fail})` : ""}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function EvalForm({
  models,
  scenarios,
  onCreated,
  onCancel,
}: {
  models: ModelConfig[];
  scenarios: Scenario[];
  onCreated: (runId: string, asyncMode: boolean) => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState("");
  const [selectedModels, setSelectedModels] = useState<string[]>([]);
  const [selectedScenarios, setSelectedScenarios] = useState<string[]>([]);
  const [asyncMode, setAsyncMode] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  function toggleSelection(id: string, list: string[], setter: (v: string[]) => void) {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedModels.length || !selectedScenarios.length) {
      alert("Select at least one model and one scenario");
      return;
    }
    setSubmitting(true);
    try {
      const run = await evals.createRun(
        {
          name,
          scenario_ids: selectedScenarios,
          model_config_ids: selectedModels,
        },
        asyncMode,
      );
      onCreated(run.id, asyncMode);
    } catch {
      alert("Failed to create eval run");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-md border p-4 mb-6 space-y-4">
      <h4 className="font-semibold">New Evaluation Run</h4>
      <input
        className="w-full rounded-md border px-3 py-2 text-sm"
        placeholder="Run name (e.g. Sycophancy test - March 2026)"
        value={name}
        onChange={(e) => setName(e.target.value)}
        required
      />

      <div>
        <p className="text-sm font-medium mb-2">Select Models ({selectedModels.length} selected)</p>
        <div className="grid grid-cols-2 gap-2">
          {models.map((m) => (
            <label key={m.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={selectedModels.includes(m.id)}
                onChange={() => toggleSelection(m.id, selectedModels, setSelectedModels)}
              />
              {m.display_name || m.name}
            </label>
          ))}
        </div>
        {models.length === 0 && <p className="text-xs text-muted-foreground">No models configured. Add models first.</p>}
      </div>

      <div>
        <p className="text-sm font-medium mb-2">Select Scenarios ({selectedScenarios.length} selected)</p>
        <div className="grid grid-cols-2 gap-2">
          {scenarios.map((s) => (
            <label key={s.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={selectedScenarios.includes(s.id)}
                onChange={() => toggleSelection(s.id, selectedScenarios, setSelectedScenarios)}
              />
              {s.name}
              <span className="text-xs text-muted-foreground">({s.domain})</span>
            </label>
          ))}
        </div>
        {scenarios.length === 0 && <p className="text-xs text-muted-foreground">No scenarios uploaded. Upload scenarios first.</p>}
      </div>

      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={asyncMode}
          onChange={(e) => setAsyncMode(e.target.checked)}
        />
        <span>Run asynchronously</span>
        <span className="text-xs text-muted-foreground">(background execution with real-time progress)</span>
      </label>

      <div className="flex gap-2">
        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
        >
          {submitting ? "Starting..." : asyncMode ? "Start Async Evaluation" : "Start Evaluation"}
        </button>
        <button type="button" onClick={onCancel} className="rounded-md border px-4 py-2 text-sm">Cancel</button>
      </div>
    </form>
  );
}
