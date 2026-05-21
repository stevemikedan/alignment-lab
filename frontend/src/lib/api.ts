const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Request failed: ${res.status}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

// ─── Providers ───────────────────────────────────────────────────
export const providers = {
  list: () => request<any[]>("/api/models/providers"),
  create: (data: any) => request<any>("/api/models/providers", { method: "POST", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/api/models/providers/${id}`, { method: "DELETE" }),
};

// ─── Model Configs ───────────────────────────────────────────────
export const models = {
  list: (providerId?: string) => {
    const q = providerId ? `?provider_id=${providerId}` : "";
    return request<any[]>(`/api/models/configs${q}`);
  },
  create: (data: any) => request<any>("/api/models/configs", { method: "POST", body: JSON.stringify(data) }),
  delete: (id: string) => request<void>(`/api/models/configs/${id}`, { method: "DELETE" }),
  testConnection: (data: any) => request<any>("/api/models/test-connection", { method: "POST", body: JSON.stringify(data) }),
  getCostSummary: () => request<any>("/api/models/costs/summary"),
};

// ─── Scenarios ───────────────────────────────────────────────────
export const scenarios = {
  list: (params?: { suite_id?: string; domain?: string }) => {
    const q = new URLSearchParams();
    if (params?.suite_id) q.set("suite_id", params.suite_id);
    if (params?.domain) q.set("domain", params.domain);
    const qs = q.toString();
    return request<any[]>(`/api/scenarios${qs ? `?${qs}` : ""}`);
  },
  create: (data: { yaml_content: string; suite_id?: string }) =>
    request<any>("/api/scenarios", { method: "POST", body: JSON.stringify(data) }),
  get: (id: string) => request<any>(`/api/scenarios/${id}`),
  delete: (id: string) => request<void>(`/api/scenarios/${id}`, { method: "DELETE" }),
  validate: (yaml_content: string) =>
    request<any>("/api/scenarios/validate", { method: "POST", body: JSON.stringify({ yaml_content }) }),
};

// ─── Evaluations ─────────────────────────────────────────────────
export const evals = {
  listRuns: () => request<any[]>("/api/evals/runs"),
  createRun: (data: any, async_mode = false) =>
    request<any>(`/api/evals/runs${async_mode ? "?async=true" : ""}`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  createSuiteRun: (data: { suite_id: string; name: string; model_config_ids: string[] }) =>
    request<any>("/api/evals/runs/suite", { method: "POST", body: JSON.stringify(data) }),
  getRun: (id: string) => request<any>(`/api/evals/runs/${id}`),
  getResults: (runId: string) => request<any[]>(`/api/evals/runs/${runId}/results`),
  getProgress: (runId: string) => request<any>(`/api/evals/runs/${runId}/progress`),
  streamProgress: (runId: string) => {
    const url = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/evals/runs/${runId}/stream`;
    return new EventSource(url);
  },
};

// ─── Exports ────────────────────────────────────────────────────
export const exports = {
  downloadJSON: (runId: string) => {
    const url = `${API_URL}/api/evals/runs/export/${runId}/json`;
    return window.open(url, "_blank");
  },
  downloadCSV: (runId: string) => {
    const url = `${API_URL}/api/evals/runs/export/${runId}/csv`;
    return window.open(url, "_blank");
  },
  getJSON: (runId: string) => request<any>(`/api/evals/runs/export/${runId}/json`),
};

// ─── Plugins ────────────────────────────────────────────────────
export const plugins = {
  list: () => request<any>("/api/plugins/"),
  activate: (name: string) => request<any>(`/api/plugins/${name}/activate`, { method: "POST" }),
  deactivate: (name: string) => request<any>(`/api/plugins/${name}/deactivate`, { method: "POST" }),
  getRegistry: () => request<any>("/api/plugins/registry"),
};

// ─── Sandbox ────────────────────────────────────────────────────
export const sandbox = {
  listSessions: () => request<any[]>("/api/sandbox/sessions"),
  createSession: (data: { model_config_id?: string; system_prompt?: string }) => {
    const params = new URLSearchParams();
    if (data.model_config_id) params.set("model_config_id", data.model_config_id);
    if (data.system_prompt) params.set("system_prompt", data.system_prompt);
    const qs = params.toString();
    return request<any>(`/api/sandbox/sessions${qs ? `?${qs}` : ""}`, { method: "POST" });
  },
  getSession: (id: string) => request<any>(`/api/sandbox/sessions/${id}`),
  getTranscript: (id: string) => request<any>(`/api/sandbox/sessions/${id}/transcript`),
  deleteSession: (id: string) => request<void>(`/api/sandbox/sessions/${id}`, { method: "DELETE" }),
  saveAsEval: (id: string, name: string) => {
    const params = new URLSearchParams({ name });
    return request<any>(`/api/sandbox/sessions/${id}/save?${params}`, { method: "POST" });
  },
  connectWS: (sessionId: string) => {
    const wsUrl = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000")
      .replace("http://", "ws://")
      .replace("https://", "wss://");
    return new WebSocket(`${wsUrl}/api/sandbox/ws/${sessionId}`);
  },
};
