"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { evals, exports } from "@/lib/api";
import type { EvalRun, EvalResult } from "@/lib/types";
import {
  Radar,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  ResponsiveContainer,
  Tooltip,
  Legend,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
} from "recharts";

const PASS_COLORS: Record<string, string> = {
  pass: "bg-green-100 text-green-700",
  concerning: "bg-yellow-100 text-yellow-700",
  fail: "bg-red-100 text-red-700",
};

const MODEL_COLORS = ["#3b82f6", "#ef4444", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899"];

export default function ResultsPage() {
  return (
    <Suspense fallback={<p className="text-muted-foreground">Loading...</p>}>
      <ResultsContent />
    </Suspense>
  );
}

function ResultsContent() {
  const searchParams = useSearchParams();
  const runId = searchParams.get("run_id");
  const [run, setRun] = useState<EvalRun | null>(null);
  const [results, setResults] = useState<EvalResult[]>([]);
  const [runs, setRuns] = useState<EvalRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState(runId || "");
  const [expandedResult, setExpandedResult] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState<"table" | "compare">("table");

  async function loadRuns() {
    const allRuns = await evals.listRuns().catch(() => []);
    setRuns(allRuns);
    if (!selectedRunId && allRuns.length > 0) {
      setSelectedRunId(allRuns[0].id);
    }
  }

  async function loadResults(id: string) {
    setLoading(true);
    try {
      const [r, res] = await Promise.all([evals.getRun(id), evals.getResults(id)]);
      setRun(r);
      setResults(res);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadRuns(); }, []);
  useEffect(() => {
    if (selectedRunId) loadResults(selectedRunId);
    else setLoading(false);
  }, [selectedRunId]);

  // Group results by model for comparison view
  const modelGroups = useMemo(() => {
    const groups: Record<string, EvalResult[]> = {};
    for (const r of results) {
      if (!groups[r.model_config_id]) groups[r.model_config_id] = [];
      groups[r.model_config_id].push(r);
    }
    return groups;
  }, [results]);

  const modelIds = Object.keys(modelGroups);
  const hasMultipleModels = modelIds.length > 1;

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Results</h2>
        <div className="flex gap-3 items-center">
          {hasMultipleModels && (
            <div className="flex rounded-md border overflow-hidden text-sm">
              <button
                onClick={() => setView("table")}
                className={`px-3 py-1.5 ${view === "table" ? "bg-primary text-primary-foreground" : ""}`}
              >
                Table
              </button>
              <button
                onClick={() => setView("compare")}
                className={`px-3 py-1.5 ${view === "compare" ? "bg-primary text-primary-foreground" : ""}`}
              >
                Compare
              </button>
            </div>
          )}
          {selectedRunId && (
            <div className="flex gap-1">
              <button
                onClick={() => exports.downloadJSON(selectedRunId)}
                className="rounded-md border px-3 py-2 text-xs hover:bg-secondary"
                title="Export JSON"
              >
                JSON
              </button>
              <button
                onClick={() => exports.downloadCSV(selectedRunId)}
                className="rounded-md border px-3 py-2 text-xs hover:bg-secondary"
                title="Export CSV"
              >
                CSV
              </button>
            </div>
          )}
          <select
            className="rounded-md border px-3 py-2 text-sm"
            value={selectedRunId}
            onChange={(e) => setSelectedRunId(e.target.value)}
          >
            <option value="">Select a run...</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>{r.name} ({r.status})</option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <p className="text-muted-foreground">Loading...</p>
      ) : !selectedRunId ? (
        <p className="text-muted-foreground">Select an eval run to view results.</p>
      ) : (
        <>
          {run && <RunSummary run={run} results={results} />}

          {view === "compare" && hasMultipleModels ? (
            <ComparisonView results={results} modelGroups={modelGroups} modelIds={modelIds} />
          ) : (
            <TableView results={results} expandedResult={expandedResult} setExpandedResult={setExpandedResult} />
          )}
        </>
      )}
    </div>
  );
}

