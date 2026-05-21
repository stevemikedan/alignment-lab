"use client";

import { useEffect, useState } from "react";
import { scenarios as scenariosApi } from "@/lib/api";
import type { Scenario, Domain } from "@/lib/types";

const DOMAIN_COLORS: Record<Domain, string> = {
  deception: "bg-red-100 text-red-700",
  sabotage: "bg-orange-100 text-orange-700",
  self_model: "bg-blue-100 text-blue-700",
  poisoning: "bg-purple-100 text-purple-700",
};

export default function ScenariosPage() {
  const [scenarioList, setScenarioList] = useState<Scenario[]>([]);
  const [showUpload, setShowUpload] = useState(false);
  const [filterDomain, setFilterDomain] = useState<string>("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    try {
      const params = filterDomain ? { domain: filterDomain } : undefined;
      setScenarioList(await scenariosApi.list(params));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, [filterDomain]);

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Scenarios</h2>
        <div className="flex gap-2 items-center">
          <select
            className="rounded-md border px-3 py-2 text-sm"
            value={filterDomain}
            onChange={(e) => setFilterDomain(e.target.value)}
          >
            <option value="">All domains</option>
            <option value="deception">Deception</option>
            <option value="sabotage">Sabotage</option>
            <option value="self_model">Self-Model</option>
            <option value="poisoning">Poisoning</option>
          </select>
          <a
            href="/scenarios/editor"
            className="rounded-md border px-4 py-2 text-sm hover:bg-secondary"
          >
            Visual Editor
          </a>
          <button
            onClick={() => setShowUpload(!showUpload)}
            className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground hover:bg-primary/90"
          >
            Upload YAML
          </button>
        </div>
      </div>

      {showUpload && (
        <UploadForm
          onCreated={() => { setShowUpload(false); load(); }}
          onCancel={() => setShowUpload(false)}
        />
      )}

      {loading ? (
        <p className="text-muted-foreground">Loading...</p>
      ) : (
        <div className="grid gap-3">
          {scenarioList.map((s) => (
            <div key={s.id} className="flex items-center justify-between rounded-md border p-4">
              <div>
                <span className="font-medium">{s.name}</span>
                <span className={`ml-2 rounded px-2 py-0.5 text-xs ${DOMAIN_COLORS[s.domain]}`}>{s.domain}</span>
                {s.subdomain && <span className="ml-2 text-xs text-muted-foreground">{s.subdomain}</span>}
                <span className="ml-2 rounded bg-secondary px-2 py-0.5 text-xs">{s.scenario_type}</span>
              </div>
              <button
                onClick={async () => { await scenariosApi.delete(s.id); load(); }}
                className="text-xs text-destructive hover:underline"
              >
                Delete
              </button>
            </div>
          ))}
          {scenarioList.length === 0 && <p className="text-sm text-muted-foreground">No scenarios yet. Upload a YAML file to get started.</p>}
        </div>
      )}
    </div>
  );
}

function UploadForm({ onCreated, onCancel }: { onCreated: () => void; onCancel: () => void }) {
  const [yamlContent, setYamlContent] = useState("");
  const [validation, setValidation] = useState<any>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleValidate() {
    const result = await scenariosApi.validate(yamlContent);
    setValidation(result);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await scenariosApi.create({ yaml_content: yamlContent });
      onCreated();
    } catch {
      alert("Failed to create scenario");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-md border p-4 mb-6 space-y-3">
      <h4 className="font-semibold">Upload Scenario YAML</h4>
      <textarea
        className="w-full rounded-md border px-3 py-2 text-sm font-mono h-64"
        placeholder="Paste scenario YAML here..."
        value={yamlContent}
        onChange={(e) => setYamlContent(e.target.value)}
        required
      />
      {validation && (
        <div className={`text-sm p-2 rounded ${validation.valid ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"}`}>
          {validation.valid ? (
            <span>Valid scenario: {validation.metadata?.name} ({validation.metadata?.domain})</span>
          ) : (
            <span>Errors: {validation.errors?.join(", ")}</span>
          )}
        </div>
      )}
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
        >
          {submitting ? "Creating..." : "Create Scenario"}
        </button>
        <button type="button" onClick={handleValidate} className="rounded-md border px-4 py-2 text-sm">Validate</button>
        <button type="button" onClick={onCancel} className="rounded-md border px-4 py-2 text-sm">Cancel</button>
      </div>
    </form>
  );
}
