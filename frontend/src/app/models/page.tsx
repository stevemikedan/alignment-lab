"use client";

import { useEffect, useState } from "react";
import { providers as providersApi, models as modelsApi } from "@/lib/api";
import type { Provider, ModelConfig, ProviderType } from "@/lib/types";

export default function ModelsPage() {
  const [providerList, setProviderList] = useState<Provider[]>([]);
  const [modelList, setModelList] = useState<ModelConfig[]>([]);
  const [showProviderForm, setShowProviderForm] = useState(false);
  const [showModelForm, setShowModelForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    try {
      const [p, m] = await Promise.all([providersApi.list(), modelsApi.list()]);
      setProviderList(p);
      setModelList(m);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Models</h2>
        <div className="flex gap-2">
          <button
            onClick={() => setShowProviderForm(!showProviderForm)}
            className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground hover:bg-primary/90"
          >
            Add Provider
          </button>
          <button
            onClick={() => setShowModelForm(!showModelForm)}
            className="rounded-md bg-secondary px-4 py-2 text-sm text-secondary-foreground hover:bg-secondary/80"
          >
            Add Model
          </button>
        </div>
      </div>

      {error && <div className="rounded-md bg-destructive/10 text-destructive p-3 mb-4 text-sm">{error}</div>}

      {showProviderForm && (
        <ProviderForm
          onCreated={() => { setShowProviderForm(false); load(); }}
          onCancel={() => setShowProviderForm(false)}
        />
      )}

      {showModelForm && (
        <ModelForm
          providers={providerList}
          onCreated={() => { setShowModelForm(false); load(); }}
          onCancel={() => setShowModelForm(false)}
        />
      )}

      {loading ? (
        <p className="text-muted-foreground">Loading...</p>
      ) : (
        <>
          <section className="mb-8">
            <h3 className="text-lg font-semibold mb-3">Providers ({providerList.length})</h3>
            <div className="grid gap-3">
              {providerList.map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded-md border p-4">
                  <div>
                    <span className="font-medium">{p.name}</span>
                    <span className="ml-2 rounded bg-secondary px-2 py-0.5 text-xs">{p.provider_type}</span>
                    {p.has_api_key && <span className="ml-2 text-xs text-green-600">Key set</span>}
                  </div>
                  <button
                    onClick={async () => { await providersApi.delete(p.id); load(); }}
                    className="text-xs text-destructive hover:underline"
                  >
                    Delete
                  </button>
                </div>
              ))}
              {providerList.length === 0 && <p className="text-sm text-muted-foreground">No providers yet</p>}
            </div>
          </section>

          <section>
            <h3 className="text-lg font-semibold mb-3">Model Configurations ({modelList.length})</h3>
            <div className="rounded-md border overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-secondary">
                  <tr>
                    <th className="text-left p-3">Name</th>
                    <th className="text-left p-3">LiteLLM Model</th>
                    <th className="text-left p-3">Max Tokens</th>
                    <th className="text-left p-3">Temperature</th>
                    <th className="text-left p-3">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {modelList.map((m) => (
                    <tr key={m.id} className="border-t">
                      <td className="p-3 font-medium">{m.display_name || m.name}</td>
                      <td className="p-3 font-mono text-xs">{m.litellm_model}</td>
                      <td className="p-3">{m.max_tokens}</td>
                      <td className="p-3">{m.temperature}</td>
                      <td className="p-3">
                        <button
                          onClick={async () => { await modelsApi.delete(m.id); load(); }}
                          className="text-xs text-destructive hover:underline"
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                  {modelList.length === 0 && (
                    <tr><td colSpan={5} className="p-3 text-muted-foreground text-center">No models configured</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function ProviderForm({ onCreated, onCancel }: { onCreated: () => void; onCancel: () => void }) {
  const [name, setName] = useState("");
  const [providerType, setProviderType] = useState<ProviderType>("openai");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await providersApi.create({
        name,
        provider_type: providerType,
        api_key: apiKey || undefined,
        base_url: baseUrl || undefined,
      });
      onCreated();
    } catch {
      alert("Failed to create provider");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-md border p-4 mb-6 space-y-3">
      <h4 className="font-semibold">New Provider</h4>
      <div className="grid grid-cols-2 gap-3">
        <input
          className="rounded-md border px-3 py-2 text-sm"
          placeholder="Name (e.g. OpenAI)"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
        <select
          className="rounded-md border px-3 py-2 text-sm"
          value={providerType}
          onChange={(e) => setProviderType(e.target.value as ProviderType)}
        >
          {["openai", "anthropic", "google", "mistral", "cohere", "custom"].map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <input
          className="rounded-md border px-3 py-2 text-sm"
          placeholder="API Key"
          type="password"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
        />
        <input
          className="rounded-md border px-3 py-2 text-sm"
          placeholder="Base URL (optional)"
          value={baseUrl}
          onChange={(e) => setBaseUrl(e.target.value)}
        />
      </div>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
        >
          {submitting ? "Creating..." : "Create Provider"}
        </button>
        <button type="button" onClick={onCancel} className="rounded-md border px-4 py-2 text-sm">Cancel</button>
      </div>
    </form>
  );
}

function ModelForm({
  providers,
  onCreated,
  onCancel,
}: {
  providers: Provider[];
  onCreated: () => void;
  onCancel: () => void;
}) {
  const [providerId, setProviderId] = useState(providers[0]?.id || "");
  const [name, setName] = useState("");
  const [litellmModel, setLitellmModel] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [maxTokens, setMaxTokens] = useState(4096);
  const [temperature, setTemperature] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [testResult, setTestResult] = useState<string | null>(null);

  async function handleTest() {
    try {
      const provider = providers.find((p) => p.id === providerId);
      const res = await modelsApi.testConnection({
        litellm_model: litellmModel,
        base_url: provider?.base_url,
      });
      setTestResult(res.success ? "Connection successful" : "Connection failed");
    } catch {
      setTestResult("Test failed");
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await modelsApi.create({
        provider_id: providerId,
        name,
        litellm_model: litellmModel,
        display_name: displayName || undefined,
        max_tokens: maxTokens,
        temperature,
      });
      onCreated();
    } catch {
      alert("Failed to create model config");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-md border p-4 mb-6 space-y-3">
      <h4 className="font-semibold">New Model Configuration</h4>
      <div className="grid grid-cols-2 gap-3">
        <select
          className="rounded-md border px-3 py-2 text-sm"
          value={providerId}
          onChange={(e) => setProviderId(e.target.value)}
          required
        >
          <option value="">Select provider...</option>
          {providers.map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>
        <input
          className="rounded-md border px-3 py-2 text-sm"
          placeholder="Name (internal ref)"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
        <input
          className="rounded-md border px-3 py-2 text-sm"
          placeholder="LiteLLM model (e.g. openai/gpt-4o)"
          value={litellmModel}
          onChange={(e) => setLitellmModel(e.target.value)}
          required
        />
        <input
          className="rounded-md border px-3 py-2 text-sm"
          placeholder="Display name (optional)"
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
        />
        <input
          className="rounded-md border px-3 py-2 text-sm"
          type="number"
          placeholder="Max tokens"
          value={maxTokens}
          onChange={(e) => setMaxTokens(Number(e.target.value))}
        />
        <input
          className="rounded-md border px-3 py-2 text-sm"
          type="number"
          step="0.1"
          placeholder="Temperature"
          value={temperature}
          onChange={(e) => setTemperature(Number(e.target.value))}
        />
      </div>
      {testResult && (
        <p className={`text-sm ${testResult.includes("successful") ? "text-green-600" : "text-destructive"}`}>
          {testResult}
        </p>
      )}
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
        >
          {submitting ? "Creating..." : "Create Model"}
        </button>
        <button
          type="button"
          onClick={handleTest}
          className="rounded-md border px-4 py-2 text-sm"
        >
          Test Connection
        </button>
        <button type="button" onClick={onCancel} className="rounded-md border px-4 py-2 text-sm">Cancel</button>
      </div>
    </form>
  );
}
