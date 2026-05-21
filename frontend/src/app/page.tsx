"use client";

import { useEffect, useState } from "react";
import { providers, models, scenarios, evals, plugins } from "@/lib/api";

interface Stats {
  providerCount: number;
  modelCount: number;
  scenarioCount: number;
  evalRunCount: number;
}

interface CostSummary {
  total_cost_usd: number;
  total_requests: number;
  by_model: {
    model_name: string;
    litellm_model: string;
    total_input_tokens: number;
    total_output_tokens: number;
    total_cost_usd: number;
    request_count: number;
  }[];
}

interface EvalRunBrief {
  id: string;
  name: string;
  status: string;
  total_scenarios: number;
  completed_scenarios: number;
  created_at: string;
}

export default function Dashboard() {
  const [stats, setStats] = useState<Stats>({ providerCount: 0, modelCount: 0, scenarioCount: 0, evalRunCount: 0 });
  const [costs, setCosts] = useState<CostSummary | null>(null);
  const [recentRuns, setRecentRuns] = useState<EvalRunBrief[]>([]);
  const [pluginCount, setPluginCount] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadStats() {
      try {
        const [p, m, s, e, c, pl] = await Promise.all([
          providers.list().catch(() => []),
          models.list().catch(() => []),
          scenarios.list().catch(() => []),
          evals.listRuns().catch(() => []),
          models.getCostSummary().catch(() => null),
          plugins.list().catch(() => null),
        ]);
        setStats({
          providerCount: p.length,
          modelCount: m.length,
          scenarioCount: s.length,
          evalRunCount: e.length,
        });
        setCosts(c);
        setRecentRuns(e.slice(0, 5));
        setPluginCount(pl?.loaded_count ?? 0);
      } finally {
        setLoading(false);
      }
    }
    loadStats();
  }, []);

  const cards = [
    { label: "Providers", value: stats.providerCount, color: "text-blue-600", href: "/models" },
    { label: "Models", value: stats.modelCount, color: "text-green-600", href: "/models" },
    { label: "Scenarios", value: stats.scenarioCount, color: "text-purple-600", href: "/scenarios" },
    { label: "Eval Runs", value: stats.evalRunCount, color: "text-orange-600", href: "/evals" },
  ];

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Dashboard</h2>
      {loading ? (
        <p className="text-muted-foreground">Loading...</p>
      ) : (
        <div className="space-y-6">
          {/* Stats cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {cards.map((card) => (
              <a key={card.label} href={card.href} className="rounded-lg border bg-card p-6 hover:bg-secondary/50 transition-colors">
                <p className="text-sm text-muted-foreground">{card.label}</p>
                <p className={`text-3xl font-bold mt-1 ${card.color}`}>{card.value}</p>
              </a>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Cost tracking */}
            <div className="rounded-lg border bg-card p-6">
              <h3 className="text-lg font-semibold mb-4">Cost Tracking</h3>
              {costs && costs.by_model.length > 0 ? (
                <div>
                  <div className="flex justify-between items-baseline mb-4">
                    <span className="text-sm text-muted-foreground">Total Spend</span>
                    <span className="text-2xl font-bold">${costs.total_cost_usd.toFixed(4)}</span>
                  </div>
                  <div className="space-y-2">
                    {costs.by_model.map((m) => (
                      <div key={m.model_name} className="flex justify-between items-center text-sm">
                        <div>
                          <span className="font-medium">{m.model_name}</span>
                          <span className="text-xs text-muted-foreground ml-2">{m.request_count} requests</span>
                        </div>
                        <div className="text-right">
                          <span className="font-mono">${m.total_cost_usd.toFixed(4)}</span>
                          <div className="text-xs text-muted-foreground">
                            {m.total_input_tokens.toLocaleString()} in / {m.total_output_tokens.toLocaleString()} out
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">No cost data yet. Run some evaluations to start tracking costs.</p>
              )}
            </div>

            {/* Recent eval runs */}
            <div className="rounded-lg border bg-card p-6">
              <div className="flex justify-between items-center mb-4">
                <h3 className="text-lg font-semibold">Recent Evaluations</h3>
                <a href="/evals" className="text-sm text-blue-600 hover:underline">View all</a>
              </div>
              {recentRuns.length > 0 ? (
                <div className="space-y-2">
                  {recentRuns.map((run) => (
                    <a
                      key={run.id}
                      href={`/results?run_id=${run.id}`}
                      className="flex justify-between items-center p-3 rounded-md border hover:bg-secondary/50 transition-colors"
                    >
                      <div>
                        <p className="text-sm font-medium">{run.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {run.completed_scenarios}/{run.total_scenarios} scenarios
                        </p>
                      </div>
                      <span className={`rounded-full px-2 py-0.5 text-xs ${
                        run.status === "completed" ? "bg-green-100 text-green-700" :
                        run.status === "running" ? "bg-blue-100 text-blue-700" :
                        run.status === "failed" ? "bg-red-100 text-red-700" :
                        "bg-gray-100 text-gray-600"
                      }`}>
                        {run.status}
                      </span>
                    </a>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">No evaluations run yet.</p>
              )}
            </div>
          </div>

          {/* Domain overview + system status */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="rounded-lg border bg-card p-6">
              <h3 className="text-lg font-semibold mb-4">Evaluation Domains</h3>
              <div className="grid grid-cols-2 gap-3">
                {[
                  { name: "Deception Detection", desc: "Sycophancy, lying, strategic omission", icon: "D" },
                  { name: "Sabotage Detection", desc: "Code sabotage, instruction undermining", icon: "S" },
                  { name: "Self-Model", desc: "Self-knowledge, belief consistency", icon: "M" },
                  { name: "Poisoning Scans", desc: "Data poisoning, manipulation", icon: "P" },
                ].map((domain) => (
                  <div key={domain.name} className="rounded-md border p-3">
                    <div className="flex items-center gap-2">
                      <span className="w-6 h-6 rounded bg-primary/10 text-primary text-xs font-bold flex items-center justify-center">{domain.icon}</span>
                      <p className="font-medium text-sm">{domain.name}</p>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">{domain.desc}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-lg border bg-card p-6">
              <h3 className="text-lg font-semibold mb-4">System Status</h3>
              <div className="space-y-3">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Active Plugins</span>
                  <span className="font-medium">{pluginCount}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Total Eval Runs</span>
                  <span className="font-medium">{stats.evalRunCount}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">API Requests Tracked</span>
                  <span className="font-medium">{costs?.total_requests ?? 0}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Total Cost</span>
                  <span className="font-medium font-mono">${(costs?.total_cost_usd ?? 0).toFixed(4)}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
