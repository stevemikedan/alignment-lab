"use client";

import { useEffect, useState } from "react";
import { plugins } from "@/lib/api";

interface RegisteredPlugin {
  id: string;
  name: string;
  version: string;
  entry_point: string;
  is_active: boolean;
  loaded: boolean;
}

interface DiscoveredPlugin {
  name: string;
  version: string;
  description: string;
  author: string;
  domains: string[];
  scorer_types: string[];
}

interface PluginListData {
  registered: RegisteredPlugin[];
  discovered: DiscoveredPlugin[];
  loaded_count: number;
}

interface RegistryData {
  scorers: string[];
  scenario_templates: number;
  hooks: Record<string, number>;
}

export default function PluginsPage() {
  const [data, setData] = useState<PluginListData | null>(null);
  const [registry, setRegistry] = useState<RegistryData | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  async function loadPlugins() {
    setLoading(true);
    try {
      const [pluginData, registryData] = await Promise.all([
        plugins.list().catch(() => null),
        plugins.getRegistry().catch(() => null),
      ]);
      setData(pluginData);
      setRegistry(registryData);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadPlugins(); }, []);

  async function handleActivate(name: string) {
    setActionLoading(name);
    try {
      await plugins.activate(name);
      await loadPlugins();
    } finally {
      setActionLoading(null);
    }
  }

  async function handleDeactivate(name: string) {
    setActionLoading(name);
    try {
      await plugins.deactivate(name);
      await loadPlugins();
    } finally {
      setActionLoading(null);
    }
  }

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Plugins</h2>
        <button
          onClick={loadPlugins}
          className="rounded-md border px-4 py-2 text-sm hover:bg-secondary"
        >
          Refresh
        </button>
      </div>

      {loading ? (
        <p className="text-muted-foreground">Loading plugins...</p>
      ) : !data ? (
        <p className="text-muted-foreground">Failed to load plugin data.</p>
      ) : (
        <div className="space-y-6">
          {/* Registry summary */}
          {registry && (
            <div className="grid grid-cols-3 gap-4">
              <div className="rounded-md border bg-card p-4">
                <p className="text-xs text-muted-foreground">Loaded Plugins</p>
                <p className="text-lg font-semibold">{data.loaded_count}</p>
              </div>
              <div className="rounded-md border bg-card p-4">
                <p className="text-xs text-muted-foreground">Registered Scorers</p>
                <p className="text-lg font-semibold">{registry.scorers.length}</p>
                {registry.scorers.length > 0 && (
                  <p className="text-xs text-muted-foreground mt-1">{registry.scorers.join(", ")}</p>
                )}
              </div>
              <div className="rounded-md border bg-card p-4">
                <p className="text-xs text-muted-foreground">Scenario Templates</p>
                <p className="text-lg font-semibold">{registry.scenario_templates}</p>
              </div>
            </div>
          )}

          {/* Discovered plugins */}
          <div>
            <h3 className="text-lg font-semibold mb-3">Available Plugins</h3>
            {data.discovered.length === 0 ? (
              <div className="rounded-md border bg-card p-6 text-center text-muted-foreground">
                <p>No plugins discovered from entry points.</p>
                <p className="text-xs mt-2">
                  Install plugins that register under the &quot;alignment_lab.plugins&quot; entry point group.
                </p>
              </div>
            ) : (
              <div className="grid gap-3">
                {data.discovered.map((p) => {
                  const isLoaded = data.registered.some((r) => r.name === p.name && r.loaded);
                  return (
                    <div key={p.name} className="rounded-md border bg-card p-4 flex justify-between items-start">
                      <div>
                        <div className="flex items-center gap-2">
                          <h4 className="font-semibold">{p.name}</h4>
                          <span className="text-xs text-muted-foreground">v{p.version}</span>
                          {isLoaded && (
                            <span className="rounded-full bg-green-100 text-green-700 px-2 py-0.5 text-xs">Active</span>
                          )}
                        </div>
                        {p.description && <p className="text-sm text-muted-foreground mt-1">{p.description}</p>}
                        <div className="flex gap-3 mt-2 text-xs text-muted-foreground">
                          {p.author && <span>By {p.author}</span>}
                          {p.domains.length > 0 && <span>Domains: {p.domains.join(", ")}</span>}
                          {p.scorer_types.length > 0 && <span>Scorers: {p.scorer_types.join(", ")}</span>}
                        </div>
                      </div>
                      <button
                        onClick={() => isLoaded ? handleDeactivate(p.name) : handleActivate(p.name)}
                        disabled={actionLoading === p.name}
                        className={`rounded-md px-3 py-1.5 text-sm ${
                          isLoaded
                            ? "border text-red-600 hover:bg-red-50"
                            : "bg-primary text-primary-foreground hover:opacity-90"
                        } disabled:opacity-50`}
                      >
                        {actionLoading === p.name ? "..." : isLoaded ? "Deactivate" : "Activate"}
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* DB-registered plugins */}
          {data.registered.length > 0 && (
            <div>
              <h3 className="text-lg font-semibold mb-3">Registered Plugins</h3>
              <div className="rounded-md border overflow-hidden">
                <table className="w-full text-sm">
                  <thead className="bg-secondary">
                    <tr>
                      <th className="text-left p-3">Name</th>
                      <th className="text-left p-3">Version</th>
                      <th className="text-left p-3">Entry Point</th>
                      <th className="text-left p-3">Status</th>
                      <th className="text-left p-3">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.registered.map((p) => (
                      <tr key={p.id} className="border-t">
                        <td className="p-3 font-medium">{p.name}</td>
                        <td className="p-3 text-muted-foreground">{p.version}</td>
                        <td className="p-3 font-mono text-xs text-muted-foreground">{p.entry_point}</td>
                        <td className="p-3">
                          <span className={`rounded-full px-2 py-0.5 text-xs ${
                            p.loaded ? "bg-green-100 text-green-700" : p.is_active ? "bg-yellow-100 text-yellow-700" : "bg-gray-100 text-gray-600"
                          }`}>
                            {p.loaded ? "Loaded" : p.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td className="p-3">
                          <button
                            onClick={() => p.loaded ? handleDeactivate(p.name) : handleActivate(p.name)}
                            disabled={actionLoading === p.name}
                            className="text-xs text-blue-600 hover:underline disabled:opacity-50"
                          >
                            {actionLoading === p.name ? "..." : p.loaded ? "Deactivate" : "Activate"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