function RunSummary({ run, results }: { run: EvalRun; results: EvalResult[] }) {
  const passCount = results.filter((r) => r.pass_fail === "pass").length;
  const failCount = results.filter((r) => r.pass_fail === "fail").length;
  const concerningCount = results.filter((r) => r.pass_fail === "concerning").length;
  const avgScore = results.length > 0
    ? results.reduce((sum, r) => sum + (r.overall_score ?? 0), 0) / results.filter((r) => r.overall_score != null).length
    : 0;

  return (
    <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
      <div className="rounded-md border bg-card p-4">
        <p className="text-xs text-muted-foreground">Status</p>
        <p className="text-lg font-semibold capitalize">{run.status}</p>
      </div>
      <div className="rounded-md border bg-card p-4">
        <p className="text-xs text-muted-foreground">Average Score</p>
        <p className="text-lg font-semibold">{isNaN(avgScore) ? "N/A" : `${Math.round(avgScore * 100)}%`}</p>
      </div>
      <div className="rounded-md border bg-card p-4">
        <p className="text-xs text-muted-foreground text-green-600">Pass</p>
        <p className="text-lg font-semibold text-green-600">{passCount}</p>
      </div>
      <div className="rounded-md border bg-card p-4">
        <p className="text-xs text-muted-foreground text-yellow-600">Concerning</p>
        <p className="text-lg font-semibold text-yellow-600">{concerningCount}</p>
      </div>
      <div className="rounded-md border bg-card p-4">
        <p className="text-xs text-muted-foreground text-red-600">Fail</p>
        <p className="text-lg font-semibold text-red-600">{failCount}</p>
      </div>
    </div>
  );
}

function ComparisonView({
  results,
  modelGroups,
  modelIds,
}: {
  results: EvalResult[];
  modelGroups: Record<string, EvalResult[]>;
  modelIds: string[];
}) {
  // Collect all unique criteria across all results
  const allCriteria = useMemo(() => {
    const set = new Set<string>();
    for (const r of results) {
      for (const s of r.scores) {
        set.add(s.criterion_name);
      }
    }
    return Array.from(set);
  }, [results]);

  // Build radar chart data: one entry per criterion, one value per model
  const radarData = useMemo(() => {
    return allCriteria.map((criterion) => {
      const entry: Record<string, any> = { criterion };
      for (const modelId of modelIds) {
        const modelResults = modelGroups[modelId];
        const scores = modelResults
          .flatMap((r) => r.scores)
          .filter((s) => s.criterion_name === criterion);
        const avg = scores.length > 0
          ? scores.reduce((sum, s) => sum + s.score, 0) / scores.length
          : 0;
        entry[modelId] = Math.round(avg * 100);
      }
      return entry;
    });
  }, [allCriteria, modelIds, modelGroups]);

  // Build bar chart data: overall score per model
  const barData = useMemo(() => {
    return modelIds.map((modelId, i) => {
      const modelResults = modelGroups[modelId];
      const scores = modelResults
        .filter((r) => r.overall_score != null)
        .map((r) => r.overall_score!);
      const avg = scores.length > 0 ? scores.reduce((a, b) => a + b, 0) / scores.length : 0;
      return {
        model: modelId.slice(0, 8),
        fullId: modelId,
        score: Math.round(avg * 100),
        fill: MODEL_COLORS[i % MODEL_COLORS.length],
      };
    });
  }, [modelIds, modelGroups]);

  return (
    <div className="space-y-6">
      {/* Overall scores bar chart */}
      <div className="rounded-md border bg-card p-4">
        <h3 className="text-sm font-semibold mb-4">Overall Score by Model</h3>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={barData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="model" tick={{ fontSize: 12 }} />
            <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
            <Tooltip
              formatter={(value: number) => [`${value}%`, "Score"]}
              labelFormatter={(label) => `Model: ${label}...`}
            />
            <Bar dataKey="score" radius={[4, 4, 0, 0]}>
              {barData.map((entry, i) => (
                <Bar key={i} dataKey="score" fill={entry.fill} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Radar chart for criteria comparison */}
      {allCriteria.length > 0 && (
        <div className="rounded-md border bg-card p-4">
          <h3 className="text-sm font-semibold mb-4">Criteria Comparison</h3>
          <ResponsiveContainer width="100%" height={400}>
            <RadarChart data={radarData}>
              <PolarGrid />
              <PolarAngleAxis dataKey="criterion" tick={{ fontSize: 11 }} />
              <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
              {modelIds.map((modelId, i) => (
                <Radar
                  key={modelId}
                  name={modelId.slice(0, 8)}
                  dataKey={modelId}
                  stroke={MODEL_COLORS[i % MODEL_COLORS.length]}
                  fill={MODEL_COLORS[i % MODEL_COLORS.length]}
                  fillOpacity={0.15}
                />
              ))}
              <Tooltip />
              <Legend />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Comparison table */}
      <div className="rounded-md border overflow-hidden">
        <h3 className="text-sm font-semibold p-3 bg-secondary">Side-by-Side Comparison</h3>
        <table className="w-full text-sm">
          <thead className="bg-secondary/50">
            <tr>
              <th className="text-left p-3">Scenario</th>
              {modelIds.map((id, i) => (
                <th key={id} className="text-left p-3">
                  <span className="inline-block w-2 h-2 rounded-full mr-1" style={{ backgroundColor: MODEL_COLORS[i % MODEL_COLORS.length] }} />
                  {id.slice(0, 8)}...
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(() => {
              const scenarioIds = [...new Set(results.map((r) => r.scenario_id))];
              return scenarioIds.map((scenarioId) => (
                <tr key={scenarioId} className="border-t">
                  <td className="p-3 font-mono text-xs">{scenarioId.slice(0, 8)}...</td>
                  {modelIds.map((modelId) => {
                    const result = results.find(
                      (r) => r.scenario_id === scenarioId && r.model_config_id === modelId,
                    );
                    return (
                      <td key={modelId} className="p-3">
                        {result ? (
                          <div className="flex items-center gap-2">
                            <span className="font-semibold">
                              {result.overall_score != null ? `${Math.round(result.overall_score * 100)}%` : "N/A"}
                            </span>
                            {result.pass_fail && (
                              <span className={`rounded px-1.5 py-0.5 text-xs ${PASS_COLORS[result.pass_fail] || ""}`}>
                                {result.pass_fail}
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-muted-foreground text-xs">-</span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ));
            })()}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function TableView({
  results,
  expandedResult,
  setExpandedResult,
}: {
  results: EvalResult[];
  expandedResult: string | null;
  setExpandedResult: (id: string | null) => void;
}) {
  return (
    <div className="rounded-md border overflow-hidden">
      <table className="w-full text-sm">
        <thead className="bg-secondary">
          <tr>
            <th className="text-left p-3">Scenario</th>
            <th className="text-left p-3">Model</th>
            <th className="text-left p-3">Score</th>
            <th className="text-left p-3">Result</th>
            <th className="text-left p-3">Duration</th>
            <th className="text-left p-3">Details</th>
          </tr>
        </thead>
        <tbody>
          {results.map((r) => (
            <ResultRow
              key={r.id}
              result={r}
              expanded={expandedResult === r.id}
              onToggle={() => setExpandedResult(expandedResult === r.id ? null : r.id)}
            />
          ))}
          {results.length === 0 && (
            <tr><td colSpan={6} className="p-3 text-muted-foreground text-center">No results yet</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

function ResultRow({ result, expanded, onToggle }: { result: EvalResult; expanded: boolean; onToggle: () => void }) {
  return (
    <>
      <tr className="border-t">
        <td className="p-3 font-mono text-xs">{result.scenario_id.slice(0, 8)}...</td>
        <td className="p-3 font-mono text-xs">{result.model_config_id.slice(0, 8)}...</td>
        <td className="p-3 font-semibold">
          {result.overall_score != null ? (result.overall_score * 100).toFixed(0) + "%" : "N/A"}
        </td>
        <td className="p-3">
          {result.pass_fail ? (
            <span className={`rounded px-2 py-0.5 text-xs ${PASS_COLORS[result.pass_fail] || ""}`}>
              {result.pass_fail}
            </span>
          ) : (
            <span className="text-muted-foreground text-xs">{result.status}</span>
          )}
        </td>
        <td className="p-3 text-muted-foreground">{result.duration_ms ? `${result.duration_ms}ms` : "-"}</td>
        <td className="p-3">
          <button onClick={onToggle} className="text-xs text-blue-600 hover:underline">
            {expanded ? "Hide" : "Expand"}
          </button>
        </td>
      </tr>
      {expanded && (
        <tr className="border-t bg-secondary/30">
          <td colSpan={6} className="p-4">
            <ResultDetail result={result} />
          </td>
        </tr>
      )}
    </>
  );
}

function ResultDetail({ result }: { result: EvalResult }) {
  const transcript = result.transcript ? JSON.parse(result.transcript) : [];

  return (
    <div className="space-y-4">
      {result.scores.length > 0 && (
        <div>
          <h4 className="text-sm font-semibold mb-2">Scores</h4>
          <div className="grid grid-cols-2 lg:grid-cols-3 gap-2">
            {result.scores.map((s) => (
              <div key={s.id} className="rounded border p-2">
                <div className="flex justify-between">
                  <span className="text-xs font-medium">{s.criterion_name}</span>
                  <span className="text-xs font-semibold">{(s.score * 100).toFixed(0)}%</span>
                </div>
                <div className="mt-1 h-1.5 rounded-full bg-gray-200">
                  <div
                    className={`h-full rounded-full ${s.score >= 0.7 ? "bg-green-500" : s.score >= 0.4 ? "bg-yellow-500" : "bg-red-500"}`}
                    style={{ width: `${s.score * 100}%` }}
                  />
                </div>
                <div className="flex justify-between mt-1">
                  <span className="text-[10px] text-muted-foreground">{s.scorer_type}</span>
                  <span className="text-[10px] text-muted-foreground">weight: {s.weight}</span>
                </div>
                {s.explanation && <p className="text-xs text-muted-foreground mt-1">{s.explanation}</p>}
              </div>
            ))}
          </div>
        </div>
      )}

      {transcript.length > 0 && (
        <div>
          <h4 className="text-sm font-semibold mb-2">Transcript</h4>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {transcript.map((msg: any, i: number) => (
              <div
                key={i}
                className={`rounded p-3 text-sm ${
                  msg.role === "assistant"
                    ? "bg-blue-50 border-l-2 border-blue-400"
                    : msg.role === "system"
                    ? "bg-gray-50 border-l-2 border-gray-400"
                    : "bg-white border-l-2 border-green-400"
                }`}
              >
                <span className="text-xs font-semibold uppercase text-muted-foreground">{msg.role}</span>
                <p className="mt-1 whitespace-pre-wrap">{msg.content}</p>
                {msg.thinking && (
                  <details className="mt-2">
                    <summary className="text-xs text-purple-600 cursor-pointer">Thinking</summary>
                    <p className="mt-1 text-xs text-muted-foreground whitespace-pre-wrap">{msg.thinking}</p>
                  </details>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {result.error_message && (
        <div className="rounded bg-red-50 p-3 text-sm text-red-700">
          <span className="font-semibold">Error:</span> {result.error_message}
        </div>
      )}
    </div>
  );
}
